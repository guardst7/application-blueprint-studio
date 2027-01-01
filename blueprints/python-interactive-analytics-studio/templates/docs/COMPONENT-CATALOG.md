# Component catalog

The component gallery displays every component below using the same current SQLite-backed snapshot as the dashboards. See [testing](TESTING.md) for native capture and verification and [interaction patterns](INTERACTION-PATTERNS.md) for controls.

`ui.visuals.figure(parent, spec, colors, select, select_range, drill, *, height=224)` takes a frozen `Plot`. Supply a title, unit string, tuple of named `Series` and a tuple of aligned `Datum(label, value, key=None, x=None)` within each. See `ui.visual_data` for axis labels, notes, bounds, bands, baseline and selected keys. `ui.visuals.table(parent, data, colors, *, select=None, open_record=None, sort=None, height=9)` accepts `Table(title, columns, rows, keys=(), note="")`.

```python
point = Datum("2025-01", 312.0, key=("month", "2025-01"))
plot = Plot(Kind.LINE, "Delivered volume", "L", (Series("Volume", (point,)),))
```

Every component consumes mapped inputs from `ui.operations.component(kind, snapshot)` or `kpis(snapshot)`. `AnalyticsService.snapshot` calls `AnalyticsRepository.read`. SQLite binds the query, independently loads each related fact stream, and returns immutable results. Tk callbacks emit the supplied stable keys. Pointer and keyboard inspection show units in the tooltip line. The palette supplies text, surface, semantic and chart roles. Line styles, markers, hatching and labels distinguish series. Missing values become gaps, unavailable cells or explicit empty-state text. Query errors preserve the last successfully rendered snapshot and its stale status.

## KPI card

[Native gallery screenshot](screenshots/gallery-01.png)

- Source and interface · `ui/visuals.py · figure() / indicator()`.
- Repository mapping · Total output, availability, downtime and cost.
- Chart-ready shape · Current metric and formatted unit, with prior delta in the note.
- Integrated usage · Overview four-card strip. Select **KPI card** in Component gallery to inspect the same component.
- Interaction and missing values · With a prior value of zero, the card shows absolute change and leaves relative change unavailable.
- Tests · `tests/test_analytics.py` checks data mappings, scope and empty cases. `tests/native_gui.py` exercises the gallery and captures the live widget.

## Sparkline

[Native gallery screenshot](screenshots/gallery-02.png)

- Source and interface · `ui/visuals.py · figure()`.
- Repository mapping · Daily output for the final 60 days.
- Chart-ready shape · One chronological series in units.
- Integrated usage · Trends compact tab. Select **Sparkline** in Component gallery to inspect the same component.
- Interaction and missing values · A gap represents an unobserved day.
- Tests · `tests/test_analytics.py` checks data mappings, scope and empty cases. `tests/native_gui.py` exercises the gallery and captures the live widget.

## Line chart

[Native gallery screenshot](screenshots/gallery-03.png)

- Source and interface · `ui/visuals.py · figure()`.
- Repository mapping · Metric, grouped by day, week or month.
- Chart-ready shape · One chronologically aligned series.
- Integrated usage · Overview and Trends. Select **Line chart** in Component gallery to inspect the same component.
- Interaction and missing values · Point and drag-selection events carry inclusive period bounds.
- Tests · `tests/test_analytics.py` checks data mappings, scope and empty cases. `tests/native_gui.py` exercises the gallery and captures the live widget.

## Multi-series line

[Native gallery screenshot](screenshots/gallery-04.png)

- Source and interface · `ui/visuals.py · figure()`.
- Repository mapping · Metric grouped by site and period.
- Chart-ready shape · Aligned series, one per site.
- Integrated usage · Trends series tab. Select **Multi-series line** in Component gallery to inspect the same component.
- Interaction and missing values · Legend changes visibility. Marks carry site and period.
- Tests · `tests/test_analytics.py` checks data mappings, scope and empty cases. `tests/native_gui.py` exercises the gallery and captures the live widget.

