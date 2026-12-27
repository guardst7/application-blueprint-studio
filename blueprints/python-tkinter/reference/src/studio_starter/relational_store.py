"""SQLite storage for the optional Collections and Items example."""

from __future__ import annotations

import csv
from collections.abc import Iterable
from contextlib import contextmanager
from dataclasses import dataclass
import io
from pathlib import Path
import sqlite3
from typing import Iterator, Literal

from .store import DataError, open_database, publish_export, record_field_errors

Kind = Literal["collections", "items"]
IDENTITY = 0x52454C31


@dataclass(frozen=True)
class Entry:
    """A listed collection or item with its current archive and relationship state."""

    id: int
    name: str
    archived: bool
    collection_id: int | None = None
    collection_name: str = ""


def name_error(name: str) -> str | None:
    """Use the starter's validated title limits for relational names."""
    error = record_field_errors(name, "").get("title")
    return error.replace("title", "name") if error else None


class RelationalStore:
    """Store the optional example in its own versioned SQLite file."""

    def __init__(self, directory: Path) -> None:
        self.file = directory / "relationships.sqlite3"
        with self._write() as database:
            version = database.execute("PRAGMA user_version").fetchone()[0]
            identity = database.execute("PRAGMA application_id").fetchone()[0]
            if (identity, version) == (IDENTITY, 1):
                return
            if (identity, version) != (0, 0) or database.execute("SELECT 1 FROM sqlite_schema LIMIT 1").fetchone():
                raise DataError("Relationships database has an unsupported identity or schema.")
            database.execute("""CREATE TABLE collections(
                id INTEGER PRIMARY KEY, name TEXT NOT NULL CHECK(length(name) BETWEEN 1 AND 200),
                archived INTEGER NOT NULL DEFAULT 0 CHECK(archived IN (0, 1))) STRICT""")
            database.execute("""CREATE TABLE items(
                id INTEGER PRIMARY KEY, name TEXT NOT NULL CHECK(length(name) BETWEEN 1 AND 200),
                archived INTEGER NOT NULL DEFAULT 0 CHECK(archived IN (0, 1)),
                collection_id INTEGER NOT NULL REFERENCES collections(id) ON DELETE RESTRICT) STRICT""")
            database.execute("CREATE INDEX items_by_collection ON items(collection_id, archived)")
            database.execute(f"PRAGMA application_id={IDENTITY}")
            database.execute("PRAGMA user_version=1")

    @contextmanager
    def _write(self) -> Iterator[sqlite3.Connection]:
        # Acquire the write lock before checking archive and relationship rules.
        with open_database(self.file) as database:
            database.execute("BEGIN IMMEDIATE")
            yield database

    def entries(self, kind: Kind, *, archived: bool = False) -> list[Entry]:
        """List active or archived entries with joined collection names for items."""
        sql = {
            "collections": "SELECT id,name,archived FROM collections WHERE archived=? ORDER BY id",
            "items": """SELECT items.id,items.name,items.archived,collection_id,collections.name AS collection_name
                        FROM items JOIN collections ON collections.id=collection_id
                        WHERE items.archived=? ORDER BY items.id""",
        }[kind]
        with open_database(self.file) as database:
            return [Entry(**dict(row)) for row in database.execute(sql, (archived,))]

    @staticmethod
    def _require_active_collection(database: sqlite3.Connection, identifier: int | None) -> None:
        if not database.execute("SELECT 1 FROM collections WHERE id=? AND archived=0", (identifier,)).fetchone():
            raise DataError("Choose an active collection. Restore it first if it is archived.")

    def save(self, kind: Kind, name: str, *, identifier: int | None = None,
             collection_id: int | None = None) -> int:
        """Create or update an active entry and return its stable ID."""
        if error := name_error(name):
            raise DataError(error)
        name = name.strip()
        with self._write() as database:
            if kind == "items":
                self._require_active_collection(database, collection_id)
            if identifier is None:
                if kind == "items":
                    statement = database.execute("INSERT INTO items(name,collection_id) VALUES (?,?)", (name, collection_id))
                else:
                    statement = database.execute("INSERT INTO collections(name) VALUES (?)", (name,))
                return statement.lastrowid
            if kind == "items":
                changed = database.execute("UPDATE items SET name=?,collection_id=? WHERE id=? AND archived=0",
                                           (name, collection_id, identifier))
            else:
                changed = database.execute("UPDATE collections SET name=? WHERE id=? AND archived=0", (name, identifier))
            if not changed.rowcount:
                raise DataError("The entry is no longer active. Reopen the page to refresh it.")
            return identifier

    def set_archived(self, kind: Kind, identifier: int, archived: bool) -> None:
        """Archive or restore an entry without deleting it or breaking its relationship."""
        with self._write() as database:
            if kind == "collections" and archived and database.execute(
                "SELECT 1 FROM items WHERE collection_id=? AND archived=0", (identifier,),
            ).fetchone():
                raise DataError("Archive or move the collection's active items first.")
            if kind == "items" and not archived:
                item = database.execute("SELECT collection_id FROM items WHERE id=?", (identifier,)).fetchone()
                if item is not None:
                    self._require_active_collection(database, item["collection_id"])
            sql = {
                "collections": "UPDATE collections SET archived=? WHERE id=?",
                "items": "UPDATE items SET archived=? WHERE id=?",
            }[kind]
            if not database.execute(sql, (archived, identifier)).rowcount:
                raise DataError("The selected entry no longer exists.")


def export_csv(target: Path, headers: tuple[str, ...], rows: Iterable[tuple[str, ...]]) -> int:
    """Export displayed rows as UTF-8 CSV at a new path and return the row count."""
    def safe_cell(value: str) -> str:
        # Keep user-entered labels from being interpreted as spreadsheet formulas.
        if value.startswith(("\t", "\r", "\n")) or value.lstrip().startswith(("=", "+", "-", "@")):
            return "'" + value
        return value

    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(headers)
    count = 0
    for row in rows:
        writer.writerow(safe_cell(value) for value in row)
        count += 1
    publish_export(target, output.getvalue().encode("utf-8"))
    return count
