"""SQLAlchemy Core adapter with SQLite transactions, migrations and typed reads."""

from concurrent.futures import CancelledError
from contextlib import contextmanager
from dataclasses import asdict, replace
from datetime import date, datetime, timedelta
from pathlib import Path
import sqlite3
from threading import Event

from sqlalchemy import URL, create_engine, event, func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.pool import NullPool

from ..domain import (
    Asset, Audit, Batch, Cost, Day, Dimension, Downtime, ImportIssue,
    ImportResult, Query, Read, Scope, utc_bounds,
)
from . import schema as s
from .seed import seed, seed_facts

DAY_COLUMNS = tuple(column for column in s.daily.c if column.name != "batch")
EVENT_COLUMNS = tuple(column for column in s.event.c if column.name != "id")
COST_COLUMNS = tuple(column for column in s.cost.c if column.name != "id")


def read_rows(connection, statement, model, cancel, transform=None):
    """Poll between bounded batches. SQLite independently interrupts long execution."""
    result = connection.execute(statement).mappings()
    output = []
    for batch in result.partitions(512):
        if cancel.is_set():
            raise CancelledError()
        output.extend(model(**(transform(dict(row)) if transform else row)) for row in batch)
    return tuple(output)


def parse_timestamp(row):
    row["start"] = datetime.fromisoformat(row["start"])
    return row