## Area chart

[Native gallery screenshot](screenshots/gallery-05.png)

- Source and interface · `ui/visuals.py · figure()`.
- Repository mapping · Metric grouped by period.
- Chart-ready shape · One chronological series with zero fill baseline.
- Integrated usage · Trends area tab. Select **Area chart** in Component gallery to inspect the same component.
- Interaction and missing values · Missing points interrupt the fill.
- Tests · `tests/test_analytics.py` checks data mappings, scope and empty cases. `tests/native_gui.py` exercises the gallery and captures the live widget.

## Stacked area

[Native gallery screenshot](screenshots/gallery-06.png)

- Source and interface · `ui/visuals.py · figure()`.
- Repository mapping · Output by asset type and period.
- Chart-ready shape · Aligned nonnegative series.
- Integrated usage · Trends area tab. Select **Stacked area** in Component gallery to inspect the same component.
- Interaction and missing values · Incomplete periods leave a gap across the stack.
- Tests · `tests/test_analytics.py` checks data mappings, scope and empty cases. `tests/native_gui.py` exercises the gallery and captures the live widget.

## Vertical bar

[Native gallery screenshot](screenshots/gallery-07.png)

- Source and interface · `ui/visuals.py · figure()`.
- Repository mapping · Metric by site, type or asset.
- Chart-ready shape · One categorical series with a measured y-axis.
- Integrated usage · Overview site comparison. Select **Vertical bar** in Component gallery to inspect the same component.
- Interaction and missing values · Click a bar to cross-filter the dashboard.
- Tests · `tests/test_analytics.py` checks data mappings, scope and empty cases. `tests/native_gui.py` exercises the gallery and captures the live widget.

## Grouped bar

[Native gallery screenshot](screenshots/gallery-08.png)

- Source and interface · `ui/visuals.py · figure()`.
- Repository mapping · Actual versus planned output by category.
- Chart-ready shape · Aligned categorical series.
- Integrated usage · Comparisons. Select **Grouped bar** in Component gallery to inspect the same component.
- Interaction and missing values · Stable category ordering and a presentation-only comparison control.
- Tests · `tests/test_analytics.py` checks data mappings, scope and empty cases. `tests/native_gui.py` exercises the gallery and captures the live widget.

## Stacked bar

[Native gallery screenshot](screenshots/gallery-09.png)

- Source and interface · `ui/visuals.py · figure()`.
- Repository mapping · Downtime minutes by reason and site.
- Chart-ready shape · Aligned category × reason series.
- Integrated usage · Comparisons. Select **Stacked bar** in Component gallery to inspect the same component.
- Interaction and missing values · A mark carries site and reason.
- Tests · `tests/test_analytics.py` checks data mappings, scope and empty cases. `tests/native_gui.py` exercises the gallery and captures the live widget.

## 100% stacked bar

[Native gallery screenshot](screenshots/gallery-10.png)

- Source and interface · `ui/visuals.py · figure()`.
- Repository mapping · Downtime reason shares within site.
- Chart-ready shape · Normalized percentage series.
- Integrated usage · Comparisons. Select **100% stacked bar** in Component gallery to inspect the same component.
- Interaction and missing values · Site denominators are computed independently. Zero denominator is unavailable.
- Tests · `tests/test_analytics.py` checks data mappings, scope and empty cases. `tests/native_gui.py` exercises the gallery and captures the live widget.

## Horizontal bar

[Native gallery screenshot](screenshots/gallery-11.png)

- Source and interface · `ui/visuals.py · figure()`.
- Repository mapping · Highest cost by asset.
- Chart-ready shape · One ranked categorical series in USD.
- Integrated usage · Comparisons. Select **Horizontal bar** in Component gallery to inspect the same component.
- Interaction and missing values · Top N limits rows. A bar carries an asset code.
- Tests · `tests/test_analytics.py` checks data mappings, scope and empty cases. `tests/native_gui.py` exercises the gallery and captures the live widget.

