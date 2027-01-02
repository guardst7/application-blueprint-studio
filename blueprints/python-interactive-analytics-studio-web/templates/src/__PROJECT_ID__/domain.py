"""Typed operations queries, results and portable repository contracts."""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from enum import StrEnum
from statistics import StatisticsError, correlation
from threading import Event
from typing import Protocol
from zoneinfo import ZoneInfo

ANCHOR = date(2025, 12, 31)
START = date(2025, 1, 1)
ZONE = ZoneInfo("America/Chicago")
CURRENCY = "USD"


def utc_bounds(start: date, end: date) -> tuple[datetime, datetime]:
    """Convert inclusive Chicago business dates into a half-open UTC interval."""
    return tuple(
        datetime.combine(day, time(), ZONE).astimezone(timezone.utc)
        for day in (start, end + timedelta(days=1))
    )


class Metric(StrEnum):
    OUTPUT = "Output"
    TARGET = "Target"
    VARIANCE = "Variance"
    DOWNTIME = "Downtime"
    COST = "Cost"
    UTILIZATION = "Utilization"


class Grain(StrEnum):
    DAY = "Day"
    WEEK = "Week"
    MONTH = "Month"

    def period(self, day: date) -> tuple[date, date]:
        if self is Grain.WEEK:
            start = day - timedelta(days=day.weekday())
            return start, start + timedelta(days=6)
        if self is Grain.MONTH:
            start = day.replace(day=1)
            end = (start + timedelta(days=32)).replace(day=1) - timedelta(days=1)
            return start, end
        return day, day


class Dimension(StrEnum):
    SITE = "Site"
    TYPE = "Asset type"
    ASSET = "Asset"
    CATEGORY = "Cost category"
    REASON = "Downtime reason"
    START = "From"
    END = "Through"
    WEEKDAY = "Weekday"
    HOUR = "Hour"
    LOWER = "Minimum output"
    UPPER = "Maximum output"
    LAST_BIN = "Inclusive upper bound"
    BELOW = "Above downtime threshold"
    X_MIN = "Minimum scatter availability"
    X_MAX = "Maximum scatter availability"
    Y_MIN = "Minimum scatter cost"
    Y_MAX = "Maximum scatter cost"


@dataclass(frozen=True)
class Selection:
    """AND-combined semantic keys with optional OR across exact asset/date pairs."""

    label: str
    keys: tuple[tuple[Dimension, str], ...] = ()
    records: tuple[tuple[str, date], ...] = ()


@dataclass(frozen=True)
class FilterState:
    start: date = START
    end: date = ANCHOR
    sites: tuple[str, ...] | None = None
    types: tuple[str, ...] | None = None
    search: str = ""
    utilization: tuple[int, int] = (0, 100)

    def __post_init__(self):
        low, high = self.utilization
        if not date(1900, 1, 1) <= self.start <= self.end <= date(2199, 12, 31):
            raise ValueError("Choose ordered dates between 1900 and 2199.")
        if (self.end - self.start).days > 3660:
            raise ValueError("Choose a date range of ten years or less.")
        if not 0 <= low <= high <= 100:
            raise ValueError("Utilization bounds must be ordered between 0 and 100%.")
        if len(self.search) > 80:
            raise ValueError("Asset search accepts up to 80 characters.")

    def prior(self) -> "FilterState":
        """Use the immediately preceding period of the same inclusive duration."""
        from dataclasses import replace
        shift = self.end - self.start + timedelta(days=1)
        earliest = date(1900, 1, 1)
        return replace(self, start=max(earliest, self.start - shift), end=max(earliest, self.end - shift))


class Sort(StrEnum):
    DATE = "Date"
    ASSET = "Asset"
    SITE = "Site"
    OUTPUT = "Output"
    UTILIZATION = "Utilization"


@dataclass(frozen=True)
class ViewState:
    metric: Metric = Metric.OUTPUT
    grain: Grain = Grain.MONTH
    group: Dimension = Dimension.SITE
    threshold: int = 45
    bins: int = 12
    top: int = 10
    sort: Sort = Sort.DATE
    descending: bool = True
    page: int = 0
    page_size: int = 25
    comparison: bool = True
    hourly_date: date | None = None

    def __post_init__(self):
        if not 0 <= self.threshold <= 180 or not 3 <= self.bins <= 30 or not 3 <= self.top <= 24:
            raise ValueError("Use a threshold of 0–180 min, 3–30 bins and Top N of 3–24.")
        if self.page < 0 or self.page_size not in (10, 25, 50, 100):
            raise ValueError("Choose a valid record page and page size.")
        if self.group not in (Dimension.SITE, Dimension.TYPE, Dimension.ASSET):
            raise ValueError("Grouping must be Site, Asset type or Asset.")


