"""SQLite library queries, complete snapshots and explicit lifecycle mutations."""

from __future__ import annotations

from collections.abc import Callable
import difflib
import json
import sqlite3

from .contracts import POLICY
from .domain import StudioError, canonical, digest, strict_json, utc_now
from .filesystem import portable
from .metadata import MetadataRepository
from .packages import Entry, MAX_ENTRIES, MAX_FILE, MAX_TOTAL, Package, validate_entries
from .palettes import check_palettes
from .repositories import Database

INVENTORY = """SELECT relative_path AS path, entry_kind AS kind, file_size AS size,
                     sha256, portable_mode AS mode FROM blueprint_entries WHERE version_id=? ORDER BY relative_path"""
VERSIONS = """SELECT v.version_id, v.blueprint_key AS blueprint_id, v.version_label AS version,
                     v.package_sha256 AS digest, v.imported_at, c.certification_id,
                     c.policy_version, a.version_id IS NOT NULL AS active
              FROM blueprint_versions v LEFT JOIN blueprint_certifications c ON c.version_id=v.version_id
              LEFT JOIN blueprint_active_versions a ON a.version_id=v.version_id WHERE v.sealed=1"""
PREVIEW = 16_384


def _snapshot(connection: sqlite3.Connection, version: dict) -> Package:
    rows = connection.execute(INVENTORY, (version["version_id"],))
    inventory = [dict(row) for row in rows]
    if (len(inventory) > MAX_ENTRIES or sum(row["size"] for row in inventory) > MAX_TOTAL
            or any(row["size"] > MAX_FILE for row in inventory)):
        raise StudioError(5, "stored-size", "Installed snapshot exceeds the package limits.")
    entries = []
    rows = connection.execute("""SELECT relative_path,content,portable_mode,path_key
        FROM blueprint_entries WHERE version_id=? ORDER BY relative_path""", (version["version_id"],))
    try:
        for index, row in enumerate(rows):
            entry = Entry(*row[:3])
            if portable(entry.path) != row[3] or entry.inventory() != inventory[index]:
                raise StudioError(5, "entry-integrity", "An installed entry differs from its stored inventory.")
            entries.append(entry)
        package = validate_entries(entries)
    except StudioError as exc:
        if exc.code == 5:
            raise
        raise StudioError(5, "stored-package", "An installed package failed its contract or path validation.") from exc
    if (len(package.entries) != len(inventory) or package.digest != version["digest"]
            or package.manifest["blueprint_id"] != version["blueprint_id"]
            or package.manifest["version"] != version["version"]):
        raise StudioError(5, "package-integrity", "The installed snapshot differs from its indexed identity or digest.")
    return package


def check_library(connection: sqlite3.Connection) -> None:
    """Verify all sealed contents and reject an incomplete library transaction."""
    if connection.execute("SELECT 1 FROM blueprint_versions WHERE sealed=0 LIMIT 1").fetchone():
        raise StudioError(5, "unsealed-library", "Library contains an unsealed version.")
    for row in connection.execute(VERSIONS):
        selected = dict(row)
        package = _snapshot(connection, selected)
        if selected["policy_version"] == POLICY:
            _check_certificate(connection, selected, package)
    check_palettes(connection)


def _check_certificate(connection: sqlite3.Connection, version: dict, package: Package) -> None:
    # Import here because the verification coordinator also uses this repository.
    from .verification import validate_passing

    rows = connection.execute("""SELECT v.target_platform,v.report_json FROM certification_evidence AS e
        JOIN blueprint_verifications AS v ON v.verification_id=e.verification_id AND v.version_id=e.version_id
        WHERE e.certification_id=? AND e.version_id=? AND v.policy_version=? AND v.status='passed'""",
        (version["certification_id"], version["version_id"], POLICY))
    platforms = set()
    try:
        for row in rows:
            report = json.loads(row["report_json"])
            validate_passing(report, package)
            if report["platform"] != row["target_platform"]:
                raise ValueError("inconsistent native platform")
            platforms.add(row["target_platform"])
        if platforms != set(package.manifest["target_platforms"]):
            raise ValueError("incomplete native evidence")
    except (ValueError, TypeError, StudioError) as exc:
        raise StudioError(5, "certification-integrity", "Installed certification does not have complete exact-version evidence.") from exc


def _version_order(row: dict | sqlite3.Row) -> tuple[int, ...]:
    return tuple(map(int, row["version"].split(".")))


