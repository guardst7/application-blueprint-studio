"""Exercise metadata imports against real disposable SQLite libraries."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from application_blueprint_studio.application import Studio
from application_blueprint_studio.domain import StudioError, canonical
from application_blueprint_studio.metadata import CATALOGS, METADATA_FIELDS
from application_blueprint_studio.packages import Entry, METADATA_FILE, load_package, validate_entries
from application_blueprint_studio.processes import platform_id
from fixture_package import config, fixture, metadata_fixture


KEY = "synthetic-contract"
COMPLETE = {
    "name": "Imported Fixture",
    "description": "Discovery fixture\nSecond paragraph.",
    "category": " Workspace ",
    "technologies": [" python ", "PYTHON", "Special toolkit", "Élan", "élan"],
    "platforms": ["windows", "New Platform"],
    "keywords": ["Imported", "imported", " Shared "],
    "generation_instructions": "First step\nSecond step",
    "prerequisites": "First dependency\nSecond dependency",
}


class MetadataImportTests(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.studio = Studio(self.root / "data")
        self.database = self.studio.databases["blueprints"]
        self.database.initialize()

    def package(self, version="1.0.0", metadata=None, *, path="incoming", **options):
        return metadata_fixture(self.root / path, version, metadata=metadata, **options)

    def state(self):
        with self.database.connect() as db:
            return list(db.iterdump())

    def conflict(self, path):
        before = self.state()
        with self.assertRaises(StudioError) as raised:
            self.studio.install(path)
        self.assertEqual(raised.exception.reason, "metadata-conflict")
        self.assertEqual(self.state(), before)
        return raised.exception.data["metadata_comparison"]

    def integrity(self):
        self.assertEqual(self.database.check()["schema_version"], 4)
        with self.database.connect() as db:
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_directory_zip_normalized_storage_and_snapshot_fidelity(self):
        directory = self.package(metadata=COMPLETE)
        with self.database.connect() as db:
            schema = [tuple(row) for row in db.execute("SELECT * FROM sqlite_schema")]
            python_id = db.execute("SELECT technology_id FROM metadata_technologies WHERE name='Python'").fetchone()[0]
        first = self.studio.install(directory)
        second_key = "another-fixture"
        archive = self.package(metadata=COMPLETE, path="another.zip", manifest_update={
            "blueprint_id": second_key})
        self.studio.install(archive)
        reopened = Studio(self.studio.data)
        metadata = reopened.metadata.get(KEY)
        expected = dict(COMPLETE, blueprint_id=KEY, category="Workspace",
                        technologies=["Python", "Special toolkit", "Élan", "élan"],
                        platforms=["New Platform", "Windows"], keywords=["Imported", "Shared"])
        self.assertEqual(metadata, expected)
        self.assertEqual(reopened.metadata.get(second_key), dict(expected, blueprint_id=second_key))
        with self.database.connect() as db:
            self.assertEqual([tuple(row) for row in db.execute("SELECT * FROM sqlite_schema")], schema)
            self.assertEqual([row[0] for row in db.execute(
                "SELECT blueprint_key FROM blueprint_metadata_technologies WHERE technology_id=? ORDER BY 1",
                (python_id,))], [second_key, KEY])
            for kind, field in (("category", "category"), ("technology", "technologies"),
                                ("platform", "platforms"), ("keyword", "keywords")):
                table, _, relation = CATALOGS[kind]
                self.assertEqual(db.execute(f"SELECT COUNT(*) FROM {table} WHERE name IN "
                    "('Workspace','Special toolkit','New Platform','Imported')").fetchone()[0], 1)
                if relation:
                    self.assertEqual(db.execute(f"SELECT COUNT(*) FROM {relation}").fetchone()[0],
                                     2 * len(expected[field]))
        reopened.metadata.update(KEY, {"name": "Edited after installation"})
        detached = self.root / "detached.zip"
        reopened.export(KEY, "1.0.0", detached, "zip")
        exported = load_package(detached)
        self.assertEqual(first["digest"], exported.digest)
        self.assertEqual(exported.entries, load_package(directory).entries)
        self.assertEqual(next(entry.content for entry in exported.entries if entry.path == METADATA_FILE), canonical(COMPLETE))
        self.assertNotEqual(first["digest"], validate_entries(fixture()).digest)
        self.integrity()

    def test_partial_defaults_identical_and_no_metadata_versions(self):
        first = self.package(metadata={"technologies": [" Python ", "HTML"], "category": "desktop app"})
        self.studio.install(first)
        initial = self.studio.metadata.get(KEY)
        self.assertEqual(initial, {
            "blueprint_id": KEY, "name": "Synthetic Contract", "description": "Fixture for engine regression tests",
            "category": "Desktop App", "technologies": ["HTML", "Python"], "platforms": [], "keywords": [],
            "generation_instructions": "", "prerequisites": "",
        })
        equivalent = self.package("1.1.0", {"technologies": ["PYTHON", " html", "python"],
                                            "category": "DESKTOP APP"}, path="equivalent.zip")
        self.studio.install(equivalent)
        self.studio.install(self.package("1.2.0", path="missing"))
        self.studio.install(self.package("1.3.0", {}, path="empty"))
        self.assertEqual(self.studio.metadata.get(KEY), initial)
        with self.assertRaises(StudioError) as duplicate:
            self.studio.install(equivalent, metadata_resolution="overwrite")
        self.assertEqual(duplicate.exception.reason, "version-exists")

    def test_conflict_keep_overwrite_and_clear_preserve_unrelated_relationships(self):
        self.studio.install(self.package(metadata=COMPLETE))
        other = self.package(metadata=COMPLETE, path="shared", manifest_update={
            "blueprint_id": "shared-fixture"})
        self.studio.install(other)
        initial = self.studio.metadata.get(KEY)
        shared = self.studio.metadata.get("shared-fixture")
        patch = {"name": "", "category": None, "description": "", "technologies": ["Python", "Brand New"],
                 "platforms": [], "keywords": [], "generation_instructions": "", "prerequisites": initial["prerequisites"]}
        keep = self.package("1.1.0", patch, path="keep")
        report = self.conflict(keep)
        self.assertEqual(set(report["fields"]), set(METADATA_FIELDS))
        self.assertEqual(report["changed_fields"], [field for field in METADATA_FIELDS if field != "prerequisites"])
        self.assertEqual(report["fields"]["technologies"]["added"], ["Brand New"])
        self.assertIn("Special toolkit", report["fields"]["technologies"]["removed"])
        self.assertEqual(report["fields"]["prerequisites"]["status"], "unchanged")
        self.studio.install(keep, metadata_resolution="keep-existing", expected_review=report["review"])
        self.assertEqual(self.studio.metadata.get(KEY), initial)
        self.assertNotIn("Brand New", self.studio.metadata.catalog("technology"))
        del patch["prerequisites"]
        overwrite = self.package("1.2.0", patch, path="overwrite.zip")
        report = self.conflict(overwrite)
        self.assertEqual(report["fields"]["prerequisites"], {
            "status": "omitted", "existing": initial["prerequisites"], "incoming": initial["prerequisites"]})
        self.studio.install(overwrite, metadata_resolution="overwrite", expected_review=report["review"])
        self.assertEqual(self.studio.metadata.get(KEY), dict(initial, **dict(patch, technologies=["Brand New", "Python"])))
        self.assertEqual(self.studio.metadata.get("shared-fixture"), shared)
        for kind, shared_name in (("technology", "Special toolkit"), ("platform", "New Platform"), ("keyword", "Shared"),
                                  ("category", "Workspace")):
            self.assertIn(shared_name, self.studio.metadata.catalog(kind))
        self.integrity()

    def test_review_pin_rejects_changes_to_source_or_installed_metadata(self):
        self.studio.install(self.package())
        incoming = self.package("1.1.0", {"name": "Reviewed"}, path="retry")
        review = self.conflict(incoming)["review"]
        for changed_source in (True, False):
            with self.subTest(changed_source=changed_source):
                if changed_source:
                    (incoming / METADATA_FILE).write_bytes(b'{"name":"Unreviewed"}')
                else:
                    self.studio.metadata.update(KEY, {"prerequisites": "Concurrent edit to an omitted field"})
                before = self.state()
                with self.assertRaises(StudioError) as raised:
                    self.studio.install(incoming, metadata_resolution="overwrite", expected_review=review)
                self.assertEqual(raised.exception.reason, "metadata-review-changed")
                self.assertEqual(self.state(), before)
                review = self.conflict(incoming)["review"]

    def test_invalid_files_write_nothing(self):
        source = self.package()
        before = self.state()
        for raw in (b"{", b'{"name":"one","name":"two"}', b"[]", b'{"unsupported":true}', b'{"name":null}',
                    b'{"description":42}', b'{"generation_instructions":[]}', b'{"prerequisites":{}}',
                    b'{"category":3}', b'{"category":""}', b'{"platforms":["  "]}', b'{"technologies":[0]}',
                    b'{"keywords":"word"}', canonical({"category": "bad\x00label"})):
            with self.subTest(raw=raw):
                (source / METADATA_FILE).write_bytes(raw)
                with self.assertRaises(StudioError) as raised:
                    self.studio.install(source)
                self.assertEqual(raised.exception.code, 2)
                self.assertEqual(self.state(), before)

    def test_sql_failure_rolls_back_version_text_catalogs_and_associations(self):
        self.studio.install(self.package(metadata=COMPLETE))
        incoming = self.package("1.1.0", {"name": "Replaced", "category": "New Category",
            "technologies": ["New Tech"], "platforms": ["Other Platform"], "keywords": ["Fail"]}, path="rollback")
        self.conflict(incoming)
        with self.database.connect(write=True) as db:
            db.execute("""CREATE TRIGGER reject_keyword BEFORE INSERT ON blueprint_metadata_keywords
                BEGIN SELECT RAISE(ABORT, 'test association failure'); END""")
        before = self.state()
        with self.assertRaises(StudioError) as raised:
            self.studio.install(incoming, metadata_resolution="overwrite")
        self.assertEqual(raised.exception.reason, "database-error")
        self.assertEqual(self.state(), before)
        with self.database.connect(write=True) as db:
            db.execute("DROP TRIGGER reject_keyword")
        self.integrity()

    def test_generate_with_metadata_and_existing_web_archive(self):
        self.studio.databases["application"].initialize()
        projects = self.root / "projects"
        projects.mkdir()
        host = platform_id()
        self.studio.install(self.package(metadata=COMPLETE, targets=[host]))
        result = self.studio.generation.create(config(projects, targets=[host]), allow_execute=True)
        self.assertEqual(result["verification"], "passed")
        self.assertFalse((Path(result["destination"]) / METADATA_FILE).exists())

        checkout = Path(__file__).resolve().parents[1]
        archive = checkout / "artifacts/blueprints/python-web-1.0.0.zip"
        source = archive if archive.is_file() else checkout / "blueprints/python-web"
        web = load_package(source)
        self.assertIsNone(web.metadata)
        self.studio.install(source)
        sample = next(entry.content for entry in web.entries if entry.path == "examples/default.json")
        setup = dict(json.loads(sample), repository_parent=str(projects))
        result = self.studio.generation.create(setup, allow_execute=True)
        self.assertEqual(result["verification"], "passed")
        self.integrity()