class SQLiteRepository:
    def __init__(self, data_dir: Path, *, seed_years: int = 1, database: Path | None = None):
        if sqlite3.sqlite_version_info < (3, 38):
            raise RuntimeError("Install Python with SQLite 3.38 or newer.")
        self.folder = data_dir
        self.folder.mkdir(parents=True, exist_ok=True)
        self.path = database or data_dir / "operations.db"
        self.marker = self.path.with_suffix(".initialized")
        self.seed_years = seed_years
        self.engine = create_engine(URL.create("sqlite", database=str(self.path)), poolclass=NullPool)

        @event.listens_for(self.engine, "connect")
        def configure(connection, _):
            connection.isolation_level = None
            connection.execute("PRAGMA foreign_keys=ON")
            connection.execute("PRAGMA busy_timeout=5000")

    @contextmanager
    def transaction(self, *, write=False, cancel=None):
        """Isolate a read snapshot or serialize a write with BEGIN IMMEDIATE."""
        with self.engine.connect() as connection:
            if cancel is not None:
                connection.connection.driver_connection.set_progress_handler(cancel.is_set, 1000)
            try:
                connection.exec_driver_sql("BEGIN IMMEDIATE" if write else "BEGIN")
                yield connection
                connection.commit()
            except BaseException:
                if cancel is not None:
                    connection.connection.driver_connection.set_progress_handler(None, 0)
                connection.rollback()
                if cancel is not None and cancel.is_set():
                    raise CancelledError() from None
                raise

    def initialize(self):
        """Initialize only an empty project store and refuse to silently replace lost data."""
        existing = self.path.is_file() and self.path.stat().st_size > 0
        if not existing and self.marker.exists():
            raise RuntimeError(f"Operations database is missing. Restore a backup in {self.folder}.")
        try:
            with self.engine.connect() as connection:
                connection.exec_driver_sql("PRAGMA journal_mode=WAL")
            with self.transaction(write=True) as connection:
                check = connection.exec_driver_sql("PRAGMA quick_check").scalar()
                if check != "ok":
                    raise RuntimeError("SQLite integrity check failed.")
                s.migrate(connection, self.path, existing)
                if not connection.execute(select(s.state.c.value).where(s.state.c.key == "generator")).scalar():
                    seed(connection, years=self.seed_years)
            self.marker.touch(exist_ok=True)
        except (SQLAlchemyError, sqlite3.Error) as error:
            raise RuntimeError(f"Cannot open the operations database in {self.folder}. See docs/MIGRATIONS.md.") from error

    def read(self, query: Query, cancel: Event) -> Read:
        with self.transaction(cancel=cancel) as connection:
            all_assets = read_rows(connection, select(s.asset).order_by(s.asset.c.code), Asset, cancel)
            current, excluded = self._scope(connection, query, cancel)
            # Selected dates/pairs describe the current period. Retain compatible
            # dimensions for the comparison but shift relative dates by its span.
            prior = query.filters.prior()
            shift = query.filters.start - prior.start
            selection = query.selection
            if selection:
                keys = tuple(
                    (key, (date.fromisoformat(value) - shift).isoformat()) if key in (Dimension.START, Dimension.END)
                    else (key, value) for key, value in selection.keys
                )
                selection = replace(selection, keys=keys, records=tuple(
                    (code, day - shift) for code, day in selection.records
                ))
            hourly = query.view.hourly_date
            previous, _ = self._scope(connection, Query(
                prior, replace(query.view, hourly_date=hourly - shift if hourly else None), selection
            ), cancel)
            audits = read_rows(connection, select(
                *(col for col in s.audit.c if col.name != "id")
            ).order_by(s.audit.c.id.desc()).limit(30), Audit, cancel)
            issues = read_rows(connection, select(
                s.issue.c.row, s.issue.c.code, s.issue.c.message, s.issue.c.severity
            ).order_by(s.issue.c.id.desc()).limit(100), ImportIssue, cancel)
            return Read(current, previous, all_assets, audits, issues, excluded)

    def _scope(self, connection, query: Query, cancel: Event):
        filters = query.filters
        keys = dict(query.selection.keys) if query.selection else {}
        pairs = frozenset(query.selection.records) if query.selection else frozenset()
        allowed = select(s.asset).order_by(s.asset.c.code)
        for column, values, dimension in (
            (s.asset.c.site, filters.sites, Dimension.SITE),
            (s.asset.c.kind, filters.types, Dimension.TYPE),
            (s.asset.c.code, None, Dimension.ASSET),
        ):
            if values is not None:
                allowed = allowed.where(column.in_(values))
            if dimension in keys:
                allowed = allowed.where(column == keys[dimension])
        if filters.search:
            allowed = allowed.where(func.lower(s.asset.c.code).contains(filters.search.lower(), autoescape=True))
        assets = read_rows(connection, allowed, Asset, cancel)
        start = max(filters.start, date.fromisoformat(keys.get(Dimension.START, filters.start.isoformat())))
        end = min(filters.end, date.fromisoformat(keys.get(Dimension.END, filters.end.isoformat())))
        if query.view.hourly_date:
            start, end = max(start, query.view.hourly_date), min(end, query.view.hourly_date)
        if not assets or start > end:
            return Scope(assets, (), (), ()), 0
        codes = tuple(row.code for row in assets)
        lo, hi = utc_bounds(start, end)
        days = read_rows(connection, select(*DAY_COLUMNS).where(
            s.daily.c.day.between(start, end), s.daily.c.asset.in_(codes)
        ).order_by(s.daily.c.day, s.daily.c.asset), Day, cancel)
        events = select(*EVENT_COLUMNS).where(
            s.event.c.start >= lo.isoformat(), s.event.c.start < hi.isoformat(), s.event.c.asset.in_(codes)
        )
        costs = select(*COST_COLUMNS).where(
            s.cost.c.start >= lo.isoformat(), s.cost.c.start < hi.isoformat(), s.cost.c.asset.in_(codes)
        )
        count = len(days)
        downtime = read_rows(connection, events.order_by(s.event.c.start, s.event.c.id), Downtime, cancel, parse_timestamp)
        spending = read_rows(connection, costs.order_by(s.cost.c.start, s.cost.c.id), Cost, cancel, parse_timestamp)
        return self._restrict(query, keys, pairs, Scope(assets, days, downtime, spending), count)

    @staticmethod
    def _restrict(query, keys, pairs, scope, count):
        days, downtime, spending = scope.days, scope.downtime, scope.costs
        keep = None
        low, high = query.filters.utilization
        if (low, high) != (0, 100):
            keep = {(row.asset, row.day) for row in days if row.utilization is not None and low <= row.utilization <= high}
        if Dimension.LOWER in keys:
            minimum, maximum = float(keys[Dimension.LOWER]), float(keys[Dimension.UPPER])
            inclusive = keys.get(Dimension.LAST_BIN) == "yes"
            selected = {(row.asset, row.day) for row in days
                        if minimum <= row.output and (row.output <= maximum if inclusive else row.output < maximum)}
            keep = selected if keep is None else keep & selected
        if Dimension.X_MIN in keys:
            x_min, x_max, y_min, y_max = (float(keys[bound]) for bound in (
                Dimension.X_MIN, Dimension.X_MAX, Dimension.Y_MIN, Dimension.Y_MAX))
            costs = {}
            for item in spending:
                key = item.asset, item.day
                costs[key] = costs.get(key, 0) + item.cents
            selected = {(row.asset, row.day) for row in days if row.utilization is not None
                        and x_min <= row.utilization <= x_max
                        and y_min <= costs.get((row.asset, row.day), 0) / 100 <= y_max}
            keep = selected if keep is None else keep & selected
        if pairs:
            keep = pairs if keep is None else keep & pairs
        event_filter = {Dimension.REASON, Dimension.WEEKDAY, Dimension.HOUR} & keys.keys()
        if event_filter:
            downtime = tuple(
                item for item in downtime
                if (Dimension.REASON not in keys or item.reason == keys[Dimension.REASON])
                and (Dimension.WEEKDAY not in keys or item.local.weekday() == int(keys[Dimension.WEEKDAY]))
                and (Dimension.HOUR not in keys or item.local.hour == int(keys[Dimension.HOUR]))
            )
            selected = {(item.asset, item.day) for item in downtime}
            keep = selected if keep is None else keep & selected
        if Dimension.CATEGORY in keys:
            spending = tuple(item for item in spending if item.category == keys[Dimension.CATEGORY])
            selected = {(item.asset, item.day) for item in spending}
            keep = selected if keep is None else keep & selected
        if Dimension.BELOW in keys:
            by_asset = {}
            for item in downtime:
                by_asset[item.asset] = by_asset.get(item.asset, 0) + item.minutes
            selected = {(row.asset, row.day) for row in days if by_asset.get(row.asset, 0) > query.view.threshold}
            keep = selected if keep is None else keep & selected
        if keep is not None:
            days = tuple(item for item in days if (item.asset, item.day) in keep)
            spending = tuple(item for item in spending if (item.asset, item.day) in keep)
            downtime = tuple(item for item in downtime if (item.asset, item.day) in keep)
        return Scope(scope.assets, days, downtime, spending), count - len(days)

    def import_days(self, batch: Batch, *, commit: bool) -> ImportResult:
        with self.transaction(write=commit) as connection:
            assets = {row.code: row.commissioned for row in connection.execute(select(s.asset))}
            issues = list(batch.issues)
            if batch.rows:
                lo, hi = min(row.day for row in batch.rows), max(row.day for row in batch.rows)
                occupied = set(connection.execute(select(s.daily.c.asset, s.daily.c.day).where(s.daily.c.day.between(lo, hi))))
                for row in batch.rows:
                    label = f"{row.asset} on {row.day}"
                    if row.asset not in assets or row.day < assets[row.asset]:
                        issues.append(ImportIssue(0, "invalid-asset", f"Unknown or not commissioned yet: {label}."))
                    elif (row.asset, row.day) in occupied:
                        issues.append(ImportIssue(0, "occupied-key", f"An observation exists for {label}."))
            result = ImportResult(0 if issues else len(batch.rows), tuple(issues))
            if commit:
                batch_id = connection.execute(s.audit.insert().values(
                    source=batch.source, digest=batch.digest, status="Rejected" if issues else "Imported",
                    rows=batch.count, accepted=result.accepted, issues=len(issues), at=s.stamp()
                )).inserted_primary_key[0]
                if issues:
                    connection.execute(s.issue.insert(), [dict(asdict(issue), batch=batch_id) for issue in issues])
                else:
                    connection.execute(s.daily.insert(), [dict(asdict(row), batch=batch_id) for row in batch.rows])
            return result

    def undo_import(self) -> int:
        with self.transaction(write=True) as connection:
            batch = connection.execute(select(func.max(s.audit.c.id)).where(s.audit.c.status == "Imported")).scalar()
            if batch is None:
                return 0
            removed = connection.execute(s.daily.delete().where(s.daily.c.batch == batch)).rowcount
            connection.execute(s.audit.update().where(s.audit.c.id == batch).values(status="Reversed"))
            return removed

    def reset_sample(self):
        with self.transaction(write=True) as connection:
            imported = set(connection.execute(select(s.daily.c.asset, s.daily.c.day).where(s.daily.c.source != "synthetic")))
            # Only regenerate demo rows in their reserved reporting period. If an
            # import filled a seed gap it is preserved by the generator's omission rule.
            connection.execute(s.daily.delete().where(s.daily.c.source == "synthetic"))
            connection.execute(s.event.delete())
            connection.execute(s.cost.delete())
            assets = [dict(row) for row in connection.execute(select(s.asset).order_by(s.asset.c.code)).mappings()]
            from .seed import SITES
            assets.sort(key=lambda row: (SITES.index(row["site"]), row["code"]))
            seed_facts(connection, assets, years=self.seed_years, occupied=imported)
