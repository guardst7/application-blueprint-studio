"""Map bounded, shareable HTTP parameters to the analytics query contract."""

from datetime import date, timedelta
import json
import math
import re

from werkzeug.datastructures import MultiDict

from .domain import ANCHOR, START, Dimension as D, FilterState, Grain, Metric, Query, Selection, Sort, ViewState

GROUPS = (D.SITE, D.TYPE, D.ASSET)
MODES = ("Measure", "Actual", "Target", "Variance")
CODE = re.compile(r"[A-Za-z0-9-]{1,32}")
DATES = (D.START, D.END)
RECT = (D.X_MIN, D.X_MAX, D.Y_MIN, D.Y_MAX)
PARAMS = ("start", "end", "site", "type", "search", "low", "high", "metric", "grain", "group",
          "threshold", "bins", "top", "sort", "order", "size", "p", "comparison", "hourly",
          "pick", "component", "mode")


def business_date(value: str) -> date:
    """Parse an ISO date within the domain's reporting bounds."""
    day = date.fromisoformat(value)
    if day.isoformat() != value or not date(1900, 1, 1) <= day <= date(2199, 12, 31):
        raise ValueError("Use dates from 1900 through 2199.")
    return day


def _read_pick(raw: str) -> Selection | None:
    if not raw:
        return None
    if len(raw) > 1024:
        raise ValueError("Chart selection is too long.")
    label, fields, record = json.loads(raw)
    if not isinstance(label, str) or not 1 <= len(label) <= 100 or not isinstance(fields, dict):
        raise ValueError("Invalid chart selection.")
    keys = {D(key): value for key, value in fields.items()}
    if any(not isinstance(value, str) or len(value) > 64 for value in keys.values()):
        raise ValueError("Invalid chart selection.")
    orders = (DATES, (D.LOWER, D.UPPER), (D.WEEKDAY, D.HOUR), RECT)
    if any(keys.keys() & set(order) and not set(order) <= keys.keys() for order in orders):
        raise ValueError("Chart selection is incomplete.")
    for key, value in keys.items():
        if key in DATES:
            business_date(value)
        elif key in (D.WEEKDAY, D.HOUR):
            maximum = 6 if key is D.WEEKDAY else 23
            if not 0 <= int(value) <= maximum:
                raise ValueError("Choose a valid day and hour.")
        elif key in (D.LOWER, D.UPPER, *RECT):
            if not math.isfinite(float(value)) or not 0 <= float(value) <= 1e12:
                raise ValueError("Invalid selection bound.")
        elif key in (D.BELOW, D.LAST_BIN):
            if value != "yes" or (key is D.LAST_BIN and D.LOWER not in keys):
                raise ValueError("Invalid threshold or output range.")
        elif not value.strip():
            raise ValueError("Choose a named category.")
    if D.START in keys and keys[D.START] > keys[D.END]:
        raise ValueError("Choose an ordered selection period.")
    for lower, upper in ((D.LOWER, D.UPPER), RECT[:2], RECT[2:]):
        if lower in keys and float(keys[lower]) > float(keys[upper]):
            raise ValueError("Choose ordered chart bounds.")
    records = ()
    if record is not None:
        code, day = record
        if not CODE.fullmatch(code):
            raise ValueError("Invalid asset code.")
        records = ((code, business_date(day)),)
    if not (keys or records):
        raise ValueError("Choose a chart mark or range.")
    return Selection(label, tuple(keys.items()), records)


def pick_value(value: Selection) -> str:
    """Encode a semantic chart mark as a short URL parameter."""
    record = list(value.records[0]) if value.records else None
    return json.dumps([value.label, dict(value.keys), record], default=str, separators=(",", ":"))


def read_query(args: MultiDict, *, hourly: bool = False) -> Query:
    """Validate browser filters, view controls and an optional cross-filter."""
    try:
        start = business_date(args.get("start") or START.isoformat())
        end = business_date(args.get("end") or ANCHOR.isoformat())
        preset = args.get("preset")
        if preset in ("7", "30", "month"):
            end = ANCHOR
            start = end.replace(day=1) if preset == "month" else end - timedelta(days=int(preset) - 1)

        def choices(name: str) -> tuple[str, ...] | None:
            values = tuple(sorted(set(args.getlist(name))))
            if len(values) > 24 or any(not CODE.fullmatch(value) for value in values):
                raise ValueError("Choose valid site and asset type codes.")
            return values or None

        lower, upper = (int(args.get(key, default)) for key, default in (("low", 0), ("high", 100)))
        scope = FilterState(start, end, choices("site"), choices("type"), args.get("search", "").strip(),
                            (lower, upper))
        view = ViewState(
            metric=Metric(args.get("metric", Metric.OUTPUT)), grain=Grain(args.get("grain", Grain.MONTH)),
            group=D(args.get("group", D.SITE)), threshold=int(args.get("threshold", 45)),
            bins=int(args.get("bins", 12)), top=int(args.get("top", 10)),
            sort=Sort(args.get("sort", Sort.DATE)), descending=args.get("order", "desc") != "asc",
            page=min(99_999, int(args.get("p", 1)) - 1), page_size=int(args.get("size", 25)),
            comparison=args.get("comparison", "1") == "1",
            hourly_date=business_date(args["hourly"]) if hourly and args.get("hourly") else None,
        )
        return Query(scope, view, _read_pick(args.get("pick", "")))
    except (TypeError, AttributeError, KeyError, OverflowError) as error:
        raise ValueError("Check the filter values and chart selection.") from error


def query_params(query: Query, args: MultiDict) -> dict:
    """Return canonical URL state, retaining page-specific controls across navigation."""
    params = {key: args.get(key) for key in PARAMS if key in args}
    params.update(start=query.filters.start.isoformat(), end=query.filters.end.isoformat(),
                  site=query.filters.sites, type=query.filters.types)
    return {key: value for key, value in params.items() if value is not None}
