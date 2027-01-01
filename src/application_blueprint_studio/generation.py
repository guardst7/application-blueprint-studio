"""Deterministic project planning, owned staging, verification and exclusive publication."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
import os
from pathlib import Path
import re
import shutil
import stat
from threading import Event
from uuid import uuid4

from .contracts import POLICY, resolve_setup, setup_contract
from .domain import StudioError, canonical, digest, read_json
from .filesystem import SOURCE_ROOT, checked_path, file_lock, no_replace, portable, unsafe_stat
from .library import BlueprintRepository
from .packages import MAX_ENTRIES, MAX_TOTAL, Entry, Package
from .palettes import PaletteLibrary
from .processes import clean_environment, platform_id, run, tool_path
from .rendering import render
from .repositories import ApplicationRepository

Progress = Callable[[str], None]
STAGE_MARKER = "owner.json"
PROJECT_DIR = "project"
JOB_NAME = re.compile(r"[0-9a-f]{32}\Z")


@dataclass(frozen=True, slots=True)
class Output:
    """One deterministic output path and its source entry, if any."""

    path: str
    action: str
    source: Entry | None = None

    def describe(self) -> dict:
        """Return the planned path, action and source without package bytes."""
        return {"path": self.path, "action": self.action, "source": self.source.path if self.source else None}


@dataclass(frozen=True, slots=True)
class Plan:
    """Exact pinned package, checked paths and resolved host commands."""

    setup: dict
    package: Package
    destination: Path
    outputs: tuple[Output, ...]
    checks: tuple[dict, ...]
    prerequisites: tuple[dict, ...]
    git: Path | None
    host: str
    palette_bundle: dict | None

    def describe(self) -> dict:
        """Return the CLI/GUI dry-run contract without touching disk."""
        return {"setup": self.setup, "blueprint_id": self.setup["blueprint_id"],
                "version": self.setup["blueprint_version"], "digest": self.package.digest,
                "destination": str(self.destination), "files": [item.describe() for item in self.outputs],
                "checks": list(self.checks), "prerequisites": list(self.prerequisites), "host": self.host,
                "git": self.setup["git"], "git_executable": str(self.git) if self.git else None,
                **({"palette_bundle": self.palette_bundle} if self.palette_bundle is not None else {}),
                "mandatory_features": self.package.manifest["mandatory_features"]}


def _overlap(left: Path, right: Path) -> bool:
    return left.is_relative_to(right) or right.is_relative_to(left)


def _length(path: Path) -> None:
    if os.name == "nt":
        if len(str(path).encode("utf-16-le")) // 2 > 248:
            raise StudioError(2, "path-length", "Select a shorter repository parent or shorter project paths.")
    elif len(os.fsencode(path)) >= 4096:
        raise StudioError(2, "path-length", "A generated path exceeds the supported local path length.")


def commands(package: Package, host: str, configured: dict[str, str], *, certification: bool) -> tuple[tuple, tuple]:
    """Resolve only checks applicable to the real host, without starting commands."""
    if host not in package.manifest["target_platforms"]:
        raise StudioError(3, "unsupported-host", "This blueprint has no required checks for the current host.")
    specs = {tool["id"]: tool for tool in package.manifest["tools"]}
    checks = []
    preflight = {}
    for recipe in package.manifest["checks"]:
        if host not in recipe["platforms"] or (recipe["phase"] != "generation" and not certification):
            continue
        name = recipe["tool"]
        tool = specs[name]
        if name not in preflight:
            path = tool_path(tool["executable"], configured.get(name))
            preflight[name] = {"tool": name, "executable": str(path), "requirement": tool["requirement"],
                               "name": tool["executable"]}
        checks.append({**recipe, "command": [preflight[name]["executable"], *recipe["argv"]]})
    return tuple(checks), tuple(preflight.values())


def build_plan(setup: dict, package: Package, data: Path, configured: dict[str, str], *,
               certification: bool = False, palettes: PaletteLibrary | None = None) -> Plan:
    """Validate the selected package, metadata, output tree and host prerequisites without writes."""
    resolved = resolve_setup(setup, package.manifest, package.schema, package.digest)
    parent = checked_path(Path(resolved["repository_parent"]))
    if not parent.is_dir() or not os.access(parent, os.W_OK):
        raise StudioError(2, "repository-parent", "Choose an existing writable repository parent.", field="repository_parent")
    destination = parent / resolved["project"]["slug"]
    if os.path.lexists(destination):
        raise StudioError(4, "destination-exists", f"Choose a new project path: {destination}.", field="project.slug")
    if _overlap(destination, data) or (SOURCE_ROOT and (SOURCE_ROOT / "REQUIREMENTS.md").is_file()
                                       and _overlap(destination, SOURCE_ROOT)):
        raise StudioError(2, "project-overlap", "Choose a project destination outside ABS source and runtime data.")
    rules = {item["path"]: item for item in package.manifest["file_rules"]}
    outputs = {name.casefold(): Output(name, "metadata") for name in (".abs-provenance.json", ".abs-setup.json")}
    capability = package.manifest.get("palette")
    ids, default = resolved.get("palettes", []), resolved.get("default_palette")
    bundle = None
    if palettes and (capability or ids or default):
        bundle = palettes.resolve(capability, ids, default)
    elif ids or default:
        raise StudioError(2, "palette-unavailable", "Palette selections require an installed palette library.")
    elif capability:
        bundle = {"default": None, "palettes": []}
    for entry in package.entries:
        if not entry.path.startswith("templates/"):
            continue
        relative = entry.path[len("templates/"):]
        rule = rules.get(relative, {})
        condition = rule.get("when_option")
        if condition:
            options = resolved["options"]
            expected = condition["equals"]
            if (condition["key"] not in options or type(options[condition["key"]]) is not type(expected)
                    or options[condition["key"]] != expected):
                continue
        path = "/".join(resolved["project"]["identifier"] if part == "__PROJECT_ID__" else part
                        for part in relative.split("/"))
        key = portable(path)
        if key in outputs:
            raise StudioError(2, "output-collision", "Project identifier produces colliding output paths.")
        _length(destination / path)
        _length(parent / (".abs-stage-" + "0" * 32) / PROJECT_DIR / path)
        outputs[key] = Output(path, "directory" if entry.content is None else rule.get("mode", "copy"), entry)
    if capability:
        path = "/".join(resolved["project"]["identifier"] if part == "__PROJECT_ID__" else part
                        for part in capability["output"].split("/"))
        key = portable(path)
        if key in outputs:
            raise StudioError(2, "output-collision", "Palette bundle output collides with another output.")
        _length(destination / path)
        _length(parent / (".abs-stage-" + "0" * 32) / PROJECT_DIR / path)
        outputs[key] = Output(path, "palette")
    for item in outputs.values():
        parent_key, _, _ = item.path.rpartition("/")
        if parent_key:
            expected_parent = outputs.get(parent_key.casefold())
            if not expected_parent or expected_parent.action != "directory" or expected_parent.path != parent_key:
                raise StudioError(2, "output-parent", "Generated path does not have a matching directory.")
    host = platform_id()
    recipes, prerequisites = commands(package, host, configured, certification=certification)
    git = tool_path("git", configured.get("git")) if resolved["git"]["initialize"] else None
    return Plan(resolved, package, destination, tuple(sorted(outputs.values(), key=lambda item: item.path)),
                recipes, prerequisites, git, host, bundle)


def provenance(plan: Plan) -> dict:
    """Build a portable provenance record independent of destination and time."""
    return {"contract_version": 1, "blueprint_id": plan.setup["blueprint_id"],
            "blueprint_version": plan.setup["blueprint_version"], "digest": plan.package.digest,
            "project": plan.setup["project"], "options": plan.setup["options"], "targets": plan.setup["targets"],
            **({"palette_bundle": plan.palette_bundle} if plan.palette_bundle is not None else {})}


def materialize(plan: Plan, project: Path, cancel: Event) -> list[dict]:
    """Write a new staged tree, returning exact intended output hashes for validation."""
    tree = []
    total = 0
    project.mkdir(mode=0o700)
    for item in plan.outputs:
        if cancel.is_set():
            raise StudioError(7, "cancelled", "Operation cancelled before publication.")
        target = project / item.path
        if item.action == "directory":
            target.mkdir()
            tree.append({"path": item.path, "kind": "directory", "sha256": None})
            continue
        if item.action == "copy":
            raw = item.source.content
        elif item.action == "render":
            raw = render(item.source.content, item.path, plan.setup)
        elif item.action == "palette":
            raw = canonical(plan.palette_bundle) + b"\n"
        elif item.path == ".abs-provenance.json":
            raw = canonical(provenance(plan)) + b"\n"
        else:
            raw = canonical({key: value for key, value in plan.setup.items() if key != "repository_parent"}) + b"\n"
        total += len(raw)
        if total > MAX_TOTAL:
            raise StudioError(2, "generated-size", "Rendered project exceeds the output byte budget.")
        with target.open("xb") as output:
            output.write(raw)
        if os.name != "nt" and item.source and item.source.mode is not None:
            target.chmod(item.source.mode)
        tree.append({"path": item.path, "kind": "file", "sha256": digest(raw)})
    return tree


def verify_tree(project: Path, expected: list[dict], *, git: bool = False) -> bool:
    """Compare published/staged bytes and paths with the journaled intended inventory."""
    try:
        checked_path(project)
        if not project.is_dir():
            return False
        actual = []
        total = 0
        pending = [project]
        while pending:
            directory = pending.pop()
            with os.scandir(directory) as children:
                for child in children:
                    path = Path(child.path)
                    info = path.lstat()
                    if unsafe_stat(info) or len(actual) > MAX_ENTRIES + 2:
                        return False
                    relative = path.relative_to(project).as_posix()
                    if relative == ".git" and git and stat.S_ISDIR(info.st_mode):
                        continue
                    if stat.S_ISDIR(info.st_mode):
                        pending.append(path)
                        actual.append({"path": relative, "kind": "directory", "sha256": None})
                    elif stat.S_ISREG(info.st_mode) and info.st_nlink == 1:
                        total += info.st_size
                        if total > MAX_TOTAL:
                            return False
                        with path.open("rb") as source:
                            raw = source.read(info.st_size + 1)
                        if len(raw) != info.st_size:
                            return False
                        actual.append({"path": relative, "kind": "file", "sha256": digest(raw)})
                    else:
                        return False
        return sorted(actual, key=lambda item: item["path"]) == expected
    except (OSError, StudioError):
        return False


def _check_error(status: str, name: str) -> StudioError:
    if status == "cancelled":
        return StudioError(7, "cancelled", "Operation cancelled before publication.")
    if status == "blocked":
        return StudioError(3, "check-blocked", f"Required check could not start or lacks a prerequisite: {name}.")
    return StudioError(6, "check-failed", f"Required check {name} ended with status {status}.")


def run_checks(plan: Plan, project: Path, workspace: Path, cancel: Event, notify: Progress,
               reports: list[dict]) -> dict[str, dict]:
    """Execute preflight probes and exact reviewed recipes for one materialized sample."""
    versions = {}
    for tool in plan.prerequisites:
        executable = Path(tool["executable"])
        if tool["name"].lower() == "python":
            tk = "tk" in tool["requirement"].casefold()
            code = "import sys, sqlite3, json; "
            if tk:
                code += "import tkinter; "
            code += "print(json.dumps(dict(python=list(sys.version_info[:3]), sqlite=sqlite3.sqlite_version" + (", tk=str(tkinter.TkVersion)" if tk else "") + ")))"
            argv = [str(executable), "-I", "-S", "-c", code]
            result = run(argv, workspace, clean_environment(workspace, executable), seconds=15, cancel=cancel)
            if result.status != "passed":
                raise _check_error("cancelled" if result.status == "cancelled" else "blocked", tool["tool"])
            import json

            try:
                version = json.loads(result.output)
                requirement = re.search(r"Python\s+(\d+)\.(\d+)\+", tool["requirement"], re.I)
                minimum = tuple(map(int, requirement.groups())) if requirement else (3, 12)
                if tuple(version["python"][:2]) < minimum or tuple(map(int, version["sqlite"].split("."))) < (3, 38):
                    raise ValueError("unsupported Python or SQLite")
            except (KeyError, TypeError, ValueError) as exc:
                raise StudioError(3, "tool-version", "Configured Python must meet the blueprint's Python and SQLite requirements.") from exc
            versions[tool["tool"]] = version
        else:
            versions[tool["tool"]] = {"requirement": tool["requirement"]}
    for check in plan.checks:
        notify(f"Running {check['id']}")
        cwd = checked_path(project / check["cwd"])
        if not cwd.is_dir() or not cwd.is_relative_to(project):
            raise StudioError(3, "check-cwd", "Required check working directory is unavailable in the generated project.")
        executable = Path(check["command"][0])
        result = run(check["command"], cwd, clean_environment(workspace, executable),
                     seconds=check["timeout_seconds"], cancel=cancel)
        reports.append({"id": check["id"], "tool": check["tool"], "argv": check["argv"],
                        "executable": str(executable), "cwd": check["cwd"], **result.as_dict()})
        if result.status != "passed":
            raise _check_error(result.status, check["id"])
    return versions


def prepare_git(plan: Plan, project: Path, workspace: Path, cancel: Event) -> None:
    """Initialize or commit the staged repository with isolated configuration and no hooks."""
    if plan.git is None:
        return
    executable = str(plan.git)
    isolated = clean_environment(workspace, plan.git)
    prefix = [executable, "-c", "core.hooksPath=.git/abs-no-hooks", "-c", "commit.gpgsign=false",
              "-c", "core.autocrlf=false"]

    def git(args: list[str], *, identity: bool = False) -> str:
        cwd = workspace if identity else project
        env = clean_environment(workspace, plan.git, git_identity=True) if identity else isolated
        result = run([*prefix, *args], cwd, env, seconds=20, cancel=cancel)
        if result.status != "passed":
            if identity and result.status == "failed":
                raise StudioError(3, "git-identity", "Configure a global local Git name and email before requesting a commit.")
            raise _check_error(result.status, "Git " + args[0])
        return result.output.strip()

    commit = plan.setup["git"]["initial_commit"]
    if commit:
        name = git(["config", "--global", "--get", "user.name"], identity=True)
        email = git(["config", "--global", "--get", "user.email"], identity=True)
        if not name or not email or any(char in name + email for char in "\r\n\0"):
            raise StudioError(3, "git-identity", "Set a valid local Git name and email before committing.")
    git(["init", "--template=", "--initial-branch=main"])
    if commit:
        for field, value in (("user.name", name), ("user.email", email)):
            git(["config", "--local", field, value])
        git(["add", "--all", "--", "."])
        git(["commit", "-m", "Initial project"])


class Generator:
    """Generate exact pinned projects and reconcile interrupted publication."""

    def __init__(self, application: ApplicationRepository, library: BlueprintRepository,
                 palettes: PaletteLibrary | None = None) -> None:
        self.application = application
        self.library = library
        self.palettes = palettes

    def plan(self, setup: dict) -> Plan:
        """Resolve the latest installed or explicitly requested version and plan without mutation."""
        setup_contract(setup)
        _, package = self.library.snapshot(setup["blueprint_id"], setup.get("blueprint_version"), latest=True)
        configured = self.application.settings().get("tool_paths", {})
        return build_plan(setup, package, self.application.database.directory, configured, palettes=self.palettes)

    @staticmethod
    def mark(stage: Path, marker: dict) -> None:
        """Replace the job-owned journal marker atomically inside an owned stage."""
        temporary = stage / "owner-next.json"
        with temporary.open("xb") as stream:
            stream.write(canonical(marker))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, stage / STAGE_MARKER)

    @staticmethod
    def _owned(stage: Path, job: str, expected_digest: str) -> dict | None:
        try:
            checked_path(stage)
            checked_path(stage / STAGE_MARKER)
            marker = read_json(stage / STAGE_MARKER, maximum=32 * 1_048_576)
            return marker if marker["job"] == job and marker["digest"] == expected_digest else None
        except (OSError, StudioError, TypeError, KeyError):
            return None

    def create(self, setup: dict, *, allow_execute: bool, cancel: Event | None = None,
               notify: Progress = lambda _: None, reviewed: dict | None = None) -> dict:
        """Stage and verify the selected snapshot and publish only to a new path."""
        if not allow_execute:
            raise StudioError(8, "execution-authorization", "Review the plan and explicitly authorize its required commands.")
        plan = self.plan(setup)
        if reviewed is not None:
            current = plan.describe()
            if any(current[key] != reviewed.get(key) for key in ("setup", "destination", "checks", "prerequisites", "git_executable")):
                raise StudioError(4, "plan-changed", "The reviewed plan changed. Review the current commands before retrying.")
        cancel = cancel or Event()
        database = self.application.database
        job = uuid4().hex
        stage = plan.destination.parent / (".abs-stage-" + job)
        job_lock = database.directory / (".job-" + job)
        with file_lock(database.lock, exclusive=False, create=False):
            try:
                with file_lock(job_lock, exclusive=True):
                    return self._create(plan, job, stage, cancel, notify)
            finally:
                job_lock.unlink(missing_ok=True)

    def _create(self, plan: Plan, job: str, stage: Path, cancel: Event, notify: Progress) -> dict:
        result = {"job_id": job, "destination": str(plan.destination), "checks": [], "digest": plan.package.digest}
        self.application.start_job(job, plan.setup, plan.destination, stage)
        published = False
        stage_created = False
        try:
            checked_path(stage.parent)
            stage.mkdir(mode=0o700)
            stage_created = True
            project = stage / PROJECT_DIR
            marker = {"job": job, "digest": plan.package.digest, "destination": str(plan.destination)}
            self.mark(stage, marker)
            self.application.update_job(job, "generating")
            notify("Rendering project")
            tree = materialize(plan, project, cancel)
            self.application.update_job(job, "verifying")
            result["tools"] = run_checks(plan, project, stage, cancel, notify, result["checks"])
            if not verify_tree(project, tree):
                raise StudioError(6, "check-mutated-project", "Required checks changed the planned project files.")
            prepare_git(plan, project, stage, cancel)
            if not verify_tree(project, tree, git=plan.git is not None):
                raise StudioError(6, "stage-integrity", "Generated project differs from the verified output tree.")
            if os.name != "nt":
                for item in reversed(plan.outputs):
                    if item.action == "directory" and item.source.mode is not None:
                        (project / item.path).chmod(item.source.mode)
            result["verification"] = "passed"
            result["policy"] = POLICY
            self.mark(stage, {**marker, "tree": tree, "result": result, "git": plan.git is not None})
            self.application.update_job(job, "publishing")
            notify("Publishing verified project")
            if cancel.is_set():
                raise StudioError(7, "cancelled", "Operation cancelled before publication.")
            checked_path(plan.destination.parent)
            no_replace(project, plan.destination)
            published = True
            if not verify_tree(plan.destination, tree, git=plan.git is not None):
                raise StudioError(5, "publication-integrity", "Published project needs inspection. Its journal was preserved.")
            self.application.update_job(job, "succeeded", result)
            self._cleanup(stage, job, plan.package.digest)
            return result
        except (StudioError, OSError) as error:
            failure = error if isinstance(error, StudioError) else StudioError(5, "generation-io", "A local generation I/O operation failed.")
            result.update(error=failure.reason, message=str(failure))
            if not published:
                if stage_created:
                    self._cleanup(stage, job, plan.package.digest)
                if stage.exists():
                    result["stage"] = str(stage)
                self.application.update_job(job, "cancelled" if failure.code == 7 else "failed", result)
            else:
                result["stage"] = str(stage)
                result["publication_pending_recovery"] = True
            raise StudioError(failure.code, failure.reason, str(failure), field=failure.field, data=result) from error

    def _cleanup(self, stage: Path, job: str, expected_digest: str) -> bool:
        if self._owned(stage, job, expected_digest) is None:
            return False
        try:
            shutil.rmtree(stage)
            return True
        except OSError:
            return False

    def recover(self) -> list[dict]:
        """Reconcile abandoned jobs while holding each job's cross-process lock."""
        results = []
        database = self.application.database
        with file_lock(database.lock, exclusive=False, create=False):
            for incomplete in self.application.jobs(unfinished=True):
                job = incomplete["job_id"]
                if not JOB_NAME.fullmatch(job):
                    continue
                lock = database.directory / (".job-" + job)
                try:
                    with file_lock(lock, exclusive=True):
                        current = self.application.job(job)
                        if current["finished_at"] is not None:
                            continue
                        destination = Path(current["destination_path"])
                        stage = Path(current["staging_path"] or ".")
                        marker = None
                        if stage == destination.parent / (".abs-stage-" + job):
                            marker = self._owned(stage, job, current["blueprint_digest"])
                        report = {"job_id": job, "destination": str(destination), "stage": str(stage)}
                        if (current["status"] == "publishing" and marker and marker.get("tree")
                                and marker.get("destination") == str(destination) and not (stage / PROJECT_DIR).exists()
                                and verify_tree(destination, marker["tree"], git=marker.get("git", False))):
                            report = {**marker["result"], "recovered": True}
                            self.application.update_job(job, "succeeded", report)
                            self._cleanup(stage, job, current["blueprint_digest"])
                        else:
                            report.update(recovered=False, owned_stage=bool(marker))
                            self.application.update_job(job, "interrupted", report)
                        results.append(report)
                    lock.unlink(missing_ok=True)
                except StudioError as exc:
                    if exc.reason != "maintenance-busy":
                        raise
        return results

    def clean_interrupted(self, job: str) -> dict:
        """Remove only a recognized stage for an explicitly selected terminal job."""
        current = self.application.job(job)
        stage = Path(current["staging_path"] or ".")
        destination = Path(current["destination_path"])
        if (not JOB_NAME.fullmatch(job) or not current["finished_at"]
                or stage != destination.parent / (".abs-stage-" + job)
                or not self._cleanup(stage, job, current["blueprint_digest"])):
            raise StudioError(4, "stage-ownership", "No removable owned stage could be verified for this completed job.")
        return {"job_id": job, "removed_stage": str(stage)}
