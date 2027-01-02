"""Exercise the headless command contract across real subprocess entry points."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from application_blueprint_studio.application import Studio
from application_blueprint_studio.packages import export_package, validate_entries
from application_blueprint_studio.processes import platform_id
from fixture_package import config, fixture, metadata_fixture, review_fixture


class CommandTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.data = self.root / "data"

    def call(self, *args, code=0, status=None):
        environment = {key: value for key, value in os.environ.items() if key not in {"DISPLAY", "WAYLAND_DISPLAY"}}
        result = subprocess.run([sys.executable, "-m", "application_blueprint_studio", "--data-dir", str(self.data),
                                 "--json", *args], capture_output=True, text=True, env=environment, timeout=30)
        self.assertEqual(result.returncode, code, result.stderr + result.stdout)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["code"], code)
        self.assertEqual(payload["contract_version"], 1)
        if status is not None:
            self.assertEqual(payload["status"], status)
        self.assertEqual(result.stderr, "")
        return payload["data"]

    def test_cli_generation_check_review_requires_explicit_decision(self):
        host = platform_id()
        self.call("database", "initialize", "--database", "application", "--confirm")
        self.call("database", "initialize", "--database", "blueprints", "--confirm")
        archive = self.root / "review.zip"
        export_package(review_fixture(host), archive, "zip")
        self.call("blueprint", "import", "--source", str(archive))
        setup = self.root / "setup.json"
        setup.write_text(json.dumps(config(self.root, targets=[host])), encoding="utf-8")
        pending = self.call("project", "create", "--config", str(setup), "--allow-execute",
                            code=3, status="review-required")
        self.assertEqual(pending["verification"], "review-required")
        self.assertEqual([item["status"] for item in pending["checks"]], ["failed", "blocked", "passed"])
        args = ("--job", pending["job_id"], "--review", pending["review"])
        self.call("project", "publish", *args, code=8)
        self.assertFalse((self.root / "example").exists())
        self.assertEqual(self.call("history", "show", "--job", pending["job_id"])["result"], pending)
        result = self.call("project", "publish", *args, "--confirm", status="succeeded")
        self.assertEqual(result["verification"], "warnings")
        self.assertTrue((self.root / "example" / ".abs-provenance.json").is_file())

    def test_headless_doctor_and_errors(self):
        diagnostic = self.call("doctor")
        self.assertEqual(diagnostic["databases"]["blueprints"]["code"], "database-missing")
        self.assertFalse(self.data.exists())
        self.call("blueprint", "list", code=3)
        self.call("blueprint", "missing", code=2)
        self.call("blueprint", "import", code=2)
        self.call("database", "initialize", "--database", "blueprints", code=8)
        self.assertIn("Application Blueprint Studio", self.call("--help")["help"])
        result = subprocess.run([sys.executable, "-c", "import sys; from application_blueprint_studio.cli import main; "
                                 "main(['--json', 'doctor']); assert 'tkinter' not in sys.modules"],
                                capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_palette_lifecycle_and_generation(self):
        studio = Studio(self.data)
        studio.startup()
        capability = {"output": "__PROJECT_ID__/palette-bundle.json", "required_roles": ["text", "surface"],
                      "optional_roles": ["chart"], "contrast_pairs": [["text", "surface"]]}
        for version, update in (("1.0.0", {}), ("1.1.0", {"palette": capability})):
            archive = self.root / f"fixture-{version}.zip"
            export_package(validate_entries(fixture(version, manifest_update=update)), archive, "zip")
            studio.install(archive)

        def package(name, text, surface):
            source = self.root / name
            source.mkdir()
            (source / "README.md").write_bytes(b"Palette documentation\r\n")
            (source / "swatches.png").write_bytes(b"test asset bytes")
            tokens = {"name": name, "variant": "dark", "colorSpace": "sRGB",
                      "source": {"app": "Fixture source"}, "extra": [1, 2],
                      "colors": {"text": text, "surface": surface, "chart": "#88AA00"}}
            (source / "tokens.json").write_text(json.dumps(tokens), encoding="utf-8")
            return source, tokens

        first, tokens = package("first-dark", "#ffffff", "#000000")
        second, _ = package("second-dark", "#ffeecc", "#221100")
        invalid, _ = package("bad-colors", "#gggggg", "#000000")
        incompatible, _ = package("low-contrast", "#eeeeee", "#ffffff")
        for source in (first, second, incompatible):
            self.call("palette", "import", "--source", str(source))
        self.call("palette", "import", "--source", str(first), code=4)
        self.call("palette", "import", "--source", str(invalid), code=2)
        self.assertEqual(len(self.call("palette", "list")["palettes"]), 3)
        self.assertEqual(len(self.call("palette", "search", "--query", "fixture #ffeecc")["palettes"]), 1)
        first.rename(self.root / "detached")
        inspected = self.call("palette", "show", "--id", "first-dark")
        self.assertEqual(inspected["tokens"], tokens)
        self.assertEqual(studio.palettes.asset("first-dark", "README.md"), b"Palette documentation\r\n")
        self.assertEqual(studio.palettes.asset("first-dark", "swatches.png"), b"test asset bytes")
        self.assertEqual(studio.palettes.asset("first-dark", "tokens.json"),
                         (self.root / "detached" / "tokens.json").read_bytes())

        def setup(name, version=None):
            path = self.root / f"{name}.json"
            options = config(self.root, slug=name)
            if version:
                options["blueprint_version"] = version
            path.write_text(json.dumps(options), encoding="utf-8")
            return str(path)

        for name, arguments, default in (
            ("zero", [], None),
            ("single", ["--palette", "first-dark"], "first-dark"),
            ("multi", ["--palette", "second-dark", "--palette", "first-dark",
                       "--default-palette", "second-dark"], "second-dark"),
        ):
            path = setup(name)
            plan = self.call("project", "plan", "--config", path, *arguments)
            self.call("project", "create", "--config", path, "--allow-execute", *arguments)
            project = self.root / name
            bundle = json.loads((project / "fixture_app/palette-bundle.json").read_bytes())
            provenance = json.loads((project / ".abs-provenance.json").read_bytes())
            self.assertEqual(bundle, plan["palette_bundle"])
            self.assertEqual(bundle, provenance["palette_bundle"])
            self.assertEqual(bundle["default"], default)
            self.assertEqual(len(bundle["palettes"]), ("zero", "single", "multi").index(name))
            self.assertFalse((project / "swatches.png").exists())

        path = setup("rejected")
        for arguments in (("--palette", "missing"), ("--palette", "low-contrast"),
                          ("--palette", "first-dark", "--default-palette", "second-dark"),
                          ("--palette", "first-dark", "--palette", "second-dark")):
            self.call("project", "plan", "--config", path, *arguments, code=2)
        old = setup("legacy", "1.0.0")
        self.assertNotIn("palette_bundle", self.call("project", "plan", "--config", old))
        self.call("project", "plan", "--config", old, "--palette", "first-dark", code=2)
        replacement, updated = package("replacement", "#eeeeee", "#110011")
        self.assertEqual(self.call("palette", "update", "--id", "first-dark", "--source",
                                   str(replacement))["tokens"], updated)
        self.call("palette", "remove", "--id", "first-dark", "--confirm")
        self.call("palette", "show", "--id", "first-dark", code=2)
        bundle = json.loads((self.root / "single/fixture_app/palette-bundle.json").read_bytes())
        self.assertEqual(bundle["palettes"][0]["tokens"], tokens)
        self.assertEqual(studio.databases["blueprints"].check()["schema_version"], 4)

    def test_blueprint_metadata_cli_json_catalog_and_search(self):
        self.call("database", "initialize", "--database", "application", "--confirm")
        self.call("database", "initialize", "--database", "blueprints", "--confirm")
        archive = self.root / "metadata-fixture.zip"
        export_package(validate_entries(fixture()), archive, "zip")
        self.call("blueprint", "import", "--source", str(archive))
        self.call("blueprint", "metadata", "catalog", "--kind", "category", "--operation", "add", "--name", "Testing App")
        self.call("blueprint", "metadata", "catalog", "--kind", "technology", "--operation", "add", "--name", "Python UI")
        self.call("blueprint", "metadata", "catalog", "--kind", "platform", "--operation", "add", "--name", "FreeBSD")
        self.call("blueprint", "metadata", "catalog", "--kind", "keyword", "--operation", "add", "--name", "Reusable tag")
        changed = self.call("blueprint", "metadata", "update", "--id", "synthetic-contract", "--name", "Fixture Desktop",
                            "--description", "Local CRUD application", "--category", "Testing App", "--technology", "Python UI",
                            "--platform", "FreeBSD", "--keyword", "CRUD", "--generation-instructions", "Keep it local",
                            "--prerequisites", "Python 3.12")
        self.assertEqual(changed["technologies"], ["Python UI"])
        self.assertIn("CRUD", self.call("blueprint", "metadata", "catalog", "--kind", "keyword")["values"])
        self.call("blueprint", "metadata", "associate", "--id", "synthetic-contract", "--kind", "keyword", "--name", "Reusable tag")
        self.call("blueprint", "metadata", "associate", "--id", "synthetic-contract", "--kind", "keyword", "--name", "Reusable tag", "--remove")
        self.assertIn("Reusable tag", self.call("blueprint", "metadata", "catalog", "--kind", "keyword")["values"])
        self.assertEqual(self.call("blueprint", "metadata", "search", "--query", "crud", "--category", "Testing App",
                                   "--technology", "Python UI", "--platform", "FreeBSD")["blueprints"][0]["blueprint_id"], "synthetic-contract")
        self.call("blueprint", "metadata", "catalog", "--kind", "technology", "--operation", "rename", "--name", "Python UI", "--new-name", "Python Widgets")
        self.call("blueprint", "metadata", "catalog", "--kind", "platform", "--operation", "remove", "--name", "FreeBSD")
        self.assertEqual(self.call("blueprint", "metadata", "show", "--id", "synthetic-contract")["generation_instructions"], "Keep it local")
        cleared = self.call("blueprint", "metadata", "clear", "--id", "synthetic-contract", "--field", "keywords")
        self.assertEqual(cleared["keywords"], [])

    def test_import_metadata_cli_conflict_and_resolution(self):
        self.call("database", "initialize", "--database", "blueprints", "--confirm")
        first = metadata_fixture(self.root / "first", metadata={"name": "Original", "category": "CLI Demo",
                                                               "keywords": ["Original tag"]})
        self.call("blueprint", "import", "--source", str(first))
        for version, choice in (("1.1.0", "keep-existing"), ("1.2.0", "overwrite")):
            with self.subTest(choice=choice):
                candidate = metadata_fixture(self.root / f"{version}.zip", version,
                    metadata={"name": "Updated", "category": "cli demo", "keywords": ["New tag"]})
                args = ("blueprint", "import", "--source", str(candidate))
                comparison = self.call(*args, code=4)["metadata_comparison"]
                self.assertEqual(comparison["version"], version)
                self.assertEqual(comparison["changed_fields"], ["name", "keywords"])
                self.assertEqual(comparison["fields"]["name"], {
                    "existing": "Original", "incoming": "Updated", "status": "changed"})
                self.assertEqual(comparison["fields"]["category"]["status"], "unchanged")
                self.assertEqual(comparison["fields"]["description"]["status"], "omitted")
                versions = self.call("blueprint", "list")["versions"]
                self.assertNotIn(version, [item["version"] for item in versions])
                self.assertEqual(self.call("blueprint", "metadata", "catalog", "--kind", "keyword",
                                           "--operation", "list")["values"], ["Original tag"])
                if choice == "keep-existing":
                    result = subprocess.run([sys.executable, "-m", "application_blueprint_studio",
                                             "--data-dir", str(self.data), *args],
                                            capture_output=True, text=True, timeout=30)
                    self.assertEqual(result.returncode, 4)
                    self.assertEqual(result.stdout, "")
                    for text in ("Keep Existing", "Overwrite", "Original", "Updated", "changed", "unchanged", "omitted"):
                        self.assertIn(text, result.stderr)
                self.call(*args, "--metadata-resolution", choice, "--expected-metadata-review", comparison["review"])
                installed = self.call("blueprint", "metadata", "show", "--id", "synthetic-contract")
                self.assertEqual(installed["name"], "Original" if choice == "keep-existing" else "Updated")
        self.assertEqual(installed["keywords"], ["New tag"])

    def test_certification_and_generation_through_headless_entry_point(self):
        for database in ("application", "blueprints"):
            self.call("database", "initialize", "--database", database, "--confirm")
        host = platform_id()
        package = validate_entries(fixture(targets=[host]))
        archive = self.root / "fixture.zip"
        export_package(package, archive, "zip")
        self.call("blueprint", "import", "--source", str(archive))
        selectors = ("--id", "synthetic-contract", "--version", "1.0.0")
        self.assertEqual(self.call("blueprint", "verify", *selectors, "--plan")["digest"], package.digest)
        self.call("blueprint", "verify", *selectors, "--allow-execute")
        self.call("blueprint", "certify", *selectors, "--confirm", "--operator", "Fixture owner")
        self.call("blueprint", "activate", *selectors, "--confirm", "--operator", "Fixture owner")
        self.assertTrue(self.call("blueprint", "list")["versions"][0]["active"])
        self.call("blueprint", "import", "--source", str(metadata_fixture(self.root / "1.10.0.zip", "1.10.0", targets=[host])))
        self.call("blueprint", "import", "--source", str(metadata_fixture(self.root / "1.9.0.zip", "1.9.0", targets=[host])))
        self.call("blueprint", "import", "--source", str(metadata_fixture(self.root / "2.0.0.zip", "2.0.0", targets=[host])))
        versions = self.call("blueprint", "list")["versions"]
        self.assertEqual([row["version"] for row in versions], ["1.0.0", "1.9.0", "1.10.0", "2.0.0"])
        self.assertEqual(Studio(self.data).library.describe("synthetic-contract", None)["version"], "1.0.0")
        setup = self.root / "setup.json"
        draft = config(self.root, targets=[host])
        setup.write_text(json.dumps(draft), encoding="utf-8")
        latest = self.call("project", "plan", "--config", str(setup))
        self.assertEqual(latest["setup"]["blueprint_version"], "2.0.0")
        self.assertEqual(latest["digest"], versions[-1]["digest"])
        setup.write_text(json.dumps(dict(draft, blueprint_version="9.0.0")), encoding="utf-8")
        self.call("project", "plan", "--config", str(setup), code=3)
        setup.write_text(json.dumps(dict(draft, blueprint_version="1.0.0", expected_digest=latest["digest"])), encoding="utf-8")
        self.call("project", "plan", "--config", str(setup), code=4)
        setup.write_text(json.dumps(dict(draft, blueprint_version="1.0.0", expected_digest=package.digest)), encoding="utf-8")
        planned = self.call("project", "plan", "--config", str(setup))
        self.assertEqual(planned["digest"], package.digest)
        self.assertFalse(Path(planned["destination"]).exists())
        self.call("project", "create", "--config", str(setup), code=8)
        result = self.call("project", "create", "--config", str(setup), "--allow-execute")
        record = self.call("history", "show", "--job", result["job_id"])
        self.assertEqual(record["status"], "succeeded")
        self.assertEqual(record["blueprint_digest"], package.digest)
        provenance = json.loads((self.root / "example" / ".abs-provenance.json").read_text(encoding="utf-8"))
        self.assertEqual((provenance["blueprint_version"], provenance["digest"]), ("1.0.0", package.digest))
