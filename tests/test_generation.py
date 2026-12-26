"""Real end-to-end verification, approval, generation and recovery with a synthetic package."""

from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import sys
import tempfile
from threading import Barrier, Event
import unittest
from unittest.mock import patch

from application_blueprint_studio.domain import StudioError
from application_blueprint_studio.filesystem import no_replace
from application_blueprint_studio.generation import Generator
from application_blueprint_studio.library import BlueprintRepository, check_library
from application_blueprint_studio.packages import validate_entries
from application_blueprint_studio.processes import clean_environment, platform_id, run
from application_blueprint_studio.repositories import ApplicationRepository, Database
from application_blueprint_studio.verification import Verification
from fixture_package import config, fixture


class GenerationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        root = self.root / "runtime"
        self.app = ApplicationRepository(Database(root, "application"))
        self.library = BlueprintRepository(Database(root, "blueprints", check_library))
        self.app.database.initialize()
        self.library.database.initialize()
        self.verification = Verification(self.app, self.library)
        self.generator = Generator(self.app, self.library)
        self.host = platform_id()
        self.key = "synthetic-contract"
        self.version = "1.0.0"

    def install(self, *, dual=False):
        targets = ["windows", "linux"] if dual else [self.host]
        return self.library.install(validate_entries(fixture(targets=targets)))

    def activate(self):
        self.install()
        self.verification.verify(self.key, self.version, allow_execute=True)
        self.verification.certify(self.key, self.version, confirm=True, operator="Fixture owner")
        self.library.lifecycle("activate", self.key, self.version, "Fixture owner")

    def test_native_evidence_transfer_and_opposite_platform_gate(self):
        self.install(dual=True)
        with self.assertRaises(StudioError) as denied:
            self.verification.verify(self.key, self.version, allow_execute=False)
        self.assertEqual(denied.exception.code, 8)
        report = self.verification.verify(self.key, self.version, allow_execute=True)
        self.assertEqual(report["report"]["platform"], self.host)
        self.assertEqual([check["status"] for check in report["report"]["samples"][0]["checks"]], ["passed", "passed"])
        output = self.root / "evidence.json"
        self.verification.export(report["verification_id"], output)
        imported = self.verification.import_report(output, confirm=True, operator="Fixture owner")
        self.assertEqual(imported["origin"], "external")
        with self.assertRaises(StudioError) as blocked:
            self.verification.certify(self.key, self.version, confirm=True, operator="Fixture owner")
        self.assertEqual(blocked.exception.code, 3)
        self.assertEqual(set(blocked.exception.data["missing_platforms"]), {"windows", "linux"} - {self.host})

    def test_deterministic_generation_and_exclusive_publication(self):
        self.activate()
        setup = config(self.root, summary="Accents é and quotes ' \\".strip(), targets=[self.host])
        plan = self.generator.plan(setup)
        self.assertTrue(plan.setup["expected_digest"])
        self.assertFalse(plan.destination.exists())
        self.assertEqual(self.app.jobs(), [])
        with self.assertRaises(StudioError) as denied:
            self.generator.create(setup, allow_execute=False)
        self.assertEqual(denied.exception.code, 8)
        first = self.generator.create(setup, allow_execute=True)
        self.assertEqual(first["verification"], "passed")
        target = Path(first["destination"])
        before = {path.relative_to(target): path.read_bytes() for path in target.rglob("*") if path.is_file()}
        with self.assertRaises(StudioError) as no_clobber:
            self.generator.create(setup, allow_execute=True)
        self.assertEqual(no_clobber.exception.code, 4)
        renamed_parent = self.root / "other"
        renamed_parent.mkdir()
        second = self.generator.create({**setup, "repository_parent": str(renamed_parent)}, allow_execute=True)
        output = Path(second["destination"])
        self.assertEqual(before, {path.relative_to(output): path.read_bytes() for path in output.rglob("*") if path.is_file()})
        self.assertFalse((target / "variant.txt").exists())
        self.assertTrue((target / "empty").is_dir())

    def test_cancellation_and_recovery_after_successful_rename(self):
        self.activate()
        setup = config(self.root, targets=[self.host])
        stop = Event()
        stop.set()
        with self.assertRaises(StudioError) as cancelled:
            self.generator.create(setup, allow_execute=True, cancel=stop)
        self.assertEqual(cancelled.exception.code, 7)
        self.assertFalse((self.root / "example").exists())
        saved = self.app.update_job

        def interrupted(job, status, result=None):
            if status == "succeeded":
                raise StudioError(5, "test-journal-failure", "Simulated journal failure after actual rename.")
            return saved(job, status, result)

        with patch.object(self.app, "update_job", side_effect=interrupted):
            with self.assertRaises(StudioError) as pending:
                self.generator.create(setup, allow_execute=True)
        self.assertTrue(pending.exception.data["publication_pending_recovery"])
        recovered = self.generator.recover()[0]
        self.assertTrue(recovered["recovered"])
        self.assertEqual(self.app.job(recovered["job_id"])["status"], "succeeded")
        self.assertFalse(list(self.root.glob(".abs-stage-*")))

    def test_real_competing_renames_only_publish_one_directory(self):
        gate = Barrier(2)
        target = self.root / "destination"

        def publish(number):
            stage = self.root / f"stage-{number}"
            stage.mkdir()
            (stage / "identity").write_text(str(number), encoding="utf-8")
            gate.wait(timeout=5)
            try:
                no_replace(stage, target)
                return 0
            except StudioError as exc:
                return exc.code

        with ThreadPoolExecutor(max_workers=2) as workers:
            self.assertEqual(sorted(workers.map(publish, [1, 2])), [0, 4])
        self.assertIn((target / "identity").read_text(), {"1", "2"})

    def test_process_timeout_and_environment(self):
        executable = Path(sys.executable)
        with patch.dict(os.environ, {"ABS_TEST_SECRET": "synthetic-value"}):
            environment = clean_environment(self.root, executable)
            outcome = run([str(executable), "-c", "import os; print(os.getenv('ABS_TEST_SECRET')); print('token: bogus')"],
                          self.root, environment, seconds=5, cancel=Event())
            self.assertEqual(outcome.status, "passed")
            self.assertIn("None", outcome.output)
            self.assertNotIn("bogus", outcome.output)
            result = run([str(executable), "-c", "import time; time.sleep(10)"], self.root,
                         environment, seconds=1, cancel=Event())
            self.assertEqual(result.status, "timeout")