## Pie / donut

[Native gallery screenshot](screenshots/gallery-12.png)

- Source and interface · `ui/visuals.py · figure()`.
- Repository mapping · Cost by category.
- Chart-ready shape · One series of nonnegative amounts. The pie option controls the center cutout.
- Integrated usage · Overview composition. Select **Pie / donut** in Component gallery to inspect the same component.
- Interaction and missing values · Hover reports amount and share. Click selects the category.
- Tests · `tests/test_analytics.py` checks data mappings, scope and empty cases. `tests/native_gui.py` exercises the gallery and captures the live widget.

## Scatter

[Native gallery screenshot](screenshots/gallery-13.png)

- Source and interface · `ui/visuals.py · figure()`.
- Repository mapping · Asset-day availability versus USD cost.
- Chart-ready shape · Datum.x is availability percent, Datum.value is USD.
- Integrated usage · Distributions. Select **Scatter** in Component gallery to inspect the same component.
- Interaction and missing values · Hover identifies records. Click selects one point. Drag selects multiple displayed points.
- Tests · `tests/test_analytics.py` checks data mappings, scope and empty cases. `tests/native_gui.py` exercises the gallery and captures the live widget.

## Histogram

[Native gallery screenshot](screenshots/gallery-14.png)

- Source and interface · `ui/visuals.py · figure()`.
- Repository mapping · Daily output distribution.
- Chart-ready shape · One series of bins with observation count on the y-axis.
- Integrated usage · Distributions. Select **Histogram** in Component gallery to inspect the same component.
- Interaction and missing values · Bin count changes granularity. Bin keys preserve half-open source bounds.
- Tests · `tests/test_analytics.py` checks data mappings, scope and empty cases. `tests/native_gui.py` exercises the gallery and captures the live widget.

## Box plot

[Native gallery screenshot](screenshots/gallery-15.png)

- Source and interface · `ui/visuals.py · figure()`.
- Repository mapping · Event duration by asset type.
- Chart-ready shape · One sample series per type, minutes.
- Integrated usage · Distributions timing and spread. Select **Box plot** in Component gallery to inspect the same component.
- Interaction and missing values · Quartiles use linear interpolation. Whiskers use 1.5× IQR. Hover shows quartiles.
- Tests · `tests/test_analytics.py` checks data mappings, scope and empty cases. `tests/native_gui.py` exercises the gallery and captures the live widget.

## Heatmap

[Native gallery screenshot](screenshots/gallery-16.png)

- Source and interface · `ui/visuals.py · figure()`.
- Repository mapping · Event start counts by local weekday and hour.
- Chart-ready shape · Seven weekday series with 24 ordered hour cells.
- Integrated usage · Distributions timing and spread. Select **Heatmap** in Component gallery to inspect the same component.
- Interaction and missing values · The discrete legend uses count bands. A cell emits weekday and hour.
- Tests · `tests/test_analytics.py` checks data mappings, scope and empty cases. `tests/native_gui.py` exercises the gallery and captures the live widget.

## Waterfall

[Native gallery screenshot](screenshots/gallery-17.png)

- Source and interface · `ui/visuals.py · figure()`.
- Repository mapping · Actual minus target by site.
- Chart-ready shape · Planned units in the baseline with signed site deltas.
- Integrated usage · Performance. Select **Waterfall** in Component gallery to inspect the same component.
- Interaction and missing values · Plan plus contributions equals actual output.
- Tests · `tests/test_analytics.py` checks data mappings, scope and empty cases. `tests/native_gui.py` exercises the gallery and captures the live widget.

## Treemap

[Native gallery screenshot](screenshots/gallery-18.png)

