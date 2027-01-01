"""Analytics snapshots, domain-safe CSV interchange and background dispatch."""

import csv
from concurrent.futures import CancelledError, ThreadPoolExecutor
from dataclasses import dataclass, replace
from datetime import date
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
from queue import SimpleQueue
from threading import Event
from typing import Callable

from .domain import (
    AnalyticsRepository, Batch, Day, Dimension, ImportIssue, Query, Read,
    Scope, Selection, Sort, Totals, totals,
)

CSV_FIELDS = ("asset_code", "business_date", "scheduled_min", "running_min", "output_units", "planned_units")


@dataclass(frozen=True)
class Record:
    asset: str
    site: str
    kind: str
    day: date
    scheduled: int
    running: int
    output: int
    target: int
    utilization: float | None
    downtime: int
    cents: int
    source: str

    @property
    def key(self) -> tuple[str, date]:
        return self.asset, self.day


@dataclass(frozen=True)
class Snapshot:
    query: Query
    data: Read
    summary: Totals
    prior: Totals
    records: tuple[Record, ...]
    page: tuple[Record, ...]
    page_index: int
    page_count: int
    expected: int | None
    missing_examples: tuple[tuple[str, date], ...]
    excluded: int


def record_rows(scope: Scope) -> tuple[Record, ...]:
    """Return one row per observed asset-day with separately aggregated events."""
    assets = {asset.code: asset for asset in scope.assets}
    downtime, costs, _ = detail_index(scope)
    return tuple(
        Record(row.asset, assets[row.asset].site, assets[row.asset].kind, row.day,
               row.scheduled, row.running, row.output, row.target, row.utilization,
               sum(event.minutes for event in downtime.get((row.asset, row.day), ())),
               sum(event.cents for event in costs.get((row.asset, row.day), ())), row.source)
        for row in scope.days
    )


def detail_index(scope: Scope):
    """Index both fact streams without joining them. Unobserved daily facts can still have events."""
    downtime, costs = {}, {}
    for event in scope.downtime:
        downtime.setdefault((event.asset, event.day), []).append(event)
    for event in scope.costs:
        costs.setdefault((event.asset, event.day), []).append(event)
    return downtime, costs, {asset.code: asset for asset in scope.assets}


def coverage(query: Query, data: Read, cancel: Event):
    if query.filters.utilization != (0, 100):
        return None, ()
    if query.selection and (query.selection.records or any(
        key not in (Dimension.SITE, Dimension.TYPE, Dimension.ASSET, Dimension.START, Dimension.END)
        for key, _ in query.selection.keys
    )):
        return None, ()
    from datetime import timedelta
    keys = dict(query.selection.keys) if query.selection else {}
    start = max(query.filters.start, date.fromisoformat(keys.get(Dimension.START, query.filters.start.isoformat())))
    end = min(query.filters.end, date.fromisoformat(keys.get(Dimension.END, query.filters.end.isoformat())))
    if query.view.hourly_date:
        start, end = max(start, query.view.hourly_date), min(end, query.view.hourly_date)
    present = {(row.asset, row.day) for row in data.current.days}
    expected, missing = 0, []
    for asset in data.current.assets:
        if cancel.is_set():
            raise CancelledError()
        first = max(start, asset.commissioned)
        count = max(0, (end - first).days + 1)
        expected += count
        if len(missing) < 12:
            for offset in range(count):
                key = asset.code, first + timedelta(days=offset)
                if key not in present:
                    missing.append(key)
                    if len(missing) == 12:
                        break
    return expected, tuple(missing)


