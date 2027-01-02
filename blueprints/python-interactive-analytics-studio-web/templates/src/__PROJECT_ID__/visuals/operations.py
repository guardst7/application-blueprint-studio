"""Adapt the operations snapshot to generic visual inputs, without database access."""

from collections import defaultdict
from dataclasses import replace
from datetime import date, timedelta
from math import ceil

from ..application import Snapshot
from ..domain import Dimension as D, Metric, Scope, Selection, difference, pearson, totals
from .visual_data import Datum, Kind as K, Plot, Series, Table

UNITS = {Metric.OUTPUT: "units", Metric.TARGET: "units", Metric.VARIANCE: "units",
         Metric.UTILIZATION: "%", Metric.DOWNTIME: "min", Metric.COST: "USD"}
FIELDS = {Metric.OUTPUT: "output", Metric.TARGET: "target", Metric.VARIANCE: "variance",
          Metric.UTILIZATION: "utilization", Metric.DOWNTIME: "downtime", Metric.COST: "cents"}

PAGES = {
    "Overview": (K.LINE, K.RADIAL, K.VERTICAL, K.DONUT, K.RECORDS),
    "Trends": (K.LINE, K.MULTI, K.AREA, K.STACK_AREA, K.SPARK, K.RECORDS),
    "Comparisons": (K.GROUPED, K.HORIZONTAL, K.STACK_BAR, K.SHARE_BAR, K.TREE, K.SUMMARY),
    "Distributions": (K.SCATTER, K.HISTOGRAM, K.HEAT, K.BOX, K.RECORDS),
    "Performance": (K.RADIAL, K.BULLET, K.PROGRESS, K.STATUS, K.WATERFALL, K.SUMMARY),
    "Records": (), "Data quality": (), "Component gallery": (), "Settings": (),
}


def selection(label, *keys, records=()):
    return Selection(label, tuple((key, str(value)) for key, value in keys), tuple(records))


def group_scopes(scope: Scope, key) -> dict:
    """Partition independent streams by the same dimension and/or date mapper."""
    groups = defaultdict(lambda: [[], [], []])
    assets = {asset.code: asset for asset in scope.assets}
    for index, stream in enumerate((scope.days, scope.downtime, scope.costs)):
        for row in stream:
            groups[key(assets[row.asset], row.day)][index].append(row)
    return {group: Scope(scope.assets, *(tuple(fact) for fact in rows)) for group, rows in groups.items()}


def asset_key(asset, dimension):
    return {D.SITE: asset.site, D.TYPE: asset.kind, D.ASSET: asset.code}[dimension]


def metric_value(value, metric):
    number = getattr(value, FIELDS[metric])
    return number / 100 if number is not None and metric is Metric.COST else number


def aggregate_export(snapshot):
    dimension = snapshot.query.view.group
    groups = group_scopes(snapshot.data.current, lambda a, _: asset_key(a, dimension))
    return [(group, totals(scope)) for group, scope in sorted(groups.items())] + [("Grand total", snapshot.summary)]


def kpis(snapshot):
    work = []
    for title, field, unit, scale in (
        ("Total output", "output", "units", 1), ("Availability", "utilization", "%", 1),
        ("Downtime", "downtime", "min", 1), ("Operating cost", "cents", "USD", 100)
    ):
        current, previous = getattr(snapshot.summary, field), getattr(snapshot.prior, field)
        delta, change = difference(current, previous)
        note = "Prior period unavailable" if delta is None else f"{delta/scale:+,.2f} {unit} vs prior"
        if change is not None:
            note += f" ({change:+.1f}%)"
        work.append(Plot(K.KPI, title, unit, (Series(title, (Datum(title, current/scale if current is not None else None),)),), note=note))
    return tuple(work)


def records_table(snapshot, *, exceptions=False):
    rows = snapshot.page
    if exceptions:
        rows = tuple(sorted((row for row in snapshot.records if row.downtime > snapshot.query.view.threshold),
                            key=lambda row: (-row.downtime, row.key))[:12])
    return Table(
        "Exceptions · daily downtime" if exceptions else "Asset-day records",
        ("Date", "Asset", "Site", "Output", "Target", "Avail. %", "Lost min", "Cost USD"),
        tuple((row.day.isoformat(), row.asset, row.site, row.output, row.target, row.utilization,
               row.downtime, row.cents / 100) for row in rows),
        tuple(selection(f"{row.asset} · {row.day}", records=(row.key,)) for row in rows),
        "Select a row. Double-click or press Enter to open the underlying facts.",
    )


