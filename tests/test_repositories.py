"""Real SQLite lifecycle tests on disposable storage."""

from pathlib import Path
import hashlib
import shutil
import sqlite3
import tempfile
import unittest

from application_blueprint_studio.domain import StudioError
from application_blueprint_studio.filesystem import file_lock
from application_blueprint_studio.repositories import ApplicationRepository, Database, resource
from application_blueprint_studio.application import Studio


class RepositoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.db = Database(self.root / "data", "application")

    def test_lifecycle_and_independence(self):
        self.db.initialize()
        library = Database(self.db.directory, "blueprints")
        library.initialize()
        repository = ApplicationRepository(self.db)
        repository.save_setting("theme", "dark")
        repository.save_profile("project", {"contract_version": 1})
        backup = self.root / "backup.db"
        self.db.backup(backup)
        with self.assertRaisesRegex(StudioError, "new destination"):
            self.db.backup(backup)
        repository.save_setting("theme", "light")
        self.db.restore(backup)
        self.assertEqual(repository.settings(), {"theme": "dark"})
        self.assertEqual(repository.profiles()[0]["name"], "project")
        self.assertEqual(library.check()["schema_version"], 1)
        with self.db.connect() as connection:
            self.assertEqual(connection.execute("PRAGMA foreign_keys").fetchone()[0], 1)
            self.assertEqual(connection.execute("PRAGMA journal_mode").fetchone()[0], "wal")
        with self.assertRaisesRegex(StudioError, "not the blueprints"):
            library.restore(backup)

    def test_maintenance_excludes_other_connections(self):
        self.db.initialize()
        with file_lock(self.db.lock, exclusive=True):
            with self.assertRaises(StudioError) as failure:
                self.db.check()
            self.assertEqual(failure.exception.code, 4)
        self.db.check()

    def test_migration_backup_and_failure_rollback(self):
        self.db.initialize()
        migrations = self.root / "scripts"
        shutil.copytree(resource("migrations") / "application", migrations)
        v2 = migrations / "0002_test.sql"
        v2.write_text("CREATE TABLE example(value INTEGER) STRICT;\nINVALID SQL;\n", encoding="utf-8")
        upgraded = Database(self.db.directory, "application", migration_root=migrations)
        with self.assertRaises(StudioError):
            upgraded.migrate()
        with self.db.connect() as connection:
            self.assertIsNone(connection.execute("SELECT name FROM sqlite_master WHERE name='example'").fetchone())
        v2.write_text("CREATE TABLE example(value INTEGER) STRICT;\n", encoding="utf-8")
        result = upgraded.migrate()
        self.assertEqual(result["schema_version"], 2)
        self.assertTrue(Path(result["backup"]).is_file())
        self.assertEqual(upgraded.check()["schema_version"], 2)

    def test_corrupt_recovery_preserves_original(self):
        self.db.initialize()
        backup = self.root / "backup.db"
        self.db.backup(backup)
        self.db.path.write_bytes(b"corrupt content")
        with self.assertRaises(StudioError):
            self.db.check()
        result = self.db.restore(backup)
        self.assertEqual((Path(result["protected"]) / "application.db").read_bytes(), b"corrupt content")
        self.db.check()

    def test_transaction_rolls_back_and_reports_constraints(self):
        self.db.initialize()
        with self.assertRaises(StudioError) as failure:
            with self.db.connect(write=True) as connection:
                connection.execute("INSERT INTO application_settings VALUES ('theme','\"dark\"','now')")
                connection.execute("INSERT INTO application_settings VALUES ('invalid','raw','now')")
        self.assertIsInstance(failure.exception.__cause__, sqlite3.IntegrityError)
        self.assertEqual(ApplicationRepository(self.db).settings(), {})

    def test_startup_initializes_once_and_preserves_existing_records(self):
        studio = Studio(self.root / "fresh")
        self.assertTrue(studio.startup()["initialized"])
        studio.application.save_setting("theme", "dark")
        app_hash = hashlib.sha256(studio.databases["application"].path.read_bytes()).hexdigest()
        self.assertFalse(studio.startup()["initialized"])
        self.assertEqual(studio.application.settings()["theme"], "dark")
        self.assertEqual(hashlib.sha256(studio.databases["application"].path.read_bytes()).hexdigest(), app_hash)

    def test_startup_resumes_only_marked_interrupted_initialization(self):
        directory = self.root / "interrupted"
        directory.mkdir()
        (directory / ".abs-install-state.json").write_text('{"format":1,"state":"initializing"}\n', encoding="utf-8")
        Database(directory, "application").initialize()
        studio = Studio(directory)
        self.assertTrue(studio.startup()["initialized"])
        self.assertTrue(studio.databases["blueprints"].path.is_file())

    def test_startup_does_not_recreate_a_missing_established_database(self):
        studio = Studio(self.root / "missing")
        studio.startup()
        application = studio.databases["application"].path
        application.unlink()
        with self.assertRaisesRegex(StudioError, "missing from an established"):
            studio.startup()
        self.assertFalse(application.exists())