@dataclass(frozen=True)
class Query:
    filters: FilterState = FilterState()
    view: ViewState = ViewState()
    selection: Selection | None = None


@dataclass(frozen=True)
class Asset:
    code: str
    site: str
    kind: str
    commissioned: date


@dataclass(frozen=True)
class Day:
    asset: str
    day: date
    scheduled: int
    running: int
    output: int
    target: int
    source: str = "synthetic"

    @property
    def utilization(self) -> float | None:
        return 100 * self.running / self.scheduled if self.scheduled else None


@dataclass(frozen=True)
class Downtime:
    asset: str
    start: datetime
    day: date
    minutes: int
    reason: str

    @property
    def local(self) -> datetime:
        return self.start.astimezone(ZONE)


@dataclass(frozen=True)
class Cost:
    asset: str
    start: datetime
    day: date
    cents: int
    category: str
    currency: str = CURRENCY


@dataclass(frozen=True)
class Scope:
    assets: tuple[Asset, ...]
    days: tuple[Day, ...]
    downtime: tuple[Downtime, ...]
    costs: tuple[Cost, ...]


@dataclass(frozen=True)
class ImportIssue:
    row: int
    code: str
    message: str
    severity: str = "Error"


@dataclass(frozen=True)
class Batch:
    source: str
    digest: str
    count: int
    rows: tuple[Day, ...]
    issues: tuple[ImportIssue, ...]


@dataclass(frozen=True)
class ImportResult:
    accepted: int
    issues: tuple[ImportIssue, ...]


@dataclass(frozen=True)
class Audit:
    source: str
    status: str
    rows: int
    accepted: int
    issues: int
    at: str
    digest: str


@dataclass(frozen=True)
class Read:
    current: Scope
    prior: Scope
    assets: tuple[Asset, ...]
    audits: tuple[Audit, ...]
    issues: tuple[ImportIssue, ...]
    excluded: int


class AnalyticsRepository(Protocol):
    def read(self, query: Query, cancel: Event) -> Read: ...

    def import_days(self, batch: Batch, *, commit: bool) -> ImportResult: ...

    def undo_import(self) -> int: ...

    def reset_sample(self) -> None: ...


@dataclass(frozen=True)
class Totals:
    output: int | None
    target: int | None
    downtime: int | None
    cents: int | None
    utilization: float | None
    attainment: float | None
    variance: int | None
    cost_per_unit: Decimal | None


def totals(scope: Scope) -> Totals:
    """Compose separate facts without fan-out. USD is the only demo currency."""
    if any(cost.currency != CURRENCY for cost in scope.costs):
        raise ValueError("This application cannot combine currencies.")
    output = sum(row.output for row in scope.days) if scope.days else None
    target = sum(row.target for row in scope.days) if scope.days else None
    scheduled = sum(row.scheduled for row in scope.days)
    running = sum(row.running for row in scope.days)
    cents = sum(row.cents for row in scope.costs) if scope.costs or scope.days else None
    return Totals(
        output, target, sum(row.minutes for row in scope.downtime) if scope.downtime or scope.days else None,
        cents, 100 * running / scheduled if scheduled else None,
        100 * output / target if target else None,
        output - target if output is not None else None,
        Decimal(cents) / (100 * output) if output and cents is not None else None,
    )


def difference(current: float | None, prior: float | None) -> tuple[float | None, float | None]:
    if current is None or prior is None:
        return None, None
    delta = current - prior
    return delta, delta / abs(prior) * 100 if prior else None


def pearson(pairs: tuple[tuple[float, float], ...]) -> float | None:
    """Return Pearson's r, unavailable for small or constant samples."""
    if len(pairs) < 2:
        return None
    left, right = zip(*pairs, strict=True)
    try:
        return correlation(left, right)
    except StatisticsError:
        return None