def summary_table(snapshot):
    scope = snapshot.data.current
    grouped = group_scopes(scope, lambda asset, day: (asset.site, day.strftime("%Y-%m")))
    months = sorted({month for _, month in grouped})
    sites = sorted({site for site, _ in grouped})
    output = {(site, month): totals(items).output for (site, month), items in grouped.items()}
    data, keys = [], []
    for site in sites:
        row = tuple(output.get((site, month)) for month in months)
        data.append((site, *row, sum(n for n in row if n is not None)))
        keys.append(selection(site, (D.SITE, site)))
    if sites:
        data.append(("Grand total", *(sum(output.get((site, m)) or 0 for site in sites) for m in months),
                     snapshot.summary.output))
    return Table("Output by site and month", ("Site", *months, "Subtotal"), tuple(data), tuple(keys),
                 "Output units · blank observations are shown as unavailable. Select a site to filter.")


def trend(kind, snapshot):
    query = snapshot.query
    scope = snapshot.data.current
    focused = dict(query.selection.keys) if query.selection else {}
    start = max(query.filters.start, date.fromisoformat(focused.get(D.START, query.filters.start.isoformat())))
    end = min(query.filters.end, date.fromisoformat(focused.get(D.END, query.filters.end.isoformat())))
    grain = query.view.grain
    if kind is K.SPARK:
        grain = type(grain).DAY
        start = max(start, end - timedelta(days=59))
    metric = Metric.OUTPUT if kind in (K.STACK_AREA, K.SPARK) else query.view.metric
    group = {K.MULTI: D.SITE, K.STACK_AREA: D.TYPE}.get(kind)
    identity = lambda asset: asset_key(asset, group) if group else metric.value
    buckets = group_scopes(scope, lambda asset, day: (identity(asset), grain.period(day)[0]))
    names = sorted({name for name, _ in buckets})
    periods = []
    position = start
    while position <= end:
        first, last = grain.period(position)
        periods.append((first, max(start, first), min(end, last)))
        position = last + timedelta(days=1)
    series = []
    for name in names:
        points = []
        for first, low, high in periods:
            group_scope = buckets.get((name, first))
            value = metric_value(totals(group_scope), metric) if group_scope else None
            keys = [(D.START, low), (D.END, high)]
            if group:
                keys.append((group, name))
            label = low.isoformat() if low == high else f"{low} to {high}"
            points.append(Datum(low.isoformat(), value, selection(label + (f" · {name}" if group else ""), *keys)))
        series.append(Series(name, tuple(points)))
    title = {K.SPARK: "Output · last 60 days", K.LINE: f"{metric.value} over time",
             K.MULTI: f"{metric.value} by site", K.AREA: f"{metric.value} over time · area",
             K.STACK_AREA: "Output composition by asset type"}[kind]
    note = "Drag across periods to filter."
    if kind is K.SPARK:
        note = "Gaps represent unobserved days."
    elif len(series) > 1:
        note += " Toggle legend entries to change visibility."
    return Plot(kind, title, UNITS[metric], tuple(series), x_label=grain.value, note=note)


