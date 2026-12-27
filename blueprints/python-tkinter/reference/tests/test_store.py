"""Real SQLite migration, CRUD, persistent preferences and import/export tests."""

from importlib import import_module
import errno
import json
from pathlib import Path
import sqlite3
from contextlib import closing
from tempfile import TemporaryDirectory
import tomllib
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
PROJECT = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
PACKAGE = next(iter(PROJECT["gui-scripts"].values())).split(".", 1)[0]
model = import_module(f"{PACKAGE}.store")


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)

    def test_crud_and_preferences_survive_restart(self):
        store = model.Store(self.root, theme="system", demo=False)
        self.assertEqual(store.entries(), [])
        original = store.create("First", "Some notes é")
        changed = store.edit(original.id, "Updated", "Revised")
        self.assertEqual(changed.created_at, original.created_at)
        store.set_theme("dark")
        restarted = model.Store(self.root, theme="light", demo=True)
        self.assertEqual(restarted.entries(), [changed])
        self.assertEqual(restarted.theme(), "dark")
        restarted.remove(changed.id)
        self.assertEqual(store.entries(), [])

    def test_demo_is_inserted_only_at_initialization(self):
        store = model.Store(self.root, theme="light", demo=True)
        self.assertTrue(store.entries()[0].title.startswith("Demo:"))
        store.remove(store.entries()[0].id)
        second = model.Store(self.root, theme="dark", demo=True)
        self.assertEqual(second.entries(), [])
        self.assertEqual(second.theme(), "light")

    def test_atomic_duplicate_policy_and_no_overwrite(self):
        source = model.Store(self.root / "source", theme="system", demo=False)
        source.create("Alpha", "Original")
        output = self.root / "export.json"
        try:
            self.assertEqual(source.export_records(output), 1)
            published = output.read_bytes()
            with self.assertRaisesRegex(model.DataError, "already exists"):
                source.export_records(output)
        except model.HardLinkUnavailable as exc:
            self.fail(str(exc))
        self.assertEqual(output.read_bytes(), published)
        self.assertEqual(list(self.root.glob(".records-export-*")), [])
        other = model.Store(self.root / "other", theme="system", demo=False)
        self.assertEqual(other.import_records(output), 1)
        self.assertEqual(other.entries(), source.entries())
        existing = json.loads(output.read_text(encoding="utf-8"))["records"][0]
        new = dict(existing, id="a" * 32, title="New")
        duplicate = self.root / "duplicate.json"
        duplicate.write_text(json.dumps({"format_version": 1, "records": [new, existing]}), encoding="utf-8")
        with self.assertRaisesRegex(model.DataError, "already exists"):
            other.import_records(duplicate)
        self.assertEqual(other.entries(), source.entries())
        duplicate.write_text('{"format_version":1,"format_version":1,"records":[]}', encoding="utf-8")
        with self.assertRaisesRegex(model.DataError, "duplicate JSON"):
            other.import_records(duplicate)

    def test_hard_link_denial_reports_os_error_and_cleans_temporary_file(self):
        store = model.Store(self.root, theme="system", demo=False)
        target = self.root / "export.json"
        denial = PermissionError(errno.EACCES, "link denied by test host policy")
        with patch.object(model.os, "link", side_effect=denial):
            with self.assertRaisesRegex(model.HardLinkUnavailable,
                                        r"Host environment blocked.*\[Errno \d+\].*link denied") as failure:
                store.export_records(target)
        self.assertIs(failure.exception.__cause__, denial)
        self.assertFalse(target.exists())
        self.assertEqual(list(self.root.glob(".records-export-*")), [])

    def _create_v1(self):
        file = self.root / "records.sqlite3"
        connection = sqlite3.connect(file)
        try:
            connection.executescript(f"""PRAGMA application_id={model.IDENTITY}; PRAGMA user_version=1;
                CREATE TABLE records(id TEXT PRIMARY KEY, title TEXT NOT NULL, notes TEXT NOT NULL,
                    created_at TEXT NOT NULL) STRICT;
                CREATE TABLE preferences(key TEXT PRIMARY KEY, value TEXT NOT NULL) STRICT;
                INSERT INTO preferences VALUES ('theme','dark');
                INSERT INTO records VALUES ('{'c' * 32}','Older record','','2025-01-01T00:00:00+00:00');""")
        finally:
            connection.close()
        return file

    def test_real_v1_to_v2_migration(self):
        self._create_v1()
        store = model.Store(self.root, theme="system", demo=True)
        [record] = store.entries()
        self.assertEqual(record.updated_at, record.created_at)
        self.assertEqual(store.theme(), "dark")
        with store.connection() as database:
            self.assertEqual(database.execute("PRAGMA user_version").fetchone()[0], 2)

    def test_failed_v2_migration_rolls_back_schema_and_data(self):
        file = self._create_v1()
        with closing(sqlite3.connect(file)) as database, database:
            database.execute("""CREATE TRIGGER fail_backfill BEFORE UPDATE ON records
                BEGIN SELECT RAISE(ABORT, 'test backfill failure'); END""")
        before = file.read_bytes()

        with self.assertRaises(model.DataError) as failure:
            model.Store(self.root, theme="light", demo=True)
        self.assertIsInstance(failure.exception.__cause__, sqlite3.IntegrityError)
        self.assertIn("test backfill failure", str(failure.exception.__cause__))
        self.assertEqual(file.read_bytes(), before)
        with closing(sqlite3.connect(file)) as database, database:
            self.assertEqual(database.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(database.execute("PRAGMA user_version").fetchone()[0], 1)
            self.assertEqual([row[1] for row in database.execute("PRAGMA table_info(records)")],
                             ["id", "title", "notes", "created_at"])
            self.assertEqual(database.execute("SELECT title FROM records").fetchall(), [("Older record",)])
            self.assertEqual(database.execute("SELECT value FROM preferences").fetchall(), [("dark",)])
            database.execute("DROP TRIGGER fail_backfill")
        [record] = model.Store(self.root, theme="light", demo=True).entries()
        self.assertEqual(record.updated_at, record.created_at)

    def test_generated_defaults_reach_first_use(self):
        settings = import_module(f"{PACKAGE}.config")
        store = model.Store(self.root, theme=settings.INITIAL_THEME, demo=settings.INCLUDE_DEMO)
        self.assertEqual(store.theme(), settings.INITIAL_THEME)
        self.assertEqual(bool(store.entries()), settings.INCLUDE_DEMO)