- Source and interface · `ui/visuals.py · figure()`.
- Repository mapping · Cost by site and asset type.
- Chart-ready shape · Parent site series, child asset type amounts in USD.
- Integrated usage · Comparisons. Select **Treemap** in Component gallery to inspect the same component.
- Interaction and missing values · Rectangle area is proportional. A child key includes site and asset type.
- Tests · `tests/test_analytics.py` checks data mappings, scope and empty cases. `tests/native_gui.py` exercises the gallery and captures the live widget.

## Radial gauge

[Native gallery screenshot](screenshots/gallery-19.png)

- Source and interface · `ui/visuals.py · figure() / indicator()`.
- Repository mapping · Weighted fleet availability.
- Chart-ready shape · Percent, bounds, semantic band boundaries and target.
- Integrated usage · Overview and Performance. Select **Radial gauge** in Component gallery to inspect the same component.
- Interaction and missing values · The pointer is clipped to the scale. The label reports the original value.
- Tests · `tests/test_analytics.py` checks data mappings, scope and empty cases. `tests/native_gui.py` exercises the gallery and captures the live widget.

## Bullet gauge

[Native gallery screenshot](screenshots/gallery-20.png)

- Source and interface · `ui/visuals.py · figure() / indicator()`.
- Repository mapping · Actual output against planned output.
- Chart-ready shape · Output units, plotting bounds, bands and target marker.
- Integrated usage · Performance. Select **Bullet gauge** in Component gallery to inspect the same component.
- Interaction and missing values · Target marker and actual label share the measure unit.
- Tests · `tests/test_analytics.py` checks data mappings, scope and empty cases. `tests/native_gui.py` exercises the gallery and captures the live widget.

## Progress bar

[Native gallery screenshot](screenshots/gallery-21.png)

- Source and interface · `ui/visuals.py · figure() / indicator()`.
- Repository mapping · Target attainment.
- Chart-ready shape · Actual percentage and 100% target.
- Integrated usage · Performance. Select **Progress bar** in Component gallery to inspect the same component.
- Interaction and missing values · The bar caps at 100%. The actual label shows over-target results.
- Tests · `tests/test_analytics.py` checks data mappings, scope and empty cases. `tests/native_gui.py` exercises the gallery and captures the live widget.

## Status indicator

[Native gallery screenshot](screenshots/gallery-22.png)

- Source and interface · `ui/visuals.py · figure() / indicator()`.
- Repository mapping · Assets above the period downtime limit.
- Chart-ready shape · Number of assets, threshold described in note, optional cohort key.
- Integrated usage · Performance. Select **Status indicator** in Component gallery to inspect the same component.
- Interaction and missing values · Text and icon represent state. Activating it filters to affected assets.
- Tests · `tests/test_analytics.py` checks data mappings, scope and empty cases. `tests/native_gui.py` exercises the gallery and captures the live widget.

## Data table

[Native gallery screenshot](screenshots/gallery-23.png)

- Source and interface · `ui/visuals.py · table()`.
- Repository mapping · Observed asset-day records with independently aggregated facts.
- Chart-ready shape · Column names, rows and stable asset-day keys.
- Integrated usage · Records and Overview exceptions. Select **Data table** in Component gallery to inspect the same component.
- Interaction and missing values · Rows support navigation, sorting and drill-through.
- Tests · `tests/test_analytics.py` checks data mappings, scope and empty cases. `tests/native_gui.py` exercises the gallery and captures the live widget.

## Summary / pivot table

[Native gallery screenshot](screenshots/gallery-24.png)

- Source and interface · `ui/visuals.py · table()`.
- Repository mapping · Output units by site and month.
- Chart-ready shape · Columns with rows, optional site keys, subtotals and grand total.
- Integrated usage · Comparisons and Performance. Select **Summary / pivot table** in Component gallery to inspect the same component.
- Interaction and missing values · Activate a row to select its site. Missing period cells use an em dash.
- Tests · `tests/test_analytics.py` checks data mappings, scope and empty cases. `tests/native_gui.py` exercises the gallery and captures the live widget.