def comparisons(kind, snapshot):
    scope, view = snapshot.data.current, snapshot.query.view
    dimension = view.group
    direct = group_scopes(scope, lambda asset, _: asset_key(asset, dimension))
    summary = {name: totals(items) for name, items in direct.items()}
    top = sorted(summary) if dimension is not D.ASSET else sorted(
        sorted(summary, key=lambda name: (-(summary[name].output or 0), name))[:view.top]
    )
    if kind in (K.STACK_BAR, K.SHARE_BAR):
        assets = {asset.code: asset for asset in scope.assets}
        values = defaultdict(int)
        for item in scope.downtime:
            values[(assets[item.asset].site, item.reason)] += item.minutes
        sites = sorted({site for site, _ in values})
        names = sorted({reason for _, reason in values})
        denominators = {site: sum(values[(site, name)] for name in names) for site in sites}
        return Plot(kind, "Downtime reasons by site", "min" if kind is K.STACK_BAR else "%",
                    tuple(Series(reason, tuple(Datum(
                        site, values[site, reason] if kind is K.STACK_BAR else
                        (100 * values[site, reason] / denominators[site] if denominators[site] else None),
                        selection(f"{site} · {reason}", (D.SITE, site), (D.REASON, reason))
                    ) for site in sites)) for reason in names))
    if kind is K.HORIZONTAL:
        lookup = group_scopes(scope, lambda asset, _: asset.code)
        ranked = sorted(((name, totals(items).cents or 0) for name, items in lookup.items()),
                        key=lambda item: (-item[1], item[0]))[:view.top]
        points = tuple(Datum(name, cents/100, selection(name, (D.ASSET, name))) for name, cents in ranked)
        return Plot(kind, "Highest-cost assets", "USD", (Series("Cost", points),))
    if kind in (K.DONUT, K.TREE):
        assets = {asset.code: asset for asset in scope.assets}
        grouped = defaultdict(lambda: defaultdict(int))
        for item in scope.costs:
            if kind is K.DONUT:
                grouped["Cost"][item.category] += item.cents
            else:
                asset = assets[item.asset]
                grouped[asset.site][asset.kind] += item.cents
        return Plot(kind, "Cost by category" if kind is K.DONUT else "Cost by site and asset type", "USD", tuple(
            Series(group, tuple(Datum(name, cents/100,
                selection(name, (D.CATEGORY, name)) if kind is K.DONUT else
                selection(f"{group} · {name}", (D.SITE, group), (D.TYPE, name)))
                for name, cents in sorted(values.items()))) for group, values in sorted(grouped.items())
        ))
    if kind is K.WATERFALL:
        by_site = group_scopes(scope, lambda asset, _: asset.site)
        points = tuple(Datum(key, totals(items).variance, selection(key, (D.SITE, key)))
                       for key, items in sorted(by_site.items()))
        return Plot(kind, "Planned to actual output bridge", "units", (Series("Variance", points),),
                    baseline=snapshot.summary.target, note="Each site contributes actual units minus planned units.")
    if kind is K.GROUPED:
        metrics = (Metric.OUTPUT, Metric.TARGET) if view.comparison else (view.metric,)
    else:
        metrics = (view.metric,)
    return Plot(kind, f"{'Actual and target' if len(metrics) > 1 else view.metric.value} by {dimension.value.lower()}",
                UNITS[metrics[0]], tuple(Series(metric.value, tuple(
                    Datum(name, metric_value(summary[name], metric), selection(name, (dimension, name)))
                    for name in top
                )) for metric in metrics),
                note="Click a category to update the shared dashboard and records.")


