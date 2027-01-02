# Browser component catalog

`visuals/visual_data.py` defines immutable datum, series, plot and table inputs. A missing numeric value is `None`; charts preserve line gaps and report unavailable values in their data table. `visuals/operations.py` maps operations facts to these inputs. `static/charts.js` renders the visual representation, publishes exact values in a lazily populated HTML table, and maps chart coordinates back to semantic filters. The browser app uses only bundled resources.

| Inputs | Components and interaction |
| --- | --- |
| Current and prior totals | KPI cards display the actual value and the available prior comparison. |
| Time buckets | Sparkline, line, multi-series line, area and stacked area. Select a point or drag across a period. |
| Grouped totals | Vertical, grouped, stacked, 100% stacked and horizontal bars. Select a category, reason segment, or asset. |
| Nonnegative cost | Pie/donut and treemap. Select a cost category or a site/type pair. Tile area is proportional to cost. |
| Observations and events | Scatter, histogram, box plot, heatmap. Scatter supports point or rectangle selection. Histogram bins and heatmap cells filter the corresponding cohort. Box whiskers extend to the furthest observed values within 1.5 interquartile ranges. |
| Actuals, plan and thresholds | Waterfall, radial gauge, bullet gauge, progress bar and status indicator. Waterfall steps reconcile from plan to actual. The status indicator filters assets above the selected downtime limit. |
| Scoped records and periods | Paged data table with record drill-through and a summary/pivot-style table with totals and site links. |

Use **Chart data** for keyboard access to interactive marks. Page links and chart selection maintain the current filters. A named series toggle changes rendering only. Under **Gallery**, choose the component to render with the current snapshot.
