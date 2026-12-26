"""Exercise the headless command contract across real subprocess entry points."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from application_blueprint_studio.packages import export_package, validate_entries
from application_blueprint_studio.processes import platform_id
from fixture_package import config, fixture


class CommandTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.data = self.root / "data"

    def call(self, *args, code=0):
        environment = {key: value for key, value in os.environ.items() if key not in {"DISPLAY", "WAYLAND_DISPLAY"}}
        result = subprocess.run([sys.executable, "-m", "application_blueprint_studio", "--data-dir", str(self.data),
                                 "--json", *args], capture_output=True, text=True, env=environment, timeout=30)
        self.assertEqual(result.returncode, code, result.stderr + result.stdout)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["code"], code)
        self.assertEqual(payload["contract_version"], 1)
        self.assertEqual(result.stderr, "")
        return payload["data"]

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
        setup = self.root / "setup.json"
        setup.write_text(json.dumps(config(self.root, targets=[host])), encoding="utf-8")
        planned = self.call("project", "plan", "--config", str(setup))
        self.assertEqual(planned["digest"], package.digest)
        self.assertFalse(Path(planned["destination"]).exists())
        self.call("project", "create", "--config", str(setup), code=8)
        result = self.call("project", "create", "--config", str(setup), "--allow-execute")
        record = self.call("history", "show", "--job", result["job_id"])
        self.assertEqual(record["status"], "succeeded")
        self.assertEqual(record["blueprint_digest"], package.digest)
