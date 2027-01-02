"""SQLite schema declarations and checked, numbered migrations."""

from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import sqlite3

from sqlalchemy import (
    CheckConstraint, Column, Date, ForeignKey, Index, Integer, MetaData, String,
    Table, func, select,
)
from sqlalchemy.schema import CreateIndex, CreateTable

metadata = MetaData()


def catalog(name):
    return Table(name, metadata, Column("code", String, primary_key=True), Column("name", String, nullable=False))


site = catalog("site")
asset_type = catalog("asset_type")
reason = catalog("downtime_reason")
category = catalog("cost_category")
asset = Table(
    "asset", metadata, Column("code", String, primary_key=True),
    Column("site", ForeignKey("site.code"), nullable=False),
    Column("kind", ForeignKey("asset_type.code"), nullable=False),
    Column("commissioned", Date, nullable=False),
)
audit = Table(
    "source_import", metadata, Column("id", Integer, primary_key=True),
    Column("source", String, nullable=False), Column("digest", String, nullable=False),
    Column("status", String, nullable=False), Column("rows", Integer, nullable=False),
    Column("accepted", Integer, nullable=False), Column("issues", Integer, nullable=False),
    Column("at", String, nullable=False),
)
issue = Table(
    "import_issue", metadata, Column("id", Integer, primary_key=True),
    Column("batch", ForeignKey("source_import.id"), nullable=False),
    Column("row", Integer, nullable=False), Column("code", String, nullable=False),
    Column("message", String, nullable=False), Column("severity", String, nullable=False),
)
daily = Table(
    "asset_day", metadata, Column("asset", ForeignKey("asset.code"), primary_key=True),
    Column("day", Date, primary_key=True), Column("scheduled", Integer, nullable=False),
    Column("running", Integer, nullable=False), Column("output", Integer, nullable=False),
    Column("target", Integer, nullable=False), Column("source", String, nullable=False),
    Column("batch", ForeignKey("source_import.id")),
    CheckConstraint("scheduled BETWEEN 0 AND 1440 AND running BETWEEN 0 AND scheduled"),
    CheckConstraint("output >= 0 AND target >= 0"),
)
event = Table(
    "downtime_event", metadata, Column("id", Integer, primary_key=True),
    Column("asset", ForeignKey("asset.code"), nullable=False),
    Column("start", String, nullable=False), Column("day", Date, nullable=False),
    Column("minutes", Integer, CheckConstraint("minutes > 0"), nullable=False),
    Column("reason", ForeignKey("downtime_reason.code"), nullable=False),
)
cost = Table(
    "cost_event", metadata, Column("id", Integer, primary_key=True),
    Column("asset", ForeignKey("asset.code"), nullable=False),
    Column("start", String, nullable=False), Column("day", Date, nullable=False),
    Column("cents", Integer, CheckConstraint("cents >= 0"), nullable=False),
    Column("category", ForeignKey("cost_category.code"), nullable=False),
    Column("currency", String, CheckConstraint("currency = 'USD'"), nullable=False),
)
ledger = Table(
    "schema_version", metadata, Column("version", Integer, primary_key=True),
    Column("applied", String, nullable=False), Column("checksum", String, nullable=False),
)
state = Table("dataset_state", metadata, Column("key", String, primary_key=True), Column("value", String))
MIGRATIONS = (
    tuple(CreateTable(table) for table in metadata.sorted_tables),
    tuple(CreateIndex(Index(f"idx_{table.name}_{column}", table.c[column], *(
        (table.c.asset,) if "asset" in table.c else ()
    ))) for table, column in ((daily, "day"), (event, "start"), (cost, "start"), (issue, "batch"))),
)


def stamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def online_backup(source: Path, destination: Path):
    """Create an exclusive online SQLite backup and check its page integrity."""
    with destination.open("xb"):
        pass
    try:
        from contextlib import closing
        with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as origin:
            with closing(sqlite3.connect(destination)) as target:
                origin.backup(target)
                if target.execute("PRAGMA quick_check").fetchone() != ("ok",):
                    raise RuntimeError("SQLite backup failed its integrity check.")
    except BaseException:
        destination.unlink(missing_ok=True)
        raise


def migrate(connection, path: Path, existing: bool):
    """Validate the complete ledger, back up existing old data and run pending DDL."""
    schemas = []
    for version, migration in enumerate(MIGRATIONS, 1):
        digest = sha256("\n".join(str(step.compile(dialect=connection.dialect)) for step in migration).encode()).hexdigest()
        schemas.append((version, migration, digest))
    has_ledger = connection.exec_driver_sql(
        "SELECT 1 FROM sqlite_schema WHERE type='table' AND name='schema_version'"
    ).first()
    applied = connection.execute(select(ledger.c.version, ledger.c.checksum).order_by(ledger.c.version)).all() if has_ledger else []
    if applied != [(version, digest) for version, _, digest in schemas[:len(applied)]]:
        raise RuntimeError("Database migration history does not match this release. Restore a compatible backup.")
    if existing and not applied:
        raise RuntimeError("The data file has no recognized schema. Restore a compatible backup.")
    if applied and len(applied) < len(schemas):
        from uuid import uuid4
        online_backup(path, path.with_name(f"operations-before-v{len(applied)+1}-{uuid4().hex[:8]}.db"))
    for version, migration, digest in schemas[len(applied):]:
        for statement in migration:
            connection.execute(statement)
        connection.execute(ledger.insert().values(version=version, checksum=digest, applied=stamp()))