def _find(connection: sqlite3.Connection, key: str, version: str | None, *, latest: bool = False) -> dict:
    if version is None and latest:
        rows = connection.execute(VERSIONS + " AND v.blueprint_key=?", (key,))
        row = max(rows, key=_version_order, default=None)
    elif version is None:
        row = connection.execute(VERSIONS + " AND v.blueprint_key=? ORDER BY a.version_id IS NOT NULL DESC, v.imported_at DESC, v.version_id DESC LIMIT 1", (key,)).fetchone()
    else:
        row = connection.execute(VERSIONS + " AND v.blueprint_key=? AND v.version_label=?", (key, version)).fetchone()
    if row is None:
        raise StudioError(3, "version-unavailable", "The requested blueprint version is unavailable. Import the blueprint or choose an installed version.")
    return dict(row)


def _control(connection: sqlite3.Connection, version_id: int, name: str) -> dict:
    row = connection.execute("""SELECT file_size,sha256,substr(content,1,1048577) FROM blueprint_entries
        WHERE version_id=? AND relative_path=? AND entry_kind='file'""", (version_id, name)).fetchone()
    if row is None or row[0] > 1_048_576 or digest(row[2]) != row[1]:
        raise StudioError(5, "control-integrity", "An installed control file failed its integrity check.")
    return strict_json(row[2], source=name)