def distributions(kind, snapshot):
    scope, view = snapshot.data.current, snapshot.query.view
    if kind is K.HEAT:
        counts = defaultdict(int)
        for event in scope.downtime:
            counts[event.local.weekday(), event.local.hour] += 1
        days = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
        return Plot(kind, "Downtime start frequency", "events", tuple(Series(day, tuple(
            Datum(f"{hour:02d}:00", counts[weekday, hour],
                  selection(f"{day} · {hour:02d}:00", (D.WEEKDAY, weekday), (D.HOUR, hour),
                            *((D.START, view.hourly_date), (D.END, view.hourly_date)) if view.hourly_date else ()))
            for hour in range(24)
        )) for weekday, day in enumerate(days)) if scope.downtime else (),
                    x_label="Chicago local hour", note="Click a cell to filter both weekday and event start hour.")
    if kind is K.BOX:
        types = {asset.code: asset.kind for asset in scope.assets}
        data = defaultdict(list)
        for event in scope.downtime:
            data[types[event.asset]].append(Datum(event.day.isoformat(), event.minutes))
        return Plot(kind, "Downtime duration by asset type", "min",
                    tuple(Series(name, tuple(points)) for name, points in sorted(data.items())),
                    note="Boxes span Q1–Q3. Whiskers extend to observed values within 1.5× IQR.")
    if kind is K.HISTOGRAM:
        values = [row.output for row in scope.days]
        points = []
        if values:
            start = min(values)
            width = max(1, ceil((max(values) - start + 1) / view.bins))
            counts = [0] * view.bins
            for value in values:
                counts[(value - start)//width] += 1
            for index, count in enumerate(counts):
                low, high = start + index * width, start + (index + 1) * width
                label = f"{low}–{high-1}"
                points.append(Datum(label, count,
                                    selection(f"Output {label}", (D.LOWER, low), (D.UPPER, high))))
        return Plot(kind, "Daily output distribution", "observations", (Series("Output", tuple(points)),),
                    x_label="Output units per asset-day", note="Bins include the left endpoint and exclude the right.")
    eligible = [row for row in snapshot.records if row.utilization is not None]
    stable = sorted(eligible, key=lambda row: (row.day, row.asset))
    coefficient = pearson(tuple((row.utilization, row.cents) for row in stable))
    correlation_label = f"Pearson r {coefficient:+.2f}" if coefficient is not None else "Pearson r unavailable"
    points = tuple(Datum(f"{row.asset} · {row.day}", row.cents/100,
                         selection(f"{row.asset} · {row.day}", records=(row.key,)), x=row.utilization)
                   for row in stable[::max(1, ceil(len(stable) / 900))])
    return Plot(kind, "Utilization and daily cost", "USD", (Series("Asset-day", points),),
                x_label="Availability (%)", note=f"{correlation_label} · {len(points):,} of {len(stable):,} points · drag to select.")


def performance(kind, snapshot):
    summary, view = snapshot.summary, snapshot.query.view
    if kind is K.RADIAL:
        return Plot(kind, "Fleet availability", "%", (Series("Availability", (Datum("Actual", summary.utilization),)),),
                    baseline=85, ranges=(70, 85), note="Weighted running minutes ÷ scheduled minutes")
    if kind is K.BULLET:
        return Plot(kind, "Actual output vs plan", "units", (Series("Output", (Datum("Actual", summary.output),)),),
                    baseline=summary.target, bounds=(0, max(1, (summary.target or 0) * 1.25)),
                    ranges=tuple((summary.target or 0) * fraction for fraction in (0.7, 0.9)),
                    note="The line marks planned output.")
    if kind is K.PROGRESS:
        return Plot(kind, "Target attainment", "%", (Series("Attainment", (Datum("Actual", summary.attainment),)),),
                    baseline=100, note="Displayed value can exceed the 100% drawing scale.")
    scope = snapshot.data.current
    grouped = group_scopes(scope, lambda asset, _: asset.code)
    above = sum((totals(items).downtime or 0) > view.threshold for items in grouped.values())
    return Plot(kind, "Assets above downtime limit", "assets", (Series("Exceptions", (
        Datum("Above" if above else "Within limit", above if grouped else None,
              selection("Above downtime limit", (D.BELOW, "yes"))),
    )),), baseline=0, note=f"Asset totals compared with {view.threshold} minutes over the current period.")


def component(kind, snapshot, *, mode="Measure"):
    """Map a component kind to its view configuration and current snapshot inputs."""
    if kind in (K.SPARK, K.LINE, K.MULTI, K.AREA, K.STACK_AREA):
        plot = trend(kind, snapshot)
    elif kind in (K.VERTICAL, K.GROUPED, K.HORIZONTAL, K.STACK_BAR, K.SHARE_BAR, K.DONUT, K.TREE, K.WATERFALL):
        if kind is K.VERTICAL and mode != "Measure":
            snapshot = replace(snapshot, query=replace(snapshot.query, view=replace(
                snapshot.query.view, metric={"Actual": Metric.OUTPUT, "Target": Metric.TARGET, "Variance": Metric.VARIANCE}[mode]
            )))
        plot = comparisons(kind, snapshot)
    elif kind in (K.SCATTER, K.HISTOGRAM, K.BOX, K.HEAT):
        plot = distributions(kind, snapshot)
    elif kind in (K.RADIAL, K.BULLET, K.PROGRESS, K.STATUS):
        plot = performance(kind, snapshot)
    elif kind is K.KPI:
        plot = kpis(snapshot)[0]
    elif kind is K.RECORDS:
        return records_table(snapshot)
    else:
        return summary_table(snapshot)
    return replace(plot, selected=snapshot.query.selection)
