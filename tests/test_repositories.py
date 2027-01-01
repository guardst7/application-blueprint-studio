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
from application_blueprint_studio.metadata import MetadataRepository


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
        self.assertEqual(library.check()["schema_version"], 4)
        with self.db.connect() as connection:
            self.assertEqual(connection.execute("PRAGMA foreign_keys").fetchone()[0], 1)
            self.assertEqual(connection.execute("PRAGMA journal_mode").fetchone()[0], "wal")
        with self.assertRaisesRegex(StudioError, "not the blueprints"):
            library.restore(backup)

    def test_blueprint_metadata_migration_preserves_records_and_supports_crud(self):
        migrations = self.root / "blueprint-migrations"
        shutil.copytree(resource("migrations") / "blueprints", migrations)
        (migrations / "0002_blueprint_metadata.sql").unlink()
        (migrations / "0003_normalized_metadata_keywords.sql").unlink()
        (migrations / "0004_color_palettes.sql").unlink()
        legacy = Database(self.root / "metadata", "blueprints", migration_root=migrations)
        legacy.initialize()
        with legacy.connect(write=True) as connection:
            connection.execute("INSERT INTO blueprints VALUES ('python-tkinter','2026-01-01T00:00:00Z')")
        migrated = Database(legacy.directory, "blueprints")
        report = migrated.migrate()
        self.assertEqual(report["schema_version"], 4)
        self.assertTrue(Path(report["backup"]).is_file())
        metadata = MetadataRepository(migrated)
        original = metadata.get("python-tkinter")
        self.assertEqual(original["name"], "Python Tkinter Desktop")
        self.assertEqual(original["category"], "Desktop App")
        self.assertEqual(original["technologies"], ["Python", "SQLite", "Tkinter"])
        self.assertEqual(metadata.search(category="Desktop App", technology="Tkinter")[0]["blueprint_id"], "python-tkinter")
        metadata.maintain_catalog("technology", "add", "Custom UI")
        updated = metadata.update("python-tkinter", {"technologies": ["Custom UI"], "keywords": ["offline app"],
            "description": "Owner description", "category": None})
        self.assertEqual(updated["keywords"], ["offline app"])
        self.assertIsNone(updated["category"])
        self.assertEqual(metadata.search(query="OWNER")[0]["name"], "Python Tkinter Desktop")
        metadata.maintain_catalog("technology", "rename", "Custom UI", "Custom Widgets")
        self.assertEqual(metadata.get("python-tkinter")["technologies"], ["Custom Widgets"])
        metadata.maintain_catalog("technology", "remove", "Custom Widgets")
        cleared = metadata.remove("python-tkinter", ["keywords", "description"])
        self.assertEqual(cleared["keywords"], [])
        self.assertEqual(cleared["description"], "")
        with migrated.connect() as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM blueprints WHERE blueprint_key='python-tkinter'").fetchone()[0], 1)
            self.assertEqual(connection.execute("SELECT count(*) FROM metadata_keywords").fetchone()[0], 5)

    def test_keyword_normalization_preserves_populated_metadata_and_entries(self):
        migrations = self.root / "blueprint-migrations-v2"
        shutil.copytree(resource("migrations") / "blueprints", migrations)
        (migrations / "0003_normalized_metadata_keywords.sql").unlink()
        (migrations / "0004_color_palettes.sql").unlink()
        old = Database(self.root / "populated", "blueprints", migration_root=migrations)
        old.initialize()
        with old.connect(write=True) as connection:
            connection.executemany("INSERT INTO blueprints VALUES (?,?)", (("desktop-app", "before"), ("web-app", "before")))
            category = connection.execute("SELECT category_id FROM metadata_categories WHERE name='Desktop App'").fetchone()[0]
            connection.executemany("INSERT INTO blueprint_metadata VALUES (?,?,?,?,?,?)", (
                ("desktop-app", "Owner desktop", "Custom description", category, "Keep desktop instructions", "Custom desktop requirements"),
                ("web-app", "Owner web", "Custom web description", None, "Keep web instructions", "Custom web requirements")))
            python_id = connection.execute("SELECT technology_id FROM metadata_technologies WHERE name='Python'").fetchone()[0]
            windows_id = connection.execute("SELECT platform_id FROM metadata_platforms WHERE name='Windows'").fetchone()[0]
            connection.executemany("INSERT INTO blueprint_metadata_technologies VALUES (?,?)", (("desktop-app", python_id), ("web-app", python_id)))
            connection.executemany("INSERT INTO blueprint_metadata_platforms VALUES (?,?)", (("desktop-app", windows_id), ("web-app", windows_id)))
            connection.executemany("INSERT INTO blueprint_metadata_keywords VALUES (?,?)", (
                ("desktop-app", "Shared tag"), ("web-app", "Shared tag"), ("web-app", "web-only")))
            version_id = connection.execute("INSERT INTO blueprint_versions(blueprint_key,version_label,imported_at) VALUES ('desktop-app','1.0.0','before')").lastrowid
            content = b"owner package bytes"
            connection.execute("INSERT INTO blueprint_entries(version_id,relative_path,path_key,entry_kind,content,file_size,sha256,portable_mode) VALUES (?,?,?,?,?,?,?,?)",
                (version_id, "README.md", "readme.md", "file", content, len(content), hashlib.sha256(content).hexdigest(), 420))
        upgraded = Database(old.directory, "blueprints")
        upgraded.migrate()
        from application_blueprint_studio.metadata import MetadataRepository
        metadata = MetadataRepository(upgraded)
        desktop = metadata.get("desktop-app")
        web = metadata.get("web-app")
        with self.assertRaisesRegex(StudioError, "already exists"):
            metadata.maintain_catalog("keyword", "add", "shared TAG")
        self.assertEqual((desktop["name"], desktop["description"], desktop["generation_instructions"], desktop["prerequisites"]),
                         ("Owner desktop", "Custom description", "Keep desktop instructions", "Custom desktop requirements"))
        self.assertEqual(desktop["keywords"], ["Shared tag"])
        self.assertEqual(web["keywords"], ["Shared tag", "web-only"])
        self.assertEqual(desktop["technologies"], ["Python"])
        self.assertEqual(web["technologies"], ["Python"])
        metadata.associate("desktop-app", "technology", "Python")
        self.assertEqual(metadata.get("desktop-app")["technologies"], ["Python"])
        with upgraded.connect() as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM metadata_keywords WHERE name='Shared tag'").fetchone()[0], 1)
            self.assertEqual(connection.execute("SELECT count(*) FROM blueprint_metadata_keywords WHERE keyword_id NOT IN (SELECT keyword_id FROM metadata_keywords)").fetchone()[0], 0)
            self.assertEqual(connection.execute("SELECT content FROM blueprint_entries WHERE relative_path='README.md'").fetchone()[0], b"owner package bytes")
            self.assertEqual(connection.execute("PRAGMA foreign_key_check").fetchall(), [])
        metadata.associate("desktop-app", "keyword", "Shared tag", add=False)
        self.assertNotIn("Shared tag", metadata.get("desktop-app")["keywords"])
        self.assertIn("Shared tag", metadata.get("web-app")["keywords"])
        self.assertIn("Shared tag", metadata.catalog("keyword"))
        metadata.maintain_catalog("keyword", "rename", "Shared tag", "Shared label")
        self.assertIn("Shared label", metadata.get("web-app")["keywords"])
        metadata.maintain_catalog("keyword", "remove", "Shared label")
        self.assertNotIn("Shared label", metadata.get("web-app")["keywords"])
        with upgraded.connect() as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM blueprints").fetchone()[0], 2)
            self.assertEqual(connection.execute("PRAGMA foreign_key_check").fetchall(), [])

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
