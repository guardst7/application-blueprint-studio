"""Analytics workspaces, scoped downloads and confirmed dataset operations."""

from collections import OrderedDict
from dataclasses import asdict, fields
from datetime import datetime, timezone
import csv
from io import BytesIO, StringIO
import json
from secrets import token_urlsafe
from threading import Event, Lock
from time import monotonic
from zipfile import ZIP_DEFLATED, ZipFile

from flask import Blueprint, abort, flash, redirect, render_template, request, send_file, session, url_for
from werkzeug.utils import secure_filename

from .application import AnalyticsService, Record, detail_index, parse_csv, safe_cell
from .domain import Batch, Grain, Metric, Query, Sort
from .infrastructure.sqlite_repository import SQLiteRepository
from .query import GROUPS, MODES, business_date, pick_value, query_params, read_query
from .visuals import operations
from .visuals.visual_data import Kind, Plot, Table

PAGES = dict(zip(("overview", "trends", "comparisons", "distributions", "performance",
                  "records", "quality", "gallery", "settings"), operations.PAGES, strict=True))
DESCRIPTIONS = {
    "overview": "Output, availability, downtime and cost across your operations.",
    "trends": "Explore performance over time and select a period to narrow the scope.",
    "comparisons": "Compare sites, asset types and the assets that drive cost.",
    "distributions": "Explore variation, relationships and downtime timing.",
    "performance": "Track output against plan and find assets above the downtime limit.",
    "records": "Review individual asset-days and open their underlying events.",
    "quality": "Review data coverage, provenance and import diagnostics.",
    "gallery": "Explore the studio’s 24 components using the current scope.",
    "settings": "Manage appearance and the local operations dataset.",
}


class PendingImports:
    """Hold at most eight parsed uploads for ten minutes in the serving process."""

    def __init__(self) -> None:
        self._pending: OrderedDict[str, tuple[float, str, Batch]] = OrderedDict()
        self._lock = Lock()

    def put(self, owner: str, batch: Batch) -> str:
        """Register a preview and return its single-use confirmation token."""
        key = token_urlsafe(24)
        with self._lock:
            now = monotonic()
            for expired in [token for token, item in self._pending.items() if item[0] <= now]:
                self._pending.pop(expired)
            if len(self._pending) >= 8:
                self._pending.popitem(last=False)
            self._pending[key] = now + 600, owner, batch
        return key

    def take(self, key: str, owner: str) -> Batch | None:
        """Consume an unexpired preview belonging to this browser session."""
        with self._lock:
            item = self._pending.get(key)
            if item is not None and item[0] > monotonic() and item[1] == owner:
                return self._pending.pop(key)[2]
        return None


def chart_json(plot: Plot) -> dict:
    """Serialize display data and semantic selections as inert JSON."""
    series = []
    for group in plot.series:
        points = [{"label": point.label, "value": point.value, "x": point.x,
                   "pick": pick_value(point.key) if point.key else None,
                   "active": point.key is not None and point.key == plot.selected}
                  for point in group.points]
        series.append({"name": group.name, "points": points})
    return {"kind": plot.kind.value, "title": plot.title, "unit": plot.unit, "series": series,
            "baseline": plot.baseline, "bounds": plot.bounds, "ranges": plot.ranges,
            "pie": plot.pie, "xLabel": plot.x_label}


def _quality(snapshot) -> list[Table]:
    observed = len(snapshot.records)
    expected = snapshot.expected
    return [
        Table("Coverage and exclusions", ("Measure", "Count"), (
            ("Eligible asset-days", expected), ("Observed records", observed),
            ("Missing observations", expected - observed if expected is not None else None),
            ("Zero-output observations", sum(row.output == 0 for row in snapshot.records)),
            ("Excluded within selected scope", snapshot.excluded),
        ), note="Coverage is unavailable for cohorts defined by value or event filters."),
        Table("Missing observation examples", ("Asset", "Business date"), snapshot.missing_examples),
        Table("Import history", ("Source", "Status", "Rows", "Accepted", "Issues", "UTC"),
              tuple((a.source, a.status, a.rows, a.accepted, a.issues, a.at) for a in snapshot.data.audits)),
        Table("Import diagnostics", ("Row", "Severity", "Code", "Message"),
              tuple((i.row or "Key", i.severity, i.code, i.message) for i in snapshot.data.issues)),
    ]


def _download(snapshot, scope: str) -> BytesIO:
    """Build a paired CSV and JSON context from the same SQLite read snapshot."""
    output = StringIO(newline="")
    writer = csv.writer(output)
    if scope == "records":
        writer.writerow(("asset_code", "site_code", "asset_type", "business_date", "scheduled_min",
                         "running_min", "output_units", "planned_units", "utilization_percent",
                         "downtime_min", "cost_cents", "source"))
        rows = (tuple(getattr(row, field.name) for field in fields(Record)) for row in snapshot.records)
    else:
        writer.writerow(("group_code", "output_units", "planned_units", "downtime_min", "cost_cents",
                         "utilization_percent", "attainment_percent", "variance_units", "cost_per_unit_usd"))
        rows = ((key, *asdict(value).values()) for key, value in operations.aggregate_export(snapshot))
    writer.writerows(tuple(safe_cell(value) for value in row) for row in rows)
    archive = BytesIO()
    with ZipFile(archive, "w", ZIP_DEFLATED) as bundle:
        bundle.writestr(f"{scope}.csv", output.getvalue())
        bundle.writestr("context.json", json.dumps({
            "query": asdict(snapshot.query), "timezone": "America/Chicago", "currency": "USD",
            "scope": scope, "snapshot_count": len(snapshot.records),
        }, indent=2, default=str))
    archive.seek(0)
    return archive


