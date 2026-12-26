"""Portable snapshot, import, round-trip and defensive package validation tests."""

from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

from application_blueprint_studio.contracts import contract, resolve_setup
from application_blueprint_studio.domain import StudioError, strict_json
from application_blueprint_studio.library import BlueprintRepository, check_library
from application_blueprint_studio.packages import Entry, export_package, load_package, validate_entries
from application_blueprint_studio.repositories import Database
from fixture_package import config, fixture


class PackageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.package = validate_entries(fixture())
        self.database = Database(self.root / "runtime", "blueprints", check_library)
        self.database.initialize()
        self.library = BlueprintRepository(self.database)

    def test_roundtrip_zip_preserves_all_portable_bytes_and_modes(self):
        self.library.install(self.package)
        target = self.root / "fixture.zip"
        _, snapshot = self.library.snapshot("synthetic-contract", "1.0.0")
        self.assertFalse(export_package(snapshot, target, "zip")["mode_loss"])
        restored = load_package(target)
        self.assertEqual(snapshot.entries, restored.entries)
        self.assertEqual(snapshot.digest, restored.digest)
        self.database.check()
        with self.assertRaises(StudioError) as failure:
            self.library.install(restored)
        self.assertEqual(failure.exception.code, 4)
        with self.assertRaises(StudioError):
            export_package(snapshot, target, "zip")

    def test_generation_package_does_not_require_documentation_or_governance_samples(self):
        entries = []
        for entry in fixture():
            if entry.path in {"README.md", "LICENSE", "CHANGELOG.md", "docs/guide.md", "examples/default.json"}:
                continue
            if entry.path == "blueprint.json":
                import json
                manifest = json.loads(entry.content)
                manifest.pop("certification_samples", None)
                manifest["checks"] = [check for check in manifest["checks"] if check["phase"] == "generation"]
                from application_blueprint_studio.domain import canonical
                entry = Entry(entry.path, canonical(manifest))
            entries.append(entry)
        package = validate_entries(entries)
        self.assertEqual(package.manifest["blueprint_id"], "synthetic-contract")

    def test_directory_reports_permission_fidelity(self):
        destination = self.root / "exported"
        result = export_package(self.package, destination, "directory")
        copied = load_package(destination)
        self.assertEqual([(e.path, e.content) for e in copied.entries], [(e.path, e.content) for e in self.package.entries])
        self.assertEqual(result["mode_loss"], copied.digest != self.package.digest)

    def test_folder_layout_reports_missing_controls_and_templates(self):
        source = self.root / "source"
        source.mkdir()
        with self.assertRaisesRegex(StudioError, r"blueprint\.json and schema\.json"):
            load_package(source)
        for entry in self.package.entries:
            if entry.path in {"blueprint.json", "schema.json"}:
                (source / entry.path).write_bytes(entry.content)
        (source / "reference").mkdir()
        with self.assertRaisesRegex(StudioError, r"missing a templates/ folder\. Build the portable package"):
            load_package(source)
        (source / "templates").mkdir()
        with self.assertRaisesRegex(StudioError, "must contain at least one file"):
            load_package(source)

    def test_compare_inspect_and_immutable_delete(self):
        self.library.install(self.package)
        updated = fixture("1.1.0") + [Entry("templates/new.txt", b"another\n")]
        self.library.install(validate_entries(updated))
        self.assertEqual(len(self.library.versions()), 2)
        files = self.library.describe("synthetic-contract", "1.0.0", files=True)["files"]
        self.assertTrue(all("content" not in item for item in files))
        self.assertTrue(self.library.inspect("synthetic-contract", "1.0.0", "templates/icon.bin")["binary"])
        compare = self.library.compare("synthetic-contract", "1.0.0", "1.1.0", "templates/new.txt")
        self.assertIn("+another", compare["text_diff"])
        with self.assertRaises(StudioError):
            with self.database.connect(write=True) as connection:
                connection.execute("DELETE FROM blueprint_entries WHERE relative_path='templates/icon.bin'")
        with self.assertRaises(StudioError):
            self.library.lifecycle("activate", "synthetic-contract", "1.0.0", "fixture")
        self.library.lifecycle("delete", "synthetic-contract", "1.0.0", "fixture")
        self.assertEqual([row["version"] for row in self.library.versions()], ["1.1.0"])

    def test_import_does_not_leave_an_unsealed_snapshot_on_failure(self):
        with patch("application_blueprint_studio.library._snapshot", side_effect=StudioError(5, "test", "test")):
            with self.assertRaises(StudioError):
                self.library.install(self.package)
        self.assertEqual(self.library.versions(), [])
        self.database.check()

    def test_reject_unsafe_paths_and_untrusted_template_constructs(self):
        for name in ["../outside", "C:/outside", "//host/share", "a:ads", "templates/CON.txt",
                     "templates//a", "templates/file.", "templates/../x", "Templates/another", "templates/.env",
                     "templates/.abs-provenance.json"]:
            with self.subTest(name=name), self.assertRaises(StudioError):
                validate_entries(fixture() + [Entry(name, b"file")])
        entries = [Entry(e.path, b"{{ project.__class__ }}") if e.path.endswith("sample.py") else e for e in fixture()]
        with self.assertRaisesRegex(StudioError, "Unsafe or unsupported"):
            validate_entries(entries)

    def test_zip_symlink_duplicate_and_traversal_rejected(self):
        for index, name in enumerate(["../outside", "C:/outside", "templates/link"]):
            target = self.root / f"bad-{index}.zip"
            info = ZipInfo(name)
            info.create_system = 3
            if name.endswith("link"):
                info.external_attr = (stat.S_IFLNK | 0o777) << 16
            with ZipFile(target, "w") as archive:
                archive.writestr(info, b"outside")
            with self.subTest(name=name), self.assertRaises(StudioError):
                load_package(target)
        target = self.root / "case.zip"
        with ZipFile(target, "w") as archive:
            archive.writestr("folder/File", "one")
            archive.writestr("folder/file", "two")
        with self.assertRaises(StudioError):
            load_package(target)

    def test_contract_validation_default_and_boolean_distinction(self):
        contract("blueprint-manifest")
        contract("project-setup")
        result = resolve_setup(config(), self.package.manifest, self.package.schema, self.package.digest)
        self.assertEqual(result["options"], {"demo": False})
        with self.assertRaises(StudioError):
            resolve_setup(config(options={"demo": 1}), self.package.manifest, self.package.schema, self.package.digest)
        for raw in (b'{"a":1,"a":2}', b'{"a":1e999}', b'{"a":NaN}', b'"\\ud800"', b"[" * 60 + b"]" * 60):
            with self.subTest(raw=raw), self.assertRaises(StudioError):
                strict_json(raw, source="fixture")
        with self.assertRaises(StudioError):
            validate_entries(fixture(manifest_update={"unknown": True}))