class AnalyticsService:
    def __init__(self, repository: AnalyticsRepository):
        self.repository = repository

    def snapshot(self, query: Query, cancel: Event) -> Snapshot:
        data = self.repository.read(query, cancel)
        records = record_rows(data.current)
        fields = {Sort.DATE: "day", Sort.ASSET: "asset", Sort.SITE: "site",
                  Sort.OUTPUT: "output", Sort.UTILIZATION: "utilization"}
        field = fields[query.view.sort]
        present = sorted(records, key=lambda row: row.key)
        known = [row for row in present if getattr(row, field) is not None]
        records = tuple(sorted(known, key=lambda row: getattr(row, field), reverse=query.view.descending))
        records += tuple(row for row in present if getattr(row, field) is None)
        size = query.view.page_size
        pages = max(1, (len(records) + size - 1) // size)
        index = min(query.view.page, pages - 1)
        expected, missing = coverage(query, data, cancel)
        return Snapshot(query, data, totals(data.current), totals(data.prior), records,
                        records[index * size:(index + 1) * size], index, pages,
                        expected, missing, max(0, data.excluded))


def preview_csv(path: Path) -> Batch:
    """Read up to 4 MiB of UTF-8 CSV and report row-level validation errors."""
    with path.open("rb") as stream:
        raw = stream.read(4_194_305)
    digest = sha256(raw).hexdigest()
    rows, issues, keys = [], [], set()
    count = 0
    try:
        if len(raw) > 4_194_304:
            raise ValueError("The CSV exceeds the 4 MiB limit.")
        reader = csv.reader(StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
        if tuple(next(reader, ())) != CSV_FIELDS:
            raise ValueError("Use the header from examples/daily-import.csv.")
        for count, fields in enumerate(reader, 1):
            try:
                code, raw_date, *numbers = fields
                day = date.fromisoformat(raw_date)
                if day.isoformat() != raw_date or not 2015 <= day.year <= 2199:
                    raise ValueError()
                scheduled, running, actual, target = map(int, numbers)
                if not 0 <= running <= scheduled <= 1440 or not 0 <= min(actual, target) <= max(actual, target) <= 1_000_000:
                    raise ValueError()
                if not code or len(code) > 32 or not code.isascii() or not code.replace("-", "").isalnum():
                    raise ValueError()
            except ValueError:
                issues.append(ImportIssue(reader.line_num, "invalid-value", "Check asset code, ISO date, minutes and output units."))
                continue
            if (code, day) in keys:
                issues.append(ImportIssue(reader.line_num, "duplicate-row", "Duplicate asset and business date in this file."))
                continue
            keys.add((code, day))
            rows.append(Day(code, day, scheduled, running, actual, target, "csv"))
        if not count:
            raise ValueError("Include at least one observation.")
    except (ValueError, csv.Error) as error:
        message = str(error) if type(error) is ValueError else "Use well-formed UTF-8 CSV."
        issues.append(ImportIssue(1, "invalid-file", message))
    return Batch(path.name[:120], digest, count, tuple(rows), tuple(issues))


def safe_cell(value):
    """Guard spreadsheet formula prefixes in text, including after whitespace."""
    if isinstance(value, str) and (value.startswith(("\t", "\r", "\n")) or value.lstrip().startswith(("=", "+", "-", "@"))):
        return "'" + value
    return value


def export_csv(path: Path, snapshot: Snapshot, aggregate: bool, groups=()) -> Path:
    """Write captured filtered values and a JSON context sidecar exclusively."""
    from dataclasses import asdict, fields
    sidecar = path.with_suffix(path.suffix + ".json")
    created = []
    try:
        with sidecar.open("x", encoding="utf-8") as stream:
            created.append(sidecar)
            json.dump({
                "query": asdict(snapshot.query), "timezone": "America/Chicago",
                "currency": "USD", "scope": "aggregate" if aggregate else "all filtered records",
                "snapshot_count": len(snapshot.records),
            }, stream, indent=2, default=str)
        with path.open("x", encoding="utf-8", newline="") as stream:
            created.append(path)
            writer = csv.writer(stream)
            if aggregate:
                writer.writerow(("group_code", "output_units", "planned_units", "downtime_min",
                                 "cost_cents", "utilization_percent", "attainment_percent", "variance_units",
                                 "cost_per_unit_usd"))
                rows = ((key, *asdict(value).values()) for key, value in groups)
            else:
                writer.writerow(("asset_code", "site_code", "asset_type", "business_date", "scheduled_min",
                                 "running_min", "output_units", "planned_units", "utilization_percent",
                                 "downtime_min", "cost_cents", "source"))
                rows = (tuple(getattr(record, f.name) for f in fields(Record)) for record in snapshot.records)
            writer.writerows(tuple(safe_cell(value) for value in row) for row in rows)
    except BaseException:
        for created_path in created:
            created_path.unlink(missing_ok=True)
        raise
    return sidecar


class QueryWorker:
    """Single worker with one queued revision. Consumers poll results on their UI thread."""

    def __init__(self):
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="analytics")
        self.results = SimpleQueue()
        self.revision = 0
        self.cancel = Event()
        self.future = None

    def invalidate(self) -> int:
        self.revision += 1
        self.cancel.set()
        if self.future:
            self.future.cancel()
        return self.revision

    def submit(self, task: Callable):
        self.invalidate()
        self.cancel = Event()
        revision, cancel = self.revision, self.cancel

        def run():
            try:
                result = task(cancel)
                if not cancel.is_set():
                    self.results.put((revision, result, None))
            except CancelledError:
                pass
            except Exception as error:
                self.results.put((revision, None, error))

        self.future = self.pool.submit(run)

    def receive(self):
        while not self.results.empty():
            revision, result, error = self.results.get_nowait()
            if revision == self.revision:
                return result, error
        return None

    def close(self):
        self.invalidate()
        self.pool.shutdown(wait=True, cancel_futures=True)
