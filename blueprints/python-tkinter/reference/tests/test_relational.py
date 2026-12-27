"""Exercise the optional example's real SQLite and CSV operations without Tk."""

from importlib import import_module
import csv
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from test_store import PACKAGE, model

relational = import_module(f"{PACKAGE}.relational_store")


class RelationshipTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.store = relational.RelationalStore(self.root)

    def test_validate_parent_edit_archive_and_restore(self):
        first = self.store.save("collections", " First ")
        second = self.store.save("collections", "First")
        with self.assertRaisesRegex(model.DataError, "name"):
            self.store.save("collections", " ")
        with self.assertRaisesRegex(model.DataError, "active collection"):
            self.store.save("items", "Item", collection_id=999)
        child = self.store.save("items", "Item", collection_id=first)
        with self.assertRaisesRegex(model.DataError, "active items"):
            self.store.set_archived("collections", first, True)
        self.store.save("collections", "Renamed", identifier=second)
        self.store.save("items", "Edited", identifier=child, collection_id=second)
        [item] = self.store.entries("items")
        self.assertEqual((item.id, item.name, item.collection_id, item.collection_name),
                         (child, "Edited", second, "Renamed"))
        self.store.set_archived("collections", first, True)
        with self.assertRaisesRegex(model.DataError, "active collection"):
            self.store.save("items", "Wrong parent", identifier=child, collection_id=first)
        self.store.set_archived("items", child, True)
        self.assertEqual(self.store.entries("items"), [])
        self.store.set_archived("collections", second, True)
        store = relational.RelationalStore(self.root)
        self.assertEqual(store.entries("items", archived=True)[0].collection_id, second)
        self.assertEqual(len(store.entries("collections", archived=True)), 2)
        with self.assertRaisesRegex(model.DataError, "active collection"):
            store.set_archived("items", child, False)
        store.set_archived("collections", second, False)
        store.set_archived("items", child, False)
        self.assertEqual(store.entries("items"), [item])

    def test_foreign_key_enforced_by_sqlite(self):
        with self.assertRaises(model.DataError) as failure, model.open_database(self.store.file) as database:
            database.execute("INSERT INTO items(name,collection_id) VALUES ('Orphan',999)")
        self.assertIsInstance(failure.exception.__cause__, sqlite3.IntegrityError)
        self.assertEqual(failure.exception.__cause__.sqlite_errorname, "SQLITE_CONSTRAINT_FOREIGNKEY")
        self.assertEqual(self.store.entries("items"), [])

    def test_csv_quotes_and_preserves_order_without_overwriting(self):
        target = self.root / "items.csv"
        rows = [('Écho, "quoted"', "Parent"), ("=1+1", "Parent")]
        self.assertEqual(relational.export_csv(target, ("Name", "Collection"), rows), 2)
        with target.open(encoding="utf-8", newline="") as stream:
            self.assertEqual(list(csv.reader(stream)),
                             [["Name", "Collection"], ['Écho, "quoted"', "Parent"], ["'=1+1", "Parent"]])
        before = target.read_bytes()
        with self.assertRaisesRegex(model.DataError, "already exists"):
            relational.export_csv(target, ("Name",), [])
        self.assertEqual(target.read_bytes(), before)
