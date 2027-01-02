"""Real end-to-end verification, approval, generation and recovery with a synthetic package."""

from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from threading import Barrier, Event
from time import sleep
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
from fixture_package import config, fixture, review_fixture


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
        self.install()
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

    def test_warning_review_keeps_exact_stage_and_enforces_publication_constraints(self):
        self.library.install(review_fixture(self.host))
        setup = config(self.root, targets=[self.host])
        plan = self.generator.plan(setup)
        self.assertIsNone(plan.checks[1]["command"])
        outcome = self.generator.create(setup, allow_execute=True)
        job, review = outcome["job_id"], outcome["review"]
        self.assertEqual([check["status"] for check in outcome["checks"]], ["failed", "blocked", "passed"])
        self.assertIn("Fixture assertion details", outcome["checks"][0]["output"])
        self.assertEqual(outcome["checks"][1]["reason"], "tool-missing")
        self.assertFalse(plan.destination.exists())
        self.assertEqual(self.generator.recover(), [])
        with self.assertRaisesRegex(StudioError, "current review digest"):
            self.generator.resolve_review(job, "stale", publish=True)
        plan.destination.mkdir()
        with self.assertRaisesRegex(StudioError, "destination is occupied"):
            self.generator.resolve_review(job, review, publish=True)
        plan.destination.rmdir()
        stage = Path(self.app.job(job)["staging_path"])
        source = stage / "project" / "fail.py"
        contents = source.read_bytes()
        source.write_bytes(contents + b"# changed after review\n")
        with self.assertRaisesRegex(StudioError, "staged files changed"):
            self.generator.resolve_review(job, review, publish=True)
        self.assertFalse(plan.destination.exists())
        source.write_bytes(contents)
        with patch("application_blueprint_studio.generation.run_checks", side_effect=AssertionError("Checks reran")):
            published = self.generator.resolve_review(job, review, publish=True)
        self.assertEqual(published["verification"], "warnings")
        self.assertEqual(published["accepted_checks"], [{"id": "test-failure", "status": "failed"},
                                                        {"id": "missing-runtime", "status": "blocked"}])
        self.assertEqual(self.app.job(job)["result"], published)
        self.assertTrue((plan.destination / "fail.py").is_file())
        self.assertFalse(stage.exists())

    def test_generate_for_another_host_and_cancel_review(self):
        target = "linux" if self.host == "windows" else "windows"
        self.library.install(validate_entries(fixture(targets=[target])))
        setup = config(self.root, targets=[target])
        outcome = self.generator.create(setup, allow_execute=True)
        self.assertEqual([check["status"] for check in outcome["checks"]], ["skipped"])
        self.assertIn(target, outcome["checks"][0]["message"])
        cancelled = self.generator.resolve_review(outcome["job_id"], outcome["review"], publish=False)
        self.assertFalse(cancelled["published"])
        self.assertEqual(self.app.job(outcome["job_id"])["status"], "cancelled")
        self.assertFalse(list(self.root.glob(".abs-stage-*")))
        self.assertFalse((self.root / "example").exists())

    def test_incompatible_python_is_reported_with_detected_version(self):
        tools = [{"id": "python", "executable": "python", "requirement": "CPython 9.1 or 9.2"}]
        self.library.install(validate_entries(fixture(targets=[self.host], manifest_update={"tools": tools})))
        outcome = self.generator.create(config(self.root, targets=[self.host]), allow_execute=True)
        self.assertFalse(outcome["published"])
        self.assertEqual(outcome["verification"], "review-required")
        check = outcome["checks"][0]
        self.assertEqual((check["status"], check["reason"]), ("blocked", "tool-version"))
        self.assertEqual(json.loads(check["output"])["python"], list(sys.version_info[:3]))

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

    def test_concurrent_generators_publish_once_and_journal_both_outcomes(self):
        self.activate()
        gate = Barrier(2)

        def notify(phase):
            if phase == "Publishing verified project":
                gate.wait(timeout=20)

        def generate(number):
            setup = config(self.root, summary=f"Contender {number}", targets=[self.host])
            try:
                self.generator.create(setup, allow_execute=True, notify=notify)
                return 0
            except StudioError as error:
                return error.code

        with ThreadPoolExecutor(max_workers=2) as workers:
            self.assertEqual(sorted(workers.map(generate, [1, 2])), [0, 4])
        self.assertEqual(sorted(job["status"] for job in self.app.jobs()), ["failed", "succeeded"])
        self.assertTrue((self.root / "example" / ".abs-provenance.json").is_file())
        self.assertFalse(list(self.root.glob(".abs-stage-*")))

    def test_git_initial_commit_is_local_and_ignores_user_hooks(self):
        self.activate()
        git = shutil.which("git")
        setup = config(self.root, targets=[self.host])
        setup["git"] = {"initialize": True, "initial_commit": True}
        if git is None:
            with self.assertRaises(StudioError) as absent:
                self.generator.plan(setup)
            self.assertEqual(absent.exception.reason, "tool-missing")
            return
        local_home = self.root / "git-profile"
        local_home.mkdir()
        hooks = local_home / "hooks"
        hooks.mkdir()
        forbidden = hooks / "pre-commit"
        forbidden.write_text("#!/bin/sh\nexit 42\n", encoding="utf-8")
        forbidden.chmod(0o755)
        config_path = local_home / ".gitconfig"
        for key, value in {"user.name": "Disposable Fixture", "user.email": "fixture@example.invalid",
                           "core.hooksPath": str(hooks)}.items():
            subprocess.run([git, "config", "--file", str(config_path), key, value], check=True, timeout=15)
        with patch.dict(os.environ, {"HOME": str(local_home), "USERPROFILE": str(local_home)}):
            result = self.generator.create(setup, allow_execute=True)
        repository = Path(result["destination"])
        head = repository / ".git" / "refs" / "heads" / "main"
        self.assertTrue(head.is_file())
        self.assertNotIn('[remote', (repository / ".git" / "config").read_text(encoding="utf-8"))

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

    def test_timeout_terminates_descendants(self):
        executable = Path(sys.executable)
        sentinel = self.root / "child-survived.txt"
        child = f"from pathlib import Path; import time; time.sleep(2); Path({str(sentinel)!r}).touch()"
        script = f"import subprocess, sys, time; subprocess.Popen([sys.executable, '-c', {child!r}]); time.sleep(10)"
        result = run([str(executable), "-c", script], self.root, clean_environment(self.root, executable),
                     seconds=1, cancel=Event())
        self.assertEqual(result.status, "timeout")
        sleep(2)
        self.assertFalse(sentinel.exists())
