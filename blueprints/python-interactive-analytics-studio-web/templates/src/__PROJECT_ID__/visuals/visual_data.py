"""Immutable, domain-independent input types for the reusable visual library."""

from dataclasses import dataclass
from enum import StrEnum


class Kind(StrEnum):
    KPI = "KPI card"
    SPARK = "Sparkline"
    LINE = "Line chart"
    MULTI = "Multi-series line"
    AREA = "Area chart"
    STACK_AREA = "Stacked area"
    VERTICAL = "Vertical bar"
    GROUPED = "Grouped bar"
    STACK_BAR = "Stacked bar"
    SHARE_BAR = "100% stacked bar"
    HORIZONTAL = "Horizontal bar"
    DONUT = "Pie / donut"
    SCATTER = "Scatter"
    HISTOGRAM = "Histogram"
    BOX = "Box plot"
    HEAT = "Heatmap"
    WATERFALL = "Waterfall"
    TREE = "Treemap"
    RADIAL = "Radial gauge"
    BULLET = "Bullet gauge"
    PROGRESS = "Progress bar"
    STATUS = "Status indicator"
    RECORDS = "Data table"
    SUMMARY = "Summary / pivot table"


@dataclass(frozen=True)
class Datum:
    label: str
    value: float | None
    key: object = None
    x: float | None = None


@dataclass(frozen=True)
class Series:
    name: str
    points: tuple[Datum, ...]


@dataclass(frozen=True)
class Plot:
    kind: Kind
    title: str
    unit: str
    series: tuple[Series, ...]
    x_label: str = ""
    baseline: float | None = None
    note: str = ""
    bounds: tuple[float, float] = (0, 100)
    ranges: tuple[float, ...] = ()
    pie: bool = False
    selected: object = None


@dataclass(frozen=True)
class Table:
    title: str
    columns: tuple[str, ...]
    rows: tuple[tuple[object, ...], ...]
    keys: tuple[object, ...] = ()
    note: str = ""
