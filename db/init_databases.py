#!/usr/bin/env python3
"""Create empty, versioned ABS databases from checked-in SQL scripts.

This design-time utility never overwrites existing files. It is not the full
application migration runner. Runtime implementation must check database
identity, migrations and backups before migrating an existing installation.
"""
from __future__ import annotations
import argparse
from contextlib import closing
from datetime import datetime, timezone
import hashlib
from pathlib import Path
import sqlite3
import tempfile
import os

BASE = Path(__file__).resolve().parent
DATABASES = {"application": 0x41425341, "blueprints": 0x41425342}


def initialize(destination: Path, database: str) -> Path:
    """Build and check a v1 database, then publish without overwriting a file."""
    if database not in DATABASES:
        raise ValueError(database)
    destination.mkdir(parents=True, exist_ok=True)
    target = destination / f"{database}.db"
    if target.exists():
        raise FileExistsError(target)
    sql_path = BASE / "migrations" / database / "0001_initial.sql"
    raw = sql_path.read_bytes()
    fd, temp_name = tempfile.mkstemp(prefix=f".{database}-", suffix=".db", dir=destination)
    os.close(fd)
    temp = Path(temp_name)
    try:
        with closing(sqlite3.connect(temp)) as con:
            con.execute("PRAGMA foreign_keys=ON")
            con.execute("PRAGMA journal_mode=DELETE")
            con.executescript("BEGIN IMMEDIATE;\n" + raw.decode("utf-8"))
            con.execute("INSERT INTO schema_migrations VALUES (?,?,?,?)",
                        (1, "0001_initial", datetime.now(timezone.utc).isoformat(),
                         hashlib.sha256(raw).hexdigest()))
            con.execute(f"PRAGMA application_id={DATABASES[database]}")
            con.execute("PRAGMA user_version=1")
            con.commit()
            if con.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise RuntimeError("database integrity check failed")
            if con.execute("PRAGMA foreign_key_check").fetchall():
                raise RuntimeError("database foreign key check failed")
        # A hard link is an atomic no-clobber publication of a closed, complete file.
        # If unsupported by the chosen filesystem, fail rather than overwrite.
        os.link(temp, target)
        return target
    finally:
        temp.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=BASE)
    parser.add_argument("--database", choices=["application", "blueprints", "both"], default="both")
    args = parser.parse_args()
    if sqlite3.sqlite_version_info < (3, 38, 0):
        parser.error("SQLite 3.38+ required")
    names = DATABASES if args.database == "both" else [args.database]
    # Check all targets before starting to avoid routine partial generation.
    for name in names:
        if (args.output / f"{name}.db").exists():
            parser.error(f"refusing to overwrite {name}.db")
    for name in names:
        print(initialize(args.output, name))


if __name__ == "__main__":
    main()
