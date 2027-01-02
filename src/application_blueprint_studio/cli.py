"""Headless argparse interface and stable JSON response contract."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import signal
import sys
from threading import Event, current_thread, main_thread

from . import __version__
from .application import Studio
from .contracts import setup_contract
from .domain import StudioError, read_json, strict_json
from .filesystem import checked_path
from .verification import authorization


class HelpRequested(Exception):
    """Carry formatted help so JSON mode still writes exactly one object."""


class Parser(argparse.ArgumentParser):
    """Treat parse errors as ordinary stable result values."""

    def error(self, message: str) -> None:
        # argparse echoes unrecognized input and invalid choice values. Keep that
        # material out of machine output, where it may be captured in job logs.
        category = message.split(":", 1)[0] if message.startswith("the following arguments are required:") else "Invalid command or argument"
        raise StudioError(2, "arguments", f"{category.capitalize()}. Run with --help for command syntax.")

    def print_help(self, file=None) -> None:
        raise HelpRequested(self.format_help())


def parser() -> Parser:
    """Define the release-one CLI command hierarchy and argument types."""
    root = Parser(prog="abs-studio", description="Application Blueprint Studio. Local project generation and blueprint library.")
    root.add_argument("--data-dir", type=Path)
    root.add_argument("--json", action="store_true", dest="json_mode")
    root.add_argument("--version", action="store_true")
    root_commands = root.add_subparsers(dest="group")
    gui = root_commands.add_parser("gui", help="Open the desktop interface")
    gui.add_argument("--smoke", action="store_true")
    gui.add_argument("--smoke-report", type=Path)
    root_commands.add_parser("doctor", help="Report host and database availability")
    maps = {}
    for group in ("blueprint", "palette", "project", "history", "database", "profile", "settings"):
        maps[group] = root_commands.add_parser(group).add_subparsers(dest="action", required=True)

    def command(group: str, action: str, *, key=False, version=False, approval=False, identity=False):
        sub = maps[group].add_parser(action)
        if key:
            sub.add_argument("--id", required=True, dest="key")
        if version:
            sub.add_argument("--version", required=True)
        if approval:
            sub.add_argument("--confirm", action="store_true")
        if identity:
            sub.add_argument("--operator")
        return sub

    command("blueprint", "list")
    metadata = maps["blueprint"].add_parser("metadata", help="View, edit, and search blueprint discovery metadata")
    metadata_actions = metadata.add_subparsers(dest="metadata_action", required=True)
    show_meta = metadata_actions.add_parser("show")
    show_meta.add_argument("--id", required=True, dest="key")
    update_meta = metadata_actions.add_parser("update")
    update_meta.add_argument("--id", required=True, dest="key")
    update_meta.add_argument("--name")
    update_meta.add_argument("--description")
    update_meta.add_argument("--category")
    update_meta.add_argument("--technology", action="append")
    update_meta.add_argument("--platform", action="append")
    update_meta.add_argument("--keyword", action="append")
    update_meta.add_argument("--generation-instructions")
    update_meta.add_argument("--prerequisites")
    clear_meta = metadata_actions.add_parser("clear")
    clear_meta.add_argument("--id", required=True, dest="key")
    clear_meta.add_argument("--field", required=True, action="append", choices=("name", "description", "category", "technologies", "platforms", "keywords", "generation_instructions", "prerequisites"))
    search_meta = metadata_actions.add_parser("search")
    search_meta.add_argument("--query", default="")
    search_meta.add_argument("--category")
    search_meta.add_argument("--technology")
    search_meta.add_argument("--platform")
    search_meta.add_argument("--keyword")
    catalog = metadata_actions.add_parser("catalog")
    catalog.add_argument("--kind", required=True, choices=("category", "technology", "platform", "keyword"))
    catalog.add_argument("--operation", choices=("list", "add", "rename", "remove"), default="list")
    catalog.add_argument("--name")
    catalog.add_argument("--new-name")
    associate = metadata_actions.add_parser("associate")
    associate.add_argument("--id", required=True, dest="key")
    associate.add_argument("--kind", required=True, choices=("technology", "platform", "keyword"))
    associate.add_argument("--name", required=True)
    associate.add_argument("--remove", action="store_true", help="Remove this one blueprint association")
    command("blueprint", "show", key=True, version=True).add_argument("--files", action="store_true")
    command("blueprint", "inspect", key=True, version=True).add_argument("--path", required=True)
    command("blueprint", "validate").add_argument("--source", required=True, type=Path)
    importing = command("blueprint", "import")
    importing.add_argument("--source", required=True, type=Path)
    importing.add_argument("--expected-digest")
    importing.add_argument("--metadata-resolution", choices=("keep-existing", "overwrite"),
                           help="Resolve a conflict with discovery metadata supplied by the package")
    importing.add_argument("--expected-metadata-review", metavar="REVIEW",
                           help="Require the review token from the reported metadata comparison")
    exporting = command("blueprint", "export", key=True, version=True)
    exporting.add_argument("--output", required=True, type=Path)
    exporting.add_argument("--format", choices=("directory", "zip"), default="directory")
    compare = command("blueprint", "compare", key=True)
    compare.add_argument("--from", required=True, dest="before")
    compare.add_argument("--to", required=True, dest="after")
    compare.add_argument("--path")
    verify = command("blueprint", "verify", key=True, version=True)
    authorize_verify = verify.add_mutually_exclusive_group()
    authorize_verify.add_argument("--allow-execute", action="store_true")
    authorize_verify.add_argument("--plan", action="store_true")
    for action in ("certify", "activate", "deactivate", "delete", "revoke"):
        command("blueprint", action, key=True, version=action != "deactivate", approval=True, identity=True)
    evidence = command("blueprint", "evidence-export")
    evidence.add_argument("--verification-id", required=True, type=int)
    evidence.add_argument("--output", required=True, type=Path)
    command("blueprint", "evidence-import", approval=True, identity=True).add_argument("--source", required=True, type=Path)
    command("palette", "list")
    command("palette", "search").add_argument("--query", required=True)
    command("palette", "show", key=True)
    command("palette", "remove", key=True, approval=True)
    command("palette", "import").add_argument("--source", required=True, type=Path)
    command("palette", "update", key=True).add_argument("--source", required=True, type=Path)
    plan = command("project", "plan")
    create = command("project", "create")
    for sub in (plan, create):
        sub.add_argument("--config", required=True, type=Path)
        sub.add_argument("--palette", action="append", metavar="ID")
        sub.add_argument("--default-palette", metavar="ID")
    create.add_argument("--allow-execute", action="store_true")
    for action in ("publish", "cancel"):
        decision = command("project", action, approval=True)
        decision.add_argument("--job", required=True)
        decision.add_argument("--review", required=True)
    command("history", "list").add_argument("--status", choices=("planned", "generating", "verifying", "publishing",
                                                               "succeeded", "failed", "cancelled", "interrupted"))
    command("history", "show").add_argument("--job", required=True)
    command("history", "recover")
    command("history", "clean-stage", approval=True).add_argument("--job", required=True)
    for action in ("backup", "restore", "check", "initialize", "migrate"):
        sub = command("database", action, approval=action in {"restore", "initialize", "migrate"})
        sub.add_argument("--database", choices=("application", "blueprints"), required=True)
        if action == "backup":
            sub.add_argument("--output", type=Path, required=True)
        if action == "restore":
            sub.add_argument("--source", type=Path, required=True)
    command("profile", "list")
    for action, parameter in (("save", "config"), ("export", "output"), ("delete", None)):
        sub = command("profile", action, approval=action == "delete")
        sub.add_argument("--name", required=True)
        if parameter:
            sub.add_argument("--" + parameter, type=Path, required=True)
    command("settings", "show")
    setting = command("settings", "set")
    setting.add_argument("--key", required=True)
    setting.add_argument("--value-json", required=True)
    return root


def _load(path: Path) -> dict:
    return read_json(checked_path(path.absolute()))


def _dispatch(studio: Studio, args: argparse.Namespace, cancel: Event) -> dict:
    group = args.group
    action = getattr(args, "action", None)
    if group == "doctor":
        return studio.doctor()
    if group == "blueprint":
        key = getattr(args, "key", None)
        version = getattr(args, "version", None)
        library = studio.library
        verification = studio.verification
        if action == "metadata":
            meta = studio.metadata
            if args.metadata_action == "show":
                return meta.get(args.key)
            if args.metadata_action == "search":
                return {"blueprints": meta.search(args.query, category=args.category, technology=args.technology,
                    platform=args.platform, keyword=args.keyword)}
            if args.metadata_action == "catalog":
                return {"values": meta.catalog(args.kind) if args.operation == "list" else
                    meta.maintain_catalog(args.kind, args.operation, args.name or "", args.new_name)}
            if args.metadata_action == "associate":
                return meta.associate(args.key, args.kind, args.name, add=not args.remove)
            if args.metadata_action == "clear":
                return meta.remove(args.key, args.field)
            values = {field: getattr(args, field) for field in
                ("name", "description", "generation_instructions", "prerequisites") if getattr(args, field) is not None}
            if args.category is not None:
                values["category"] = args.category or None
            for field, argname in (("technologies", "technology"), ("platforms", "platform"), ("keywords", "keyword")):
                if getattr(args, argname) is not None:
                    values[field] = getattr(args, argname)
            if not values:
                raise StudioError(2, "metadata-empty-update", "Provide at least one metadata field to update.")
            return meta.update(args.key, values)
        if action == "list":
            return {"versions": library.versions()}
        if action == "show":
            return library.describe(key, version, files=args.files)
        if action == "inspect":
            return library.inspect(key, version, args.path)
        if action == "validate":
            return studio.validate_package(args.source)
        if action == "import":
            return studio.install(args.source, args.expected_digest, metadata_resolution=args.metadata_resolution,
                                  expected_review=args.expected_metadata_review)
        if action == "export":
            return studio.export(key, version, args.output, args.format)
        if action == "compare":
            return library.compare(key, args.before, args.after, args.path)
        if action == "verify":
            if args.plan:
                return verification.preview(key, version)
            return verification.verify(key, version, allow_execute=args.allow_execute, cancel=cancel)
        if action == "certify":
            return verification.certify(key, version, confirm=args.confirm, operator=args.operator or studio.get_operator())
        if action == "evidence-export":
            return verification.export(args.verification_id, args.output)
        if action == "evidence-import":
            return verification.import_report(args.source, confirm=args.confirm, operator=args.operator or studio.get_operator())
        return studio.lifecycle(action, key, version if action != "deactivate" else None,
                                confirm=args.confirm, operator=args.operator)
    if group == "palette":
        palettes = studio.palettes
        if action in {"list", "search"}:
            return {"palettes": palettes.list(getattr(args, "query", ""))}
        if action == "show":
            return palettes.show(args.key)
        if action == "remove":
            authorization(args.confirm)
            return palettes.remove(args.key)
        return palettes.save(args.source, getattr(args, "key", None))
    if group == "project":
        if action in {"publish", "cancel"}:
            authorization(args.confirm)
            return studio.generation.resolve_review(args.job, args.review, publish=action == "publish", cancel=cancel)
        setup = _load(args.config)
        if args.palette is not None or args.default_palette is not None:
            setup_contract(setup)
        if args.palette is not None:
            setup["palettes"] = args.palette
            setup.pop("default_palette", None)
        if args.default_palette is not None:
            setup["default_palette"] = args.default_palette
        if action == "plan":
            return studio.generation.plan(setup).describe()
        return studio.generation.create(setup, allow_execute=args.allow_execute, cancel=cancel)
    if group == "history":
        if action == "recover":
            return {"jobs": studio.generation.recover()}
        if action == "clean-stage":
            authorization(args.confirm)
            return studio.generation.clean_interrupted(args.job)
        return studio.history(args.job if action == "show" else None, args.status if action == "list" else None)
    if group == "database":
        database = studio.databases[args.database]
        if action == "check":
            return database.check()
        if action == "backup":
            return database.backup(args.output)
        authorization(args.confirm)
        if action == "restore":
            return database.restore(args.source)
        return database.initialize() if action == "initialize" else database.migrate()
    if group == "profile":
        if action == "list":
            return {"profiles": studio.application.profiles()}
        if action == "save":
            return studio.save_profile(args.name, _load(args.config))
        if action == "export":
            return studio.export_profile(args.name, args.output)
        authorization(args.confirm)
        studio.application.delete_profile(args.name)
        return {"name": args.name}
    if group == "settings":
        if action == "show":
            return studio.application.settings()
        return studio.save_setting(args.key, strict_json(args.value_json.encode("utf-8"), source="--value-json"))
    raise StudioError(2, "command", "Choose a command or run with --help.")


def _emit(name: str, data: dict, error: StudioError | None, *, machine: bool) -> int:
    review = name == "project create" and error is None and data.get("verification") == "review-required"
    warnings = name == "project publish" and error is None and data.get("verification") == "warnings"
    code = error.code if error else 3 if review else 0
    status = {0: "succeeded", 3: "blocked", 7: "cancelled"}.get(code, "failed")
    message = str(error) if error else {"project plan": "Plan validated", "project create": "Verified project published"}.get(name, "Operation completed")
    diagnostics = []
    if review or warnings:
        status = "review-required" if review else "succeeded"
        message = "Review the checks before publishing or cancelling the staged project." if review else "Project generated with warnings."
        diagnostics = [{"severity": "warning", "code": check["reason"], "check_id": check["id"],
                        "message": check["message"]} for check in data["checks"] if check["status"] != "passed"]
    elif name == "project cancel" and error is None:
        status, message = "cancelled", "Staged project cancelled."
    if error:
        entry = {"severity": "error", "code": error.reason, "message": message}
        if error.field:
            entry["field"] = error.field
        diagnostics.append(entry)
    result = {"contract_version": 1, "command": name, "status": status, "code": code, "message": message,
              "operation_id": data.get("job_id") or data.get("verification_id"), "data": data, "diagnostics": diagnostics}
    if machine:
        print(json.dumps(result, ensure_ascii=True, separators=(",", ":"), allow_nan=False))
    elif error or review:
        print(message, file=sys.stderr)
        if data:
            print(json.dumps(data, ensure_ascii=True, indent=2), file=sys.stderr)
    elif "help" in data:
        print(data["help"], end="")
    elif name == "version":
        print(data["version"])
    else:
        print(json.dumps(data, ensure_ascii=True, indent=2))
    return code


def main(argv: list[str] | None = None) -> int:
    """Run one request. GUI and Tk import are reached only by explicit desktop dispatch."""
    argv = sys.argv[1:] if argv is None else argv
    machine = "--json" in argv
    name = "arguments"
    cancel = Event()
    previous = None
    try:
        definition = parser()
        args = definition.parse_args(argv)
        if args.group is None and args.version:
            return _emit("version", {"version": __version__}, None, machine=machine)
        if args.group is None:
            raise HelpRequested(definition.format_help())
        name = " ".join(filter(None, (args.group, getattr(args, "action", None))))
        studio = Studio(args.data_dir)
        if args.group == "gui":
            if machine:
                raise StudioError(2, "gui-json", "Launch the GUI without --json.")
            if args.smoke and args.data_dir is None:
                raise StudioError(2, "smoke-data", "Use an explicit disposable --data-dir for a native smoke run.")
            from .gui import launch

            return launch(studio, smoke=args.smoke, report=args.smoke_report)
        if current_thread() is main_thread():
            previous = signal.signal(signal.SIGINT, lambda *_: cancel.set())
        return _emit(name, _dispatch(studio, args, cancel), None, machine=machine)
    except HelpRequested as request:
        return _emit("help", {"help": str(request)}, None, machine=machine)
    except StudioError as exc:
        return _emit(name, exc.data, exc, machine=machine)
    except KeyboardInterrupt:
        return _emit(name, {}, StudioError(7, "interrupted", "Operation interrupted. Check generation history before retrying."), machine=machine)
    except OSError:
        return _emit(name, {}, StudioError(5, "local-io", "Local I/O failed. Check the selected path, permissions and available disk space."), machine=machine)
    except Exception:
        return _emit(name, {}, StudioError(5, "internal-error", "Operation failed internally. Check the database and retry."), machine=machine)
    finally:
        if previous is not None:
            signal.signal(signal.SIGINT, previous)
