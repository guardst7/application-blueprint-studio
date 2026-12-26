"""Transactional starter records, preferences, migration and JSON interchange."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sqlite3
import tempfile
from uuid import uuid4

SCHEMA = 2
IDENTITY = 0x53544452
THEMES = ("system", "light", "dark")
MAX_IMPORT = 4 * 1024 * 1024
MAX_RECORDS = 10_000
RECORD_ID = re.compile(r"[0-9a-f]{32}\Z")


class DataError(ValueError):
    """An actionable error from user input, a file or the local database."""


def timestamp() -> str:
    """Return an ISO-8601 UTC timestamp for a saved record."""
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True, slots=True)
class Record:
    """A user record. Identity and creation date are preserved across updates."""

    id: str
    title: str
    notes: str
    created_at: str
    updated_at: str


def _record(raw: dict) -> Record:
    if not isinstance(raw, dict) or raw.keys() != {"id", "title", "notes", "created_at", "updated_at"}:
        raise DataError("A record must contain id, title, notes, created_at and updated_at.")
    record = Record(**raw)
    if (not isinstance(record.id, str) or not RECORD_ID.fullmatch(record.id)
            or not isinstance(record.title, str) or not 1 <= len(record.title.strip()) <= 200
            or not isinstance(record.notes, str) or len(record.notes) > 10_000):
        raise DataError("Use a title of 1–200 characters and notes of up to 10,000 characters.")
    try:
        for field in (record.title, record.notes):
            field.encode("utf-8")
            if "\0" in field:
                raise ValueError("NUL character")
        dates = [datetime.fromisoformat(item) for item in (record.created_at, record.updated_at)]
        if (any(date.utcoffset() is None or date.utcoffset().total_seconds() != 0 for date in dates)
                or dates[1] < dates[0]):
            raise ValueError("date order or zone")
    except (TypeError, ValueError) as exc:
        raise DataError("Records require valid UTF-8 text and ordered UTC timestamps.") from exc
    return record


def _pairs(pairs: list[tuple]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise DataError("Import contains a duplicate JSON field.")
        result[key] = value
    return result


def _nonfinite(_: str) -> None:
    raise DataError("Import contains a non-finite JSON number.")


class Store:
    """Own one app-local SQLite database and perform atomic record operations."""

    def __init__(self, directory: Path, *, theme: str, demo: bool) -> None:
        if sqlite3.sqlite_version_info < (3, 38) or theme not in THEMES:
            raise DataError("SQLite 3.38+ and a supported initial theme are required.")
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.file = directory / "records.sqlite3"
        with self.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            identity = connection.execute("PRAGMA application_id").fetchone()[0]
            fresh = version == 0 and identity == 0 and not connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' LIMIT 1").fetchone()
            if not fresh and (identity != IDENTITY or version not in (1, SCHEMA)):
                raise DataError("Records database belongs to another application or uses an unsupported schema.")
            if fresh:
                connection.execute("""CREATE TABLE records(id TEXT PRIMARY KEY, title TEXT NOT NULL,
                    notes TEXT NOT NULL, created_at TEXT NOT NULL) STRICT""")
                connection.execute("CREATE TABLE preferences(key TEXT PRIMARY KEY, value TEXT NOT NULL) STRICT")
                connection.execute(f"PRAGMA application_id={IDENTITY}")
                connection.execute("PRAGMA user_version=1")
                connection.execute("INSERT INTO preferences VALUES ('theme',?)", (theme,))
                version = 1
            if version == 1:
                connection.execute("ALTER TABLE records ADD COLUMN updated_at TEXT NOT NULL DEFAULT ''")
                connection.execute("UPDATE records SET updated_at=created_at")
                connection.execute("PRAGMA user_version=2")
            if fresh and demo:
                now = timestamp()
                self._insert(connection, Record(uuid4().hex, "Demo: first record", "Remove this sample when ready.", now, now))

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        """Open one connection and commit on normal exit or roll back on error."""
        try:
            with closing(sqlite3.connect(self.file, timeout=5)) as connection:
                connection.row_factory = sqlite3.Row
                connection.execute("PRAGMA foreign_keys=ON")
                with connection:
                    yield connection
        except sqlite3.DatabaseError as exc:
            raise DataError("Records database operation failed. Check access and available disk space.") from exc

    @staticmethod
    def _insert(connection: sqlite3.Connection, record: Record) -> None:
        connection.execute("INSERT INTO records(id,title,notes,created_at,updated_at) VALUES (:id,:title,:notes,:created_at,:updated_at)", asdict(record))

    def entries(self) -> list[Record]:
        """List records ordered by most recent change, with stable ID tie-breaking."""
        with self.connection() as connection:
            return [Record(**dict(row)) for row in connection.execute(
                "SELECT id,title,notes,created_at,updated_at FROM records ORDER BY updated_at DESC,id")]

    def get(self, identifier: str) -> Record:
        """Find one record by its stable identity."""
        with self.connection() as connection:
            row = connection.execute("SELECT id,title,notes,created_at,updated_at FROM records WHERE id=?", (identifier,)).fetchone()
            if row is None:
                raise DataError("The selected record no longer exists.")
            return Record(**dict(row))

    def create(self, title: str, notes: str) -> Record:
        """Validate and add a record with a new stable ID."""
        now = timestamp()
        record = _record(asdict(Record(uuid4().hex, title.strip(), notes, now, now)))
        with self.connection() as connection:
            self._insert(connection, record)
        return record

    def edit(self, identifier: str, title: str, notes: str) -> Record:
        """Update content and the change timestamp in a single write transaction."""
        with self.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute("SELECT created_at,updated_at FROM records WHERE id=?", (identifier,)).fetchone()
            if row is None:
                raise DataError("The selected record no longer exists.")
            now = max(datetime.fromisoformat(row["updated_at"]), datetime.now(timezone.utc)).isoformat()
            record = _record(asdict(Record(identifier, title.strip(), notes, row["created_at"], now)))
            connection.execute("UPDATE records SET title=?,notes=?,updated_at=? WHERE id=?", (record.title, record.notes, now, identifier))
        return record

    def remove(self, identifier: str) -> None:
        """Delete one explicitly selected record."""
        with self.connection() as connection:
            if not connection.execute("DELETE FROM records WHERE id=?", (identifier,)).rowcount:
                raise DataError("The selected record no longer exists.")

    def theme(self) -> str:
        """Read the persisted theme, falling back to the system preference."""
        with self.connection() as connection:
            row = connection.execute("SELECT value FROM preferences WHERE key='theme'").fetchone()
            return row[0] if row and row[0] in THEMES else "system"

    def set_theme(self, value: str) -> None:
        """Persist a validated theme selection."""
        if value not in THEMES:
            raise DataError("Choose System, Light or Dark.")
        with self.connection() as connection:
            connection.execute("INSERT INTO preferences VALUES ('theme',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (value,))

    def export_records(self, target: Path) -> int:
        """Publish a complete version-one JSON export at a previously unused path."""
        data = self.entries()
        raw = json.dumps({"format_version": 1, "records": [asdict(record) for record in data]},
                         ensure_ascii=False, indent=2).encode("utf-8") + b"\n"
        if len(raw) > MAX_IMPORT or len(data) > MAX_RECORDS:
            raise DataError("Records exceed the version-one export limit.")
        with tempfile.NamedTemporaryFile(dir=target.parent, prefix=".records-export-", delete=False) as stream:
            temp = Path(stream.name)
            try:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
                stream.close()
                os.link(temp, target)
            except FileExistsError as exc:
                raise DataError("Choose a new export path. A file already exists there.") from exc
            finally:
                stream.close()
                temp.unlink(missing_ok=True)
        return len(data)

    def import_records(self, source: Path) -> int:
        """Parse a bounded JSON batch and insert all entries or none if an ID collides."""
        with source.open("rb") as stream:
            raw = stream.read(MAX_IMPORT + 1)
        if len(raw) > MAX_IMPORT:
            raise DataError("Import files are limited to 4 MiB.")
        try:
            value = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs, parse_constant=_nonfinite)
        except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
            raise DataError("Choose a UTF-8 JSON file exported by this application.") from exc
        if (not isinstance(value, dict) or value.keys() != {"format_version", "records"}
                or type(value["format_version"]) is not int or value["format_version"] != 1
                or not isinstance(value["records"], list) or len(value["records"]) > MAX_RECORDS):
            raise DataError("Import requires a version-one record export with no more than 10,000 records.")
        entries = [_record(item) for item in value["records"]]
        ids = {record.id for record in entries}
        if len(ids) != len(entries):
            raise DataError("Import contains duplicate record IDs. No records were written.")
        with self.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            for record in entries:
                if connection.execute("SELECT 1 FROM records WHERE id=?", (record.id,)).fetchone():
                    raise DataError("A record ID already exists. No records were imported.")
                self._insert(connection, record)
        return len(entries)
