"""Native evidence collection, portable attestations and certification policy."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import platform
import sys
from tempfile import TemporaryDirectory
from threading import Event

from .contracts import POLICY
from .domain import StudioError, canonical, digest, read_json, strict_json, utc_now
from .filesystem import checked_path, write_new
from .generation import Progress, build_plan, commands, materialize, prepare_git, run_checks, verify_tree
from .library import BlueprintRepository
from .packages import Package, export_package, load_package
from .processes import LOG_LIMIT, platform_id
from .repositories import ApplicationRepository

MAX_REPORT = 4 * 1_048_576


def authorization(confirm: bool, operator: str | None = None, *, identity: bool = False) -> str:
    """Require explicit consent and, when requested, a bounded operator name."""
    if not confirm:
        raise StudioError(8, "confirmation-required", "Explicit confirmation is required for this operation.")
    name = (operator or "").strip()
    if identity and not name:
        raise StudioError(8, "operator-required", "Provide the approving operator's name.")
    if len(name) > 128 or any(ord(char) < 32 for char in name):
        raise StudioError(2, "operator-name", "Operator name must be 1–128 printable characters.")
    return name


def _evidence_failure() -> StudioError:
    return StudioError(2, "evidence-incomplete", "Evidence does not prove all exact-version samples and required current-policy checks.")


def validate_passing(report: dict, package: Package) -> None:
    """Check the completeness and exact package identity of a passing native report."""
    expected = {"blueprint_id": package.manifest["blueprint_id"], "version": package.manifest["version"],
                "digest": package.digest, "policy": POLICY, "status": "passed"}
    required = set(expected) | {"platform", "environment", "started", "finished", "samples", "roundtrip"}
    if (not isinstance(report, dict) or report.keys() != required
            or any(report[key] != value for key, value in expected.items())):
        raise _evidence_failure()
    host = report["platform"]
    environment = report["environment"]
    if (host not in package.manifest["target_platforms"] or not isinstance(environment, dict)
            or environment.get("sys_platform") != {"windows": "win32", "linux": "linux"}[host]
            or not all(isinstance(environment.get(key), str) and 0 < len(environment[key]) <= 256
                       for key in ("release", "machine", "python"))):
        raise _evidence_failure()
    try:
        times = [datetime.fromisoformat(report[key]) for key in ("started", "finished")]
        if any(value.utcoffset() is None or value.utcoffset().total_seconds() != 0 for value in times) or times[1] < times[0]:
            raise _evidence_failure()
    except (TypeError, ValueError) as exc:
        raise _evidence_failure() from exc
    if report["roundtrip"] != {"format": "zip", "digest": package.digest, "status": "passed"}:
        raise _evidence_failure()
    samples = report["samples"]
    names = package.manifest["certification_samples"]
    if not isinstance(samples, list) or len(samples) != len(names):
        raise _evidence_failure()
    recipes = [recipe for recipe in package.manifest["checks"] if host in recipe["platforms"]]
    for item, name in zip(samples, names, strict=True):
        if (not isinstance(item, dict) or item.get("sample") != name or item.get("status") != "passed"
                or item.get("deterministic") is not True or not isinstance(item.get("checks"), list)
                or len(item["checks"]) != len(recipes) or not isinstance(item.get("tools"), dict)
                or set(item["tools"]) != {recipe["tool"] for recipe in recipes}):
            raise _evidence_failure()
        for actual, recipe in zip(item["checks"], recipes, strict=True):
            if (not isinstance(actual, dict) or actual.get("status") != "passed"
                    or type(actual.get("exit_code")) is not int or actual["exit_code"] != 0
                    or any(actual.get(key) != recipe[key] for key in ("id", "tool", "argv", "cwd"))
                    or not isinstance(actual.get("executable"), str) or not actual["executable"]
                    or type(actual.get("duration_ms")) is not int or actual["duration_ms"] < 0
                    or not isinstance(actual.get("output"), str) or len(actual["output"]) > LOG_LIMIT
                    or not isinstance(actual.get("truncated"), bool)):
                raise _evidence_failure()


class Verification:
    """Coordinate reproducible verification against exact immutable snapshots."""

    def __init__(self, application: ApplicationRepository, library: BlueprintRepository) -> None:
        self.application = application
        self.library = library

    def preview(self, key: str, version: str) -> dict:
        """Show host, exact digest, required samples, tools and commands without running them."""
        _, package = self.library.snapshot(key, version)
        configured = self.application.settings().get("tool_paths", {})
        host = platform_id()
        checks, prerequisites = commands(package, host, configured, certification=True)
        return {"blueprint_id": key, "version": version, "digest": package.digest, "host": host,
                "samples": package.manifest["certification_samples"], "checks": checks,
                "prerequisites": prerequisites}

    def verify(self, key: str, version: str, *, allow_execute: bool, cancel: Event | None = None,
               notify: Progress = lambda _: None) -> dict:
        """Record actual native evidence. Failed, missing and cancelled checks never pass."""
        if not allow_execute:
            raise StudioError(8, "execution-authorization", "Review and explicitly authorize the required native commands.")
        _, package = self.library.snapshot(key, version)
        host = platform_id()
        cancel = cancel or Event()
        report = {"blueprint_id": key, "version": version, "digest": package.digest, "policy": POLICY,
                  "platform": host, "started": utc_now(), "status": "blocked", "samples": [],
                  "roundtrip": None, "environment": {"sys_platform": sys.platform, "release": platform.release(),
                                                       "machine": platform.machine(), "python": platform.python_version()}}
        failure = None
        try:
            configured = self.application.settings().get("tool_paths", {})
            data = self.application.database.directory
            with TemporaryDirectory(prefix="abs-verify-") as temporary:
                root = checked_path(Path(temporary).absolute())
                archive = root / "package.zip"
                notify("Checking detached ZIP round trip")
                export_package(package, archive, "zip")
                if load_package(archive).digest != package.digest:
                    raise StudioError(5, "roundtrip-integrity", "Detached ZIP did not preserve the package digest.")
                report["roundtrip"] = {"format": "zip", "digest": package.digest, "status": "passed"}
                entries = {entry.path: entry for entry in package.entries}
                for index, name in enumerate(package.manifest["certification_samples"]):
                    sample = {"sample": name, "status": "blocked", "checks": [], "deterministic": False}
                    report["samples"].append(sample)
                    notify(f"Verifying sample {name}")
                    workspace = root / str(index)
                    workspace.mkdir()
                    setup = strict_json(entries[name].content, source=name)
                    setup["repository_parent"] = str(workspace)
                    plan = build_plan(setup, package, data, configured, certification=True)
                    tree = materialize(plan, plan.destination, cancel)
                    second = workspace / ".repeat"
                    sample["deterministic"] = tree == materialize(plan, second, cancel) and verify_tree(second, tree)
                    if not sample["deterministic"]:
                        raise StudioError(6, "nondeterministic", "Repeated rendering produced different starter bytes.")
                    sample["tools"] = run_checks(plan, plan.destination, workspace, cancel, notify, sample["checks"])
                    if not verify_tree(plan.destination, tree):
                        raise StudioError(6, "check-mutated-project", "Native checks changed the verified sample tree.")
                    prepare_git(plan.git, plan.setup["git"], plan.destination, workspace, cancel)
                    sample["status"] = "passed"
            report["status"] = "passed"
            report["finished"] = utc_now()
            validate_passing(report, package)
        except (StudioError, OSError) as error:
            failure = error if isinstance(error, StudioError) else StudioError(5, "verification-io", "Verification could not complete local I/O.")
            report["status"] = {3: "blocked", 7: "cancelled"}.get(failure.code, "failed")
            report["failure"] = {"reason": failure.reason, "message": str(failure)}
            report["finished"] = utc_now()
            if report["samples"] and report["samples"][-1]["status"] != "passed":
                report["samples"][-1]["status"] = report["status"]
        if len(canonical(report)) > MAX_REPORT:
            raise StudioError(5, "evidence-size", "Verification report exceeded the storage budget.")
        identifier = self.library.add_evidence(key, version, report)
        result = {"verification_id": identifier, "report": report}
        if failure:
            raise StudioError(failure.code, failure.reason, str(failure), data=result) from failure
        return result

    def export(self, identifier: int, destination: Path) -> dict:
        """Write a bounded checksum-bearing report for transfer to the library owner."""
        report = self.library.evidence(identifier)
        checksum = digest(canonical(report))
        write_new(destination, canonical({"contract_version": 1, "report": report, "sha256": checksum}) + b"\n")
        return {"verification_id": identifier, "output": str(destination.absolute()), "sha256": checksum}

    def import_report(self, source: Path, *, confirm: bool, operator: str | None) -> dict:
        """Accept an owner-reviewed external attestation for a passing exact snapshot."""
        name = authorization(confirm, operator, identity=True)
        envelope = read_json(checked_path(source.absolute()), maximum=MAX_REPORT + 4096)
        if (not isinstance(envelope, dict) or envelope.keys() != {"contract_version", "report", "sha256"}
                or type(envelope["contract_version"]) is not int or envelope["contract_version"] != 1
                or not isinstance(envelope["report"], dict) or envelope["sha256"] != digest(canonical(envelope["report"]))):
            raise StudioError(2, "evidence-envelope", "The evidence transfer envelope is incomplete or has a checksum mismatch.")
        report = envelope["report"]
        key, version = report.get("blueprint_id"), report.get("version")
        if not isinstance(key, str) or not isinstance(version, str):
            raise _evidence_failure()
        _, package = self.library.snapshot(key, version)
        validate_passing(report, package)
        identifier = self.library.add_evidence(key, version, report, operator=name)
        return {"verification_id": identifier, "platform": report["platform"], "digest": report["digest"],
                "origin": "external", "operator": name}

    def certify(self, key: str, version: str, *, confirm: bool, operator: str | None) -> dict:
        """Issue a separate owner-authorized certificate only when every host passes."""
        name = authorization(confirm, operator, identity=True)

        def passing(report: dict, package: Package) -> bool:
            try:
                validate_passing(report, package)
                return True
            except StudioError:
                return False

        return self.library.certify(key, version, name, passing)
