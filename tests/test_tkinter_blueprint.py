"""Exercise the shipped Tkinter package through the public generation flow."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from application_blueprint_studio.application import Studio
from application_blueprint_studio.packages import load_package

ROOT = Path(__file__).resolve().parents[1]
BLUEPRINT = ROOT / "blueprints" / "python-tkinter"


class TkinterBlueprintTests(unittest.TestCase):
    def test_generate_default_and_relational_projects(self):
        version = json.loads((BLUEPRINT / "blueprint.json").read_bytes())["version"]
        archive = ROOT / "artifacts" / "blueprints" / f"python-tkinter-{version}.zip"
        package = load_package(archive)
        with TemporaryDirectory(prefix="abs-tkinter-generation-") as temporary:
            workspace = Path(temporary)
            studio = Studio(workspace / "library")
            studio.startup()
            studio.install(archive)
            (workspace / "projects").mkdir()
            samples = {entry.path: entry.content for entry in package.entries}
            for sample, enabled in (("default", False), ("relational", True)):
                with self.subTest(sample=sample):
                    setup = json.loads(samples[f"examples/{sample}.json"])
                    setup.update(repository_parent=str(workspace / "projects"),
                                 blueprint_version=version, expected_digest=package.digest)
                    result = studio.generation.create(setup, allow_execute=True)
                    self.assertEqual(result["verification"], "passed")
                    self.assertEqual([check["status"] for check in result["checks"]], ["passed"])
                    project = Path(result["destination"])
                    identifier = setup["project"]["identifier"]
                    for relative in (f"src/{identifier}/relational.py", f"src/{identifier}/relational_store.py",
                                     f"src/{identifier}/relational_smoke.py", "docs/RELATIONSHIPS.md",
                                     "tests/test_relational.py"):
                        self.assertEqual((project / relative).is_file(), enabled, relative)
                    readme = (project / "README.md").read_text(encoding="utf-8")
                    self.assertEqual("docs/RELATIONSHIPS.md" in readme, enabled)
                    self.assertTrue((project / "docs" / "MIGRATIONS.md").is_file())