class BlueprintRepository:
    """Authoritative installed versions, backed only by the library database."""

    def __init__(self, database: Database) -> None:
        self.database = database

    def versions(self) -> list[dict]:
        """List installed versions and lifecycle without reading any entry BLOBs."""
        with self.database.connect() as connection:
            rows = [dict(row) for row in connection.execute(VERSIONS)]
        return sorted(rows, key=lambda row: (row["blueprint_id"], _version_order(row)))

    def versions_by_blueprint(self) -> dict[str, list[dict]]:
        """Group installed versions by blueprint ID, newest first within each group."""
        grouped = {}
        for row in self.versions():
            grouped.setdefault(row["blueprint_id"], []).append(row)
        for versions in grouped.values():
            versions.reverse()
        return grouped

    def describe(self, key: str, version: str | None, *, files: bool = False, latest: bool = False) -> dict:
        """Fetch bounded controls and optionally the inventory, with opt-in latest-version lookup."""
        with self.database.connect() as connection:
            summary = _find(connection, key, version, latest=latest)
            identifier = summary["version_id"]
            summary["manifest"] = _control(connection, identifier, "blueprint.json")
            summary["schema"] = _control(connection, identifier, "schema.json")
            summary["certified"] = summary["policy_version"] == POLICY
            summary["evidence"] = [dict(row) for row in connection.execute("""SELECT verification_id,
                target_platform,policy_version,started_at,finished_at,status FROM blueprint_verifications
                WHERE version_id=? ORDER BY verification_id DESC LIMIT 100""", (identifier,))]
            if files:
                summary["files"] = [dict(row) for row in connection.execute(INVENTORY, (identifier,))]
            return summary

    def snapshot(self, key: str, version: str | None, *, certified: bool = False,
                 latest: bool = False) -> tuple[dict, Package]:
        """Resolve and validate an exact snapshot, with opt-in latest-version lookup."""
        with self.database.connect() as connection:
            summary = _find(connection, key, version, latest=latest)
            if certified and summary["policy_version"] != POLICY:
                raise StudioError(3, "certification-required", "The selected version needs a current certification.")
            package = _snapshot(connection, summary)
            if certified:
                _check_certificate(connection, summary, package)
            return summary, package

    def install(self, package: Package, *, metadata_resolution: str | None = None,
                expected_review: str | None = None) -> dict:
        """Install a snapshot and its metadata atomically, or return a conflict for review.

        When provided, the review token must match the current comparison and package digest.
        No transaction remains open while a caller reviews a conflict.
        """
        if metadata_resolution not in (None, "keep-existing", "overwrite"):
            raise StudioError(2, "metadata-resolution", "Choose keep-existing or overwrite.")
        if expected_review is not None and metadata_resolution is None:
            raise StudioError(2, "metadata-resolution", "Provide a metadata resolution when pinning a review.")
        with self.database.connect(write=True) as connection:
            now = utc_now()
            key, version = package.manifest["blueprint_id"], package.manifest["version"]
            existing = connection.execute("SELECT 1 FROM blueprint_versions WHERE blueprint_key=? AND version_label=?",
                                          (key, version)).fetchone()
            if existing:
                raise StudioError(4, "version-exists", "An immutable version with this label already exists.")
            values = package.metadata or {}
            comparison = None
            if values and connection.execute("SELECT 1 FROM blueprints WHERE blueprint_key=?", (key,)).fetchone():
                fields = MetadataRepository.compare_package(connection, key, values)
                changed = [field for field, item in fields.items() if item["status"] == "changed"]
                if changed:
                    comparison = {"blueprint_id": key, "version": version, "digest": package.digest,
                                  "blueprint_name": fields["name"]["existing"] or package.manifest["display_name"],
                                  "changed_fields": changed, "fields": fields}
                    comparison["review"] = digest(canonical(comparison))
                values = {field: fields[field]["incoming"] for field in changed} if metadata_resolution == "overwrite" else {}
            if expected_review is not None and (comparison is None or comparison["review"] != expected_review):
                raise StudioError(4, "metadata-review-changed", "The package or installed metadata changed. Review the import again.",
                                  data={"metadata_comparison": comparison} if comparison else None)
            if comparison is not None and metadata_resolution is None:
                raise StudioError(4, "metadata-conflict", "Blueprint metadata differs. Choose Keep Existing or Overwrite to continue.",
                                  data={"metadata_comparison": comparison})
            connection.execute("INSERT INTO blueprints VALUES (?,?) ON CONFLICT DO NOTHING", (key, now))
            connection.execute("""INSERT INTO blueprint_metadata(blueprint_key,name,description)
                VALUES (?,?,?) ON CONFLICT(blueprint_key) DO NOTHING""",
                (key, package.manifest["display_name"], package.manifest["description"]))
            identifier = connection.execute("""INSERT INTO blueprint_versions(blueprint_key,version_label,imported_at)
                VALUES (?,?,?)""", (key, version, now)).lastrowid
            for entry in package.entries:
                inventory = entry.inventory()
                connection.execute("""INSERT INTO blueprint_entries(version_id,relative_path,path_key,entry_kind,
                    content,file_size,sha256,portable_mode) VALUES (?,?,?,?,?,?,?,?)""",
                    (identifier, entry.path, portable(entry.path), entry.kind, entry.content,
                     inventory["size"], inventory["sha256"], entry.mode))
            connection.execute("UPDATE blueprint_versions SET sealed=1, package_sha256=? WHERE version_id=?",
                               (package.digest, identifier))
            _snapshot(connection, {"version_id": identifier, "blueprint_id": key, "version": version,
                                   "digest": package.digest})
            if values:
                MetadataRepository.write_fields(connection, key, values, from_package=True)
        return package.summary()

    def inspect(self, key: str, version: str, path: str) -> dict:
        """Read metadata and at most 16 KiB of one requested file's UTF-8 preview."""
        portable(path)
        with self.database.connect() as connection:
            identifier = _find(connection, key, version)["version_id"]
            row = connection.execute("""SELECT relative_path AS path,entry_kind AS kind,file_size AS size,
                sha256,portable_mode AS mode,substr(content,1,?) AS content FROM blueprint_entries
                WHERE version_id=? AND relative_path=?""", (PREVIEW, identifier, path)).fetchone()
            if row is None:
                raise StudioError(2, "entry-missing", "That relative path is not in the selected version.")
            result = dict(row)
            raw = result.pop("content")
            text = None
            if raw is not None and b"\0" not in raw:
                try:
                    import codecs

                    text = codecs.getincrementaldecoder("utf-8")().decode(raw, final=result["size"] <= PREVIEW)
                except UnicodeDecodeError:
                    pass
            result.update(text=text, binary=raw is not None and text is None, truncated=result["size"] > PREVIEW)
            return result

    def compare(self, key: str, before: str, after: str, path: str | None = None) -> dict:
        """Compare inventory metadata, optionally showing a bounded selected text diff."""
        with self.database.connect() as connection:
            old = {row["path"]: dict(row) for row in connection.execute(INVENTORY,
                   (_find(connection, key, before)["version_id"],))}
            new = {row["path"]: dict(row) for row in connection.execute(INVENTORY,
                   (_find(connection, key, after)["version_id"],))}
        changes = [{"path": name, "change": "added" if name not in old else "removed" if name not in new else "modified",
                    "before": old.get(name), "after": new.get(name)}
                   for name in sorted(old.keys() | new.keys()) if old.get(name) != new.get(name)]
        result = {"blueprint_id": key, "from": before, "to": after, "changes": changes}
        if path is not None:
            portable(path)
            previews = [self.inspect(key, version, path) if path in inventory else {"text": "", "truncated": False}
                        for version, inventory in ((before, old), (after, new))]
            if any(item["text"] is None for item in previews):
                result["text_diff"] = None
            else:
                result["text_diff"] = "".join(difflib.unified_diff(
                    previews[0]["text"].splitlines(keepends=True), previews[1]["text"].splitlines(keepends=True),
                    fromfile=before, tofile=after))[:2 * PREVIEW]
                result["truncated"] = any(item["truncated"] for item in previews)
        return result

    def add_evidence(self, key: str, version: str, report: dict, operator: str | None = None) -> int:
        """Record evidence for the exact snapshot after coordinator validation."""
        with self.database.connect(write=True) as connection:
            current = _find(connection, key, version)
            if current["digest"] != report["digest"]:
                raise StudioError(4, "evidence-digest", "Evidence belongs to a different package digest.")
            environment = dict(report["environment"], origin="external" if operator else "native")
            if operator:
                environment["imported_by"] = operator
            return connection.execute("""INSERT INTO blueprint_verifications(version_id,target_platform,
                environment_json,policy_version,started_at,finished_at,status,report_json) VALUES (?,?,?,?,?,?,?,?)""",
                (current["version_id"], report["platform"], canonical(environment).decode(), report["policy"],
                 report["started"], report["finished"], report["status"], canonical(report).decode())).lastrowid

    def evidence(self, verification_id: int) -> dict:
        """Read exact structured verification output from one immutable row."""
        with self.database.connect() as connection:
            row = connection.execute("SELECT report_json FROM blueprint_verifications WHERE verification_id=?",
                                     (verification_id,)).fetchone()
            if row is None:
                raise StudioError(2, "evidence-missing", "Verification record does not exist.")
            return json.loads(row[0])

    def certify(self, key: str, version: str, operator: str,
                passing: Callable[[dict, Package], bool]) -> dict:
        """Atomically link a selected passing run for every required target."""
        with self.database.connect(write=True) as connection:
            selected = _find(connection, key, version)
            if selected["certification_id"] is not None:
                raise StudioError(4, "already-certified", "Revoke the existing certification before replacing it.")
            identifier = selected["version_id"]
            package = _snapshot(connection, selected)
            platforms = set(package.manifest["target_platforms"])
            evidence = {}
            for row in connection.execute("""SELECT verification_id,target_platform,report_json FROM
                blueprint_verifications WHERE version_id=? AND policy_version=? AND status='passed'
                ORDER BY verification_id DESC""", (identifier, POLICY)):
                if row[1] not in evidence and row[1] in platforms:
                    report = json.loads(row[2])
                    if report["platform"] == row[1] and passing(report, package):
                        evidence[row[1]] = row[0]
            if evidence.keys() != platforms:
                missing = sorted(platforms - evidence.keys())
                raise StudioError(3, "incomplete-evidence", "Passing native evidence is required for: " + ", ".join(missing) + ".",
                                  data={"missing_platforms": missing})
            certification = connection.execute("""INSERT INTO blueprint_certifications(version_id,policy_version,
                certified_at,certified_by) VALUES (?,?,?,?)""", (identifier, POLICY, utc_now(), operator)).lastrowid
            connection.executemany("INSERT INTO certification_evidence VALUES (?,?,?)",
                                   [(identifier, certification, value) for value in evidence.values()])
            return {"certification_id": certification, "evidence": evidence, "digest": package.digest}

    def lifecycle(self, action: str, key: str, version: str | None, operator: str) -> dict:
        """Activate, deactivate, revoke or delete under SQLite lifecycle constraints."""
        with self.database.connect(write=True) as connection:
            chosen = _find(connection, key, version)
            identifier = chosen["version_id"]
            if action == "activate":
                if chosen["policy_version"] != POLICY:
                    raise StudioError(3, "certification-required", "Certify this exact version before activating it.")
                _check_certificate(connection, chosen, _snapshot(connection, chosen))
                connection.execute("""INSERT INTO blueprint_active_versions VALUES (?,?,?,?,?) ON CONFLICT(blueprint_key)
                    DO UPDATE SET version_id=excluded.version_id,certification_id=excluded.certification_id,
                    activated_at=excluded.activated_at,activated_by=excluded.activated_by""",
                    (key, identifier, chosen["certification_id"], utc_now(), operator))
            elif action == "deactivate":
                connection.execute("DELETE FROM blueprint_active_versions WHERE blueprint_key=?", (key,))
            elif action in {"delete", "revoke"}:
                if chosen["active"]:
                    raise StudioError(4, "active-version", "Deactivate the version before deleting it or revoking certification.")
                connection.execute("DELETE FROM blueprint_certifications WHERE version_id=?", (identifier,))
                if action == "delete":
                    connection.execute("DELETE FROM blueprint_versions WHERE version_id=?", (identifier,))
                    connection.execute("""DELETE FROM blueprints WHERE blueprint_key=? AND NOT EXISTS
                        (SELECT 1 FROM blueprint_versions WHERE blueprint_key=?)""", (key, key))
            else:
                raise StudioError(2, "lifecycle-action", "Unknown lifecycle operation.")
            return {"action": action, "blueprint_id": key, "version": chosen["version"],
                    "digest": chosen["digest"], "operator": operator}
