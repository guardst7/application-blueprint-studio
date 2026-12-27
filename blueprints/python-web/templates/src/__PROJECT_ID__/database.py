"""Connection lifetime and numbered, transactional SQLite migrations."""

from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path
from secrets import token_hex
import sqlite3

IDENTITY = 0x50595745
MIGRATIONS = Path(__file__).with_name("migrations")


class DatabaseError(RuntimeError):
    """An actionable database initialization or migration failure."""


@contextmanager
def connect(path: Path, *, write: bool = False, create: bool = False) -> Iterator[sqlite3.Connection]:
    """Open a private connection. Commit writes on success and roll them back on error."""
    mode = "rwc" if create else "rw" if write else "ro"
    with closing(sqlite3.connect(f"{path.as_uri()}?mode={mode}", uri=True, timeout=5)) as connection:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        with connection:
            if write:
                connection.execute("BEGIN IMMEDIATE")
            yield connection


def statements(source: str) -> Iterator[str]:
    """Read complete statements without using executescript, which can commit pending work."""
    pending = ""
    for line in source.splitlines(keepends=True):
        pending += line
        if sqlite3.complete_statement(pending):
            yield pending
            pending = ""
    if pending.strip():
        raise DatabaseError("Incomplete SQL in a migration. End each statement with a semicolon.")


def initialize(path: Path, migrations: Path = MIGRATIONS) -> str:
    """Upgrade a local database atomically and return its persistent session signing key."""
    if sqlite3.sqlite_version_info < (3, 38):
        raise DatabaseError("SQLite 3.38 or later is required.")
    step = "opening the database"
    try:
        scripts = sorted(migrations.glob("*.sql"))
        if not scripts or any(not script.name.startswith(f"{index:03}_") for index, script in enumerate(scripts, 1)):
            raise DatabaseError("Expected contiguous migration numbers starting at 001.")
        path.parent.mkdir(parents=True, exist_ok=True)
        with connect(path, write=True, create=True) as db:
            identity = db.execute("PRAGMA application_id").fetchone()[0]
            version = db.execute("PRAGMA user_version").fetchone()[0]
            empty = not db.execute("SELECT 1 FROM sqlite_schema LIMIT 1").fetchone()
            if not ((identity, version) == (0, 0) and empty or identity == IDENTITY and 1 <= version <= len(scripts)):
                raise DatabaseError("Database identity or version is unsupported. Select the correct data directory.")
            for number, script in enumerate(scripts[version:], version + 1):
                step = f"applying migration {script.name}"
                for statement in statements(script.read_text(encoding="utf-8")):
                    db.execute(statement)
                db.execute(f"PRAGMA application_id={IDENTITY}")
                db.execute(f"PRAGMA user_version={number}")
            step = "reading the application session key"
            secret = db.execute("SELECT value FROM application_settings WHERE key='session_key'").fetchone()
            if secret is None:
                key = token_hex(32)
                db.execute("INSERT INTO application_settings VALUES ('session_key', ?)", (key,))
                return key
            return secret["value"]
    except (OSError, sqlite3.Error) as error:
        raise DatabaseError(f"Database failed while {step}. Check the file, permissions, and available space.") from error
