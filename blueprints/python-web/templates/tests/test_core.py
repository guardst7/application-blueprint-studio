"""Real SQLite and validation tests with no installed web dependencies."""

from concurrent.futures import ThreadPoolExecutor
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from project import PACKAGE

database = import_module(f"{PACKAGE}.database")
domain = import_module(f"{PACKAGE}.domain")
config = import_module(f"{PACKAGE}.config")
repository = import_module(f"{PACKAGE}.repository")
services = import_module(f"{PACKAGE}.service")


class RecordTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.file = self.root / "test.sqlite3"

    def service(self):
        return services.RecordService(repository.Records(self.file))

    def test_crud_and_restart(self):
        key = database.initialize(self.file)
        service = self.service()
        self.assertEqual(service.list(), [])
        with self.assertRaises(domain.InvalidRecord):
            service.save(" ", "")
        identifier = service.save(" First ", "Notes")
        self.assertEqual(service.get(identifier).title, "First")
        service.save("Revised", "Edited", identifier)
        self.assertEqual(database.initialize(self.file), key)
        reopened = self.service()
        self.assertEqual(reopened.get(identifier).notes, "Edited")
        reopened.delete(identifier)
        with self.assertRaises(domain.MissingRecord):
            reopened.get(identifier)

    def test_concurrent_requests_use_private_connections(self):
        database.initialize(self.file)
        service = self.service()
        with ThreadPoolExecutor(max_workers=4) as pool:
            ids = list(pool.map(lambda number: service.save(f"Record {number}", ""), range(12)))
        self.assertEqual(len(set(ids)), 12)
        self.assertEqual(len(service.list()), 12)
        with database.connect(self.file) as connection:
            self.assertEqual(connection.execute("PRAGMA foreign_keys").fetchone()[0], 1)

    def test_v1_upgrade_and_failed_v2_roll_back(self):
        first = self.root / "migrations"
        first.mkdir()
        original = database.MIGRATIONS / "001_initial.sql"
        (first / original.name).write_bytes(original.read_bytes())
        key = database.initialize(self.file, first)
        with database.connect(self.file, write=True) as connection:
            connection.execute("INSERT INTO records(title,notes,created_at) VALUES (?,?,?)",
                               ("Original", "Preserved", "2026-01-01T00:00:00+00:00"))
            connection.execute("""CREATE TRIGGER fail_backfill BEFORE UPDATE ON records
                                  BEGIN SELECT RAISE(ABORT, 'test backfill failure'); END""")
        before = self.file.read_bytes()
        with self.assertRaisesRegex(database.DatabaseError, "002_updated_at.sql") as failure:
            database.initialize(self.file)
        self.assertIn("test backfill failure", str(failure.exception.__cause__))
        self.assertEqual(self.file.read_bytes(), before)
        with database.connect(self.file, write=True) as connection:
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 1)
            self.assertEqual(connection.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            connection.execute("DROP TRIGGER fail_backfill")
        self.assertEqual(database.initialize(self.file), key)
        [record] = self.service().list()
        self.assertEqual((record.title, record.notes, record.updated_at),
                         ("Original", "Preserved", "2026-01-01T00:00:00+00:00"))

    def test_unrelated_database_is_preserved(self):
        with database.connect(self.file, write=True, create=True) as connection:
            connection.execute("CREATE TABLE unrelated(value TEXT)")
        before = self.file.read_bytes()
        with self.assertRaisesRegex(database.DatabaseError, "identity or version"):
            database.initialize(self.file)
        self.assertEqual(self.file.read_bytes(), before)

    def test_default_values_and_network_opt_in(self):
        settings = config.Settings.load(data_dir=self.root)
        self.assertEqual((settings.host, settings.port), ("127.0.0.1", config.DEFAULT_PORT))
        self.assertEqual(settings.database.name, f"{config.DATABASE_NAME}.sqlite3")
        with self.assertRaisesRegex(ValueError, "allow-network"):
            config.Settings.load(data_dir=self.root, host="0.0.0.0")
