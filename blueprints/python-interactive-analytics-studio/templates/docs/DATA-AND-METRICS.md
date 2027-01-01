# Data dictionary and metric definitions

The deterministic generator `operations-2025-v1` uses seed 341209 and a January 1, 2025 anchor. There are 24 assets across North, South, East and West. Scheduled durations vary on weekdays and weekends. Seasonal availability, rare outages, sparse omissions and multiple related event rows exercise analytical edge cases.

| Table | Key and units |
| --- | --- |
| site, asset_type | Stable code and display name. |
| asset | Stable code with site and type foreign keys, inclusive commissioning date. |
| asset_day | Asset plus Chicago business date. Scheduled and running are minutes. Output and target are integer production units, source identifies synthetic or CSV, and batch identifies CSV provenance. |
| downtime_event | Integer event key, asset, UTC start with offset, business date, duration in minutes, reason foreign key. |
| cost_event | Integer cost key, asset, UTC start with offset, business date, category foreign key, USD integer cents. |
| downtime_reason, cost_category | Stable category code and display value. |
| source_import, import_issue | Import source label, SHA-256, UTC attempt timestamp, status and row counts, plus row-level diagnostics. |
| schema_version, dataset_state | Ordered checksummed migration ledger and generator identifier. |

Business dates use America/Chicago. Event timestamps are UTC and queried using a half-open interval for inclusive local dates. This retains both occurrences of repeated local hours. The heatmap groups local event starts by weekday and hour, counting starts rather than spreading durations across hour buckets. Detail views retain offsets. Weeks start on Monday, months start on day 1.

Output and target sum observed daily rows. Availability is 100 × running / scheduled, weighted by scheduled minutes. Attainment is 100 × actual / target. Zero denominators yield unavailable. Variance is actual minus target. Downtime is the sum of separately attributed event minutes. Cost is exact integer cents through aggregation, with dollars for display. Cost per unit is Decimal USD divided by matching output. The sample has a single currency. Prior comparisons use the immediately preceding equal-duration interval and compatible dimensions. A zero prior leaves relative change unavailable and preserves absolute change.

Coverage compares observed rows with eligible commissioned asset-days in the selected interval. Event predicates, point cohorts and utilization bounds have no expected-day denominator. The gallery exposes gaps and true zeroes independently. CSV adds daily observations, and the demo convention treats absence of cost or downtime events in an observed scope as zero recorded events. A replacement domain can add independent event coverage and change that convention.