def analytics_routes(repository: SQLiteRepository) -> Blueprint:
    """Register the HTTP entry points around a request-scoped analytics service."""
    routes = Blueprint("studio", __name__)
    service = AnalyticsService(repository)
    pending = PendingImports()

    @routes.get("/")
    @routes.get("/workspace/<page>")
    def workspace(page: str = "overview"):
        if page not in PAGES:
            abort(404)
        try:
            query = read_query(request.args, hourly=True)
            kind = Kind(request.args.get("component", Kind.LINE)) if page == "gallery" else Kind.LINE
            mode = request.args.get("mode", "Measure")
            if mode not in MODES:
                raise ValueError("Choose a valid comparison mode.")
        except ValueError:
            return render_template("error.html", title="Check your filters",
                                   message="Choose ordered dates and valid values, then apply the filters again.",
                                   back=url_for(".workspace", page=page)), 400
        snapshot = service.snapshot(query, Event())
        specs = [operations.component(item, snapshot, mode=mode) for item in operations.PAGES[PAGES[page]]]
        if page == "overview":
            specs = [*operations.kpis(snapshot), *specs[:-1], operations.records_table(snapshot, exceptions=True)]
        elif page == "gallery":
            specs = [operations.component(kind, snapshot, mode=mode)]
        elif page == "records":
            specs = [operations.records_table(snapshot)]
        elif page == "quality":
            specs = _quality(snapshot)
        params = query_params(query, request.args)

        def link(target: str = page, **overrides) -> str:
            return url_for(".workspace", page=target, **(params | overrides))

        return render_template(
            "workspace.html", page=page, title=PAGES[page], pages=PAGES, description=DESCRIPTIONS[page],
            query=query, snapshot=snapshot, specs=specs, params=params, link=link, kind=kind, mode=mode,
            kinds=Kind, modes=MODES, grains=Grain, metrics=Metric, groups=GROUPS, sorts=Sort,
            sites=sorted({asset.site for asset in snapshot.data.assets}),
            types=sorted({asset.kind for asset in snapshot.data.assets}), database=repository.path.name,
            chart_json=chart_json, pick_value=pick_value, updated=datetime.now(timezone.utc).astimezone(),
            is_plot=lambda value: isinstance(value, Plot),
        )

    @routes.get("/record/<asset>/<day>")
    def record(asset: str, day: str):
        try:
            query = read_query(request.args, hourly=True)
            key = asset, business_date(day)
        except ValueError:
            abort(400)
        origin = request.args.get("origin", "records")
        if origin not in PAGES:
            abort(400)
        snapshot = service.snapshot(query, Event())
        match = next((row for row in snapshot.records if row.key == key), None)
        if match is None:
            abort(404)
        downtime, costs, _ = detail_index(snapshot.data.current)
        return render_template("record.html", title=f"{asset} · {day}", record=match,
                               downtime=downtime.get(key, ()), costs=costs.get(key, ()),
                               back=url_for(".workspace", page=origin, **query_params(query, request.args)))

    @routes.get("/export/<scope>")
    def export(scope: str):
        if scope not in ("records", "summary"):
            abort(404)
        try:
            query = read_query(request.args, hourly=True)
        except ValueError:
            abort(400)
        snapshot = service.snapshot(query, Event())
        return send_file(_download(snapshot, scope), as_attachment=True,
                         download_name=f"analytics-{scope}.zip", mimetype="application/zip")

    @routes.get("/example.csv")
    def example():
        from .config import ROOT
        return send_file(ROOT / "examples" / "daily-import.csv", as_attachment=True)

    @routes.post("/import/preview")
    def preview():
        upload = request.files.get("csv")
        if not upload or not upload.filename:
            flash("Choose a CSV file to preview.", "error")
            return redirect(url_for(".workspace", page="settings"), 303)
        batch = parse_csv(upload.stream, secure_filename(upload.filename) or "upload.csv")
        if batch.count > 20_000:
            abort(413)
        result = repository.import_days(batch, commit=False)
        token = pending.put(session["csrf"], batch) if not result.issues else None
        return render_template("preview.html", title="CSV import preview", batch=batch, result=result, token=token)

    @routes.post("/import/commit")
    def commit():
        batch = pending.take(request.form.get("preview", ""), session["csrf"])
        if batch is None:
            flash("This preview is unavailable. Choose the CSV and preview it again.", "error")
        else:
            result = repository.import_days(batch, commit=True)
            if result.issues:
                flash("The dataset changed after preview. No observations were imported. See the diagnostics.", "error")
            else:
                flash(f"Imported {result.accepted:,} observations.", "success")
        return redirect(url_for(".workspace", page="quality"), 303)

    @routes.post("/dataset/<action>")
    def dataset(action: str):
        if request.form.get("confirm") != "yes":
            abort(400)
        if action == "undo":
            count = repository.undo_import()
            flash(f"Reversed {count:,} imported observations." if count else "There is no import to reverse.", "success")
        elif action == "reset":
            repository.reset_sample()
            flash("Synthetic data rebuilt. Imported observations were preserved.", "success")
        else:
            abort(404)
        return redirect(url_for(".workspace", page="settings"), 303)

    return routes
