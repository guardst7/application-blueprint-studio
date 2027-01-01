"""Safe directory and ZIP ingestion, exact byte snapshots and detached export."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import struct
import tempfile
from typing import Literal
from uuid import uuid4
import zipfile
import zlib

from .contracts import PLATFORMS, VERSION, contract, options_schema, resolve_setup, validate
from .domain import StudioError, canonical, digest, strict_json
from .filesystem import checked_path, no_replace, portable, unsafe_stat
from .metadata import package_metadata
from .rendering import checked_template

MAX_ENTRIES = 20_000
MAX_FILE = 32 * 1_048_576
MAX_TOTAL = 256 * 1_048_576
MAX_CONTROL = 1_048_576
MAX_RATIO = 1000
METADATA_FILE = "blueprint-metadata.json"
RESERVED = {".abs-provenance.json", ".abs-setup.json", ".abs-stage.json", ".abs-publication.json"}
BINARY_ASSETS = {".bin", ".bmp", ".gif", ".ico", ".icns", ".jpg", ".jpeg", ".png", ".webp", ".ttf", ".otf", ".pdf", ".wav"}
SHELLS = {"cmd", "command", "powershell", "pwsh", "bash", "sh", "zsh", "fish", "dash", "wsl"}


@dataclass(frozen=True, slots=True)
class Entry:
    """One independent file or directory, with POSIX permission bits when available."""

    path: str
    content: bytes | None
    mode: int | None = None

    @property
    def kind(self) -> Literal["directory", "file"]:
        return "directory" if self.content is None else "file"

    def inventory(self) -> dict:
        """Return the exact path/kind/size/hash/mode item used for package digesting."""
        return {"path": self.path, "kind": self.kind, "size": len(self.content or b""),
                "sha256": None if self.content is None else digest(self.content), "mode": self.mode}


@dataclass(frozen=True, slots=True)
class Package:
    """Validated snapshot of every supported entry and exact canonical identity."""

    manifest: dict
    schema: dict
    entries: tuple[Entry, ...]
    digest: str
    metadata: dict | None = None

    def summary(self) -> dict:
        """Return safe preflight details used before import."""
        return {"blueprint_id": self.manifest["blueprint_id"], "version": self.manifest["version"],
                "digest": self.digest, "manifest": self.manifest, "entry_count": len(self.entries)}


def _bound(path: str) -> int:
    return MAX_CONTROL if path in {"blueprint.json", "schema.json", METADATA_FILE} else MAX_FILE


def _fingerprint(info: os.stat_result) -> tuple:
    # Windows supplies different ctime semantics for path and descriptor queries.
    common = (info.st_dev, info.st_ino, info.st_mode, info.st_size, info.st_mtime_ns)
    return common if os.name == "nt" else (*common, info.st_ctime_ns)


def _mode(info: os.stat_result) -> int | None:
    return stat.S_IMODE(info.st_mode) & 0o777 if os.name != "nt" else None


def directory_entries(root: Path) -> list[Entry]:
    """Read a bounded, stable tree of regular files and directories."""
    seen: dict[Path, tuple] = {}
    entries = []
    total = 0

    def visit(directory: Path) -> None:
        nonlocal total
        seen[directory] = _fingerprint(directory.lstat())
        with os.scandir(directory) as children:
            for child in children:
                if len(entries) >= MAX_ENTRIES:
                    raise StudioError(2, "package-size", "Package exceeds its entry limit.")
                file = Path(child.path)
                relative = file.relative_to(root).as_posix()
                portable(relative)
                # DirEntry.stat reports a zero link count on Windows. lstat also
                # gives a file identity suitable for comparison against fstat.
                info = file.lstat()
                if unsafe_stat(info):
                    raise StudioError(2, "package-link", "Package entries must not be links or reparse points.")
                if stat.S_ISDIR(info.st_mode):
                    entries.append(Entry(relative, None, _mode(info)))
                    visit(file)
                    continue
                if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                    raise StudioError(2, "package-type", "Package entries must be regular files or directories.")
                if info.st_size > _bound(relative) or total + info.st_size > MAX_TOTAL:
                    raise StudioError(2, "package-size", "Package exceeds its file or byte limit.")
                fd = os.open(file, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
                             | getattr(os, "O_NONBLOCK", 0))
                with os.fdopen(fd, "rb") as source:
                    signature = _fingerprint(info)
                    if _fingerprint(os.fstat(source.fileno())) != signature:
                        raise StudioError(4, "source-changed", "Package changed during validation. Retry with a stable copy.")
                    data = source.read(info.st_size + 1)
                    if len(data) != info.st_size or _fingerprint(os.fstat(source.fileno())) != signature:
                        raise StudioError(4, "source-changed", "Package changed during validation. Retry with a stable copy.")
                seen[file] = signature
                entries.append(Entry(relative, data, _mode(info)))
                total += len(data)

    visit(root)
    if any(_fingerprint(path.lstat()) != fingerprint for path, fingerprint in seen.items()):
        raise StudioError(4, "source-changed", "Package changed during validation. Retry with a stable copy.")
    return entries


def _zip_header(source) -> tuple[int, int]:
    """Check a bounded single-disk central directory before ZipFile allocates entries."""
    size = source.seek(0, os.SEEK_END)
    if size > MAX_TOTAL + 36 * 1_048_576:
        raise StudioError(2, "archive-size", "ZIP exceeds the package archive budget.")
    source.seek(max(0, size - 65_557))
    tail = source.read(65_557)
    end = tail.rfind(b"PK\x05\x06")
    if end < 0 or len(tail) - end < 22:
        raise StudioError(2, "archive-header", "ZIP has no supported end-of-directory record.")
    _, disk, central_disk, disk_count, count, central_bytes, start, comment = struct.unpack_from("<4s4H2IH", tail, end)
    if (disk or central_disk or disk_count != count or count > MAX_ENTRIES or central_bytes > 32 * 1_048_576
            or start + central_bytes != size - len(tail) + end or comment != len(tail) - end - 22):
        raise StudioError(2, "archive-header", "ZIP must be bounded, single-disk and use standard headers.")
    return count, start


def _zip(root: Path) -> list[Entry]:
    original = root.lstat()
    if not stat.S_ISREG(original.st_mode) or original.st_nlink != 1:
        raise StudioError(2, "archive-type", "Select a regular ZIP file without hard links.")
    with root.open("rb") as source:
        signature = _fingerprint(original)
        if _fingerprint(os.fstat(source.fileno())) != signature:
            raise StudioError(4, "source-changed", "ZIP changed before opening.")
        count, central = _zip_header(source)
        with zipfile.ZipFile(source) as archive:
            entries = []
            total = 0
            keys = set()
            infos = archive.infolist()
            if len(infos) != count:
                raise StudioError(2, "archive-header", "ZIP entry count disagrees with its directory.")
            for info in infos:
                directory = info.is_dir()
                path = info.orig_filename[:-1] if directory else info.orig_filename
                key = portable(path)
                if (key in keys or info.orig_filename != info.filename or info.volume
                        or info.flag_bits & ~0x80E or info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                        or info.header_offset >= central):
                    raise StudioError(2, "archive-entry", "ZIP contains a duplicate or unsupported entry.")
                keys.add(key)
                unix = info.external_attr >> 16
                expected_type = stat.S_IFDIR if directory else stat.S_IFREG
                if (stat.S_IFMT(unix) not in (0, expected_type) or info.external_attr & 0x400
                        or (not directory and info.external_attr & 0x10)):
                    raise StudioError(2, "archive-entry-type", "ZIP contains a link or nonregular file type.")
                mode = (unix & 0o777) if info.create_system == 3 and (unix or info.external_attr == 0) else None
                if (info.file_size > _bound(path) or total + info.file_size > MAX_TOTAL
                        or (info.file_size > max(1, info.compress_size) * MAX_RATIO and info.file_size > MAX_CONTROL)
                        or (directory and info.file_size)):
                    raise StudioError(2, "archive-entry-size", "ZIP entry exceeds the file, package or compression limit.")
                with archive.open(info) as item:
                    data = item.read(info.file_size + 1)
                if len(data) != info.file_size:
                    raise StudioError(2, "archive-entry-length", "ZIP entry byte count does not match its header.")
                total += len(data)
                entries.append(Entry(path, None if directory else data, mode))
        if (_fingerprint(os.fstat(source.fileno())) != signature or _fingerprint(root.lstat()) != signature):
            raise StudioError(4, "source-changed", "ZIP changed during validation. Retry with a stable copy.")
    return entries


def _tree(entries: list[Entry] | tuple[Entry, ...]) -> dict[str, Entry]:
    indexed = {}
    keys = {}
    for entry in entries:
        key = portable(entry.path)
        if key in keys:
            raise StudioError(2, "path-collision", "Package contains duplicate or case-colliding paths.")
        keys[key] = entry.path
        indexed[entry.path] = entry
    for entry in entries:
        parent = entry.path.rpartition("/")[0]
        while parent:
            key = portable(parent)
            if key in keys:
                if keys[key] != parent or indexed[parent].content is not None:
                    raise StudioError(2, "parent-conflict", "Package contains a file/directory or case conflict.")
            else:
                indexed[parent] = Entry(parent, None)
                keys[key] = parent
            if len(indexed) > MAX_ENTRIES:
                raise StudioError(2, "package-size", "Package exceeds the canonical entry limit.")
            parent = parent.rpartition("/")[0]
    return dict(sorted(indexed.items()))


def _check_manifest(manifest: dict, schema: dict, entries: dict[str, Entry], package_digest: str) -> None:
    if not VERSION.fullmatch(manifest["version"]):
        raise StudioError(2, "semantic-version", "Use three bounded numeric semantic version components.")
    if len(manifest["tools"]) > 32 or len(manifest["checks"]) > 32 or len(manifest.get("certification_samples", [])) > 8:
        raise StudioError(2, "recipe-limit", "Use at most 32 tools and checks and at most eight certification samples.")
    platforms = set(manifest["target_platforms"])
    if platforms - PLATFORMS:
        raise StudioError(3, "target-platform", "Contract version one supports Windows and Linux.")
    tools = {tool["id"]: tool for tool in manifest["tools"]}
    checks = {check["id"]: check for check in manifest["checks"]}
    if len(tools) != len(manifest["tools"]) or len(checks) != len(manifest["checks"]):
        raise StudioError(2, "duplicate-recipe", "Tool and check identifiers must be unique.")
    for tool in tools.values():
        if tool["executable"].lower().removesuffix(".exe") in SHELLS or tool["executable"].lower().endswith((".cmd", ".bat", ".ps1")):
            raise StudioError(2, "shell-recipe", "Recipes must select a direct executable and may not invoke a shell.")
    coverage = set()
    for check in checks.values():
        command_platforms = set(check["platforms"])
        if command_platforms - platforms or check["tool"] not in tools:
            raise StudioError(2, "invalid-recipe", "Check references an undeclared tool or target.")
        if check["cwd"] != ".":
            portable(check["cwd"])
        if any(any(ord(char) < 32 or char in "|&<>;`" for char in arg) or "$" in arg or "%" in arg
               for arg in check["argv"]):
            raise StudioError(2, "unsafe-argument", "Checks must use static arguments without shell fragments or expansions.")
        coverage.update((platform, check["phase"]) for platform in command_platforms)
    if not {(platform, "generation") for platform in platforms}.issubset(coverage):
        raise StudioError(2, "recipe-coverage", "Every target platform needs a generation check.")
    rules = set()
    for rule in manifest["file_rules"]:
        path = rule["path"]
        portable(path)
        entry = entries.get(f"templates/{path}")
        if path in rules or entry is None or entry.content is None:
            raise StudioError(2, "file-rule", "Each file rule must reference one distinct template file.")
        rules.add(path)
        if "when_option" in rule and rule["when_option"]["key"] not in schema["properties"]:
            raise StudioError(2, "option-rule", "Conditional file rule references an unknown option.")
        if rule["mode"] == "render":
            if PurePosixPath(path).suffix.lower() in BINARY_ASSETS:
                raise StudioError(2, "template-type", "Binary asset paths may be copied without rendering.")
            checked_template(entry.content, path)
    if any(f"templates/{path}".casefold() in (key.casefold() for key in entries) for path in RESERVED):
        raise StudioError(2, "reserved-output", "Template tree collides with generator-owned metadata.")
    if capability := manifest.get("palette"):
        output = capability["output"]
        key = portable(f"templates/{output}")
        parent = entries.get(f"templates/{output}".rpartition("/")[0])
        if (not output.endswith(".json") or key in {path.casefold() for path in entries}
                or output.casefold() in RESERVED
                or ("/" in output and (parent is None or parent.content is not None))):
            raise StudioError(2, "palette-output", "Declare an unused .json output in an existing template directory.")
        if set(capability["required_roles"]).intersection(capability["optional_roles"]):
            raise StudioError(2, "palette-roles", "Required and optional palette roles must be distinct.")
        if any(set(pair) - set(capability["required_roles"]) for pair in capability.get("contrast_pairs", [])):
            raise StudioError(2, "palette-roles", "Contrast pairs must reference required palette roles.")
    for path in manifest.get("certification_samples", []):
        portable(path)
        if not path.startswith("examples/") or path not in entries or entries[path].content is None:
            raise StudioError(2, "sample-path", "Certification samples must reference files under examples/.")
        sample = strict_json(entries[path].content, source=path)
        resolved = resolve_setup(sample, manifest, schema, package_digest)
        if resolved["repository_parent"] != "__ABS_TEST_ROOT__":
            raise StudioError(2, "sample-root", "Certification samples must use the __ABS_TEST_ROOT__ parent.")


def validate_entries(entries: list[Entry] | tuple[Entry, ...]) -> Package:
    """Validate a complete exact-byte package assembled from files or the library."""
    tree = _tree(entries)
    missing = [name for name in ("blueprint.json", "schema.json") if name not in tree or tree[name].content is None]
    if missing:
        names = " and ".join(missing)
        raise StudioError(2, "package-layout", f"Select the package folder or ZIP with {names} at its root.")
    if "templates" not in tree or tree["templates"].content is not None:
        hint = " Build the portable package from this source or import a built copy." if "reference" in tree else ""
        raise StudioError(2, "package-layout", "The package is missing a templates/ folder." + hint, field="templates")
    if not any(path.startswith("templates/") and entry.content is not None for path, entry in tree.items()):
        raise StudioError(2, "package-layout", "The templates/ folder must contain at least one file.", field="templates")
    total = 0
    for path, entry in tree.items():
        if entry.content is None:
            continue
        total += len(entry.content)
        if len(entry.content) > _bound(path) or total > MAX_TOTAL:
            raise StudioError(2, "package-size", "Package exceeds its file or byte limit.")
        if PurePosixPath(path).suffix.lower() not in BINARY_ASSETS:
            try:
                if "\x00" in entry.content.decode("utf-8"):
                    raise UnicodeError("null byte")
            except UnicodeError as exc:
                raise StudioError(2, "binary-asset", f"Binary data is not allowed for this asset type: {path}.") from exc
    manifest = strict_json(tree["blueprint.json"].content, source="blueprint.json")
    if isinstance(manifest, dict) and type(manifest.get("contract_version")) is int and manifest["contract_version"] != 1:
        raise StudioError(3, "manifest-version", "This blueprint uses an unsupported contract version.")
    validate(contract("blueprint-manifest"), manifest, section="manifest")
    schema = options_schema(strict_json(tree["schema.json"].content, source="schema.json"))
    metadata = None
    if METADATA_FILE in tree:
        content = tree[METADATA_FILE].content
        if content is None:
            raise StudioError(2, "metadata-file", f"{METADATA_FILE} must be a file at the package root.")
        metadata = package_metadata(strict_json(content, source=METADATA_FILE))
    entries = tuple(tree.values())
    package_digest = digest(canonical([entry.inventory() for entry in entries]))
    _check_manifest(manifest, schema, tree, package_digest)
    return Package(manifest, schema, entries, package_digest, metadata)


def load_package(source: Path) -> Package:
    """Read a validated snapshot once, without extraction or execution."""
    source = checked_path(source.absolute())
    try:
        entries = directory_entries(source) if source.is_dir() else _zip(source)
        return validate_entries(entries)
    except (zipfile.BadZipFile, NotImplementedError, EOFError, zlib.error, struct.error, UnicodeError) as exc:
        raise StudioError(2, "invalid-archive", "The package contains invalid or unsupported ZIP data.") from exc
    except FileNotFoundError as exc:
        raise StudioError(4, "source-changed", "Package changed while it was being read.") from exc


@contextmanager
def _export_workspace(parent: Path) -> Iterator[Path]:
    """Stage on the destination filesystem and remove the workspace on exit."""
    if os.name != "nt":
        with tempfile.TemporaryDirectory(dir=parent, prefix=".abs-export-") as scratch:
            yield Path(scratch)
        return

    # Python 3.13 creates TemporaryDirectory with a private Windows DACL.
    # A same-volume rename keeps that DACL, so stage under inherited access.
    scratch = parent / f".abs-export-{uuid4().hex}"
    scratch.mkdir()
    try:
        yield scratch
    finally:
        shutil.rmtree(scratch)


def export_package(package: Package, destination: Path, format: str) -> dict:
    """Export every supported entry to a new directory or deterministic ZIP."""
    destination = checked_path(destination.absolute(), missing=True)
    checked_path(destination.parent)
    if format not in {"zip", "directory"}:
        raise StudioError(2, "export-format", "Select zip or directory export.")
    with _export_workspace(destination.parent) as scratch:
        stage = scratch / "package"
        if format == "zip":
            with zipfile.ZipFile(stage, "x", allowZip64=False) as archive:
                for entry in package.entries:
                    directory = entry.content is None
                    info = zipfile.ZipInfo(entry.path + ("/" if directory else ""))
                    info.create_system = 3 if entry.mode is not None else 0
                    info.external_attr = ((stat.S_IFDIR if directory else stat.S_IFREG) | entry.mode) << 16 if entry.mode is not None else 0
                    info.external_attr |= 0x10 if directory else 0x20
                    archive.writestr(info, entry.content or b"", compress_type=zipfile.ZIP_STORED)
        else:
            stage.mkdir()
            for entry in package.entries:
                target = stage / entry.path
                if entry.content is None:
                    target.mkdir()
                else:
                    target.write_bytes(entry.content)
            if os.name != "nt":
                for entry in reversed(package.entries):
                    if entry.mode is not None:
                        (stage / entry.path).chmod(entry.mode)
        no_replace(stage, destination)
    mode_loss = format == "directory" and any((entry.mode is None) != (os.name == "nt") for entry in package.entries)
    return {"output": str(destination), "digest": package.digest, "mode_loss": mode_loss}
