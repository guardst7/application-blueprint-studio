"""Parameterized record persistence. Each operation owns its SQLite connection."""

from datetime import datetime, timezone
from pathlib import Path

from .database import connect
from .domain import MissingRecord, Record


class Records:
    def __init__(self, database: Path) -> None:
        self.database = database

    def list(self) -> list[Record]:
        """Return records in last-edited order with stable tie-breaking."""
        with connect(self.database) as db:
            return [Record(**dict(row)) for row in db.execute(
                "SELECT id, title, notes, updated_at FROM records ORDER BY updated_at DESC, id DESC")]

    def get(self, identifier: int) -> Record:
        """Return a record or raise MissingRecord."""
        with connect(self.database) as db:
            row = db.execute("SELECT id, title, notes, updated_at FROM records WHERE id=?", (identifier,)).fetchone()
        if row is None:
            raise MissingRecord
        return Record(**dict(row))

    def save(self, title: str, notes: str, identifier: int | None) -> int:
        """Create or edit a validated record in one transaction and return its ID."""
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with connect(self.database, write=True) as db:
            if identifier is None:
                return db.execute("INSERT INTO records(title,notes,created_at,updated_at) VALUES (?,?,?,?)",
                                  (title, notes, now, now)).lastrowid
            result = db.execute("UPDATE records SET title=?,notes=?,updated_at=? WHERE id=?", (title, notes, now, identifier))
            if not result.rowcount:
                raise MissingRecord
            return identifier

    def delete(self, identifier: int) -> None:
        """Delete a record by ID in one transaction."""
        with connect(self.database, write=True) as db:
            if not db.execute("DELETE FROM records WHERE id=?", (identifier,)).rowcount:
                raise MissingRecord
