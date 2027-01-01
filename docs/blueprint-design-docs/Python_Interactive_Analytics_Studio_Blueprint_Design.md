# Python Interactive Analytics Studio
## Application Blueprint Studio — proposed version 1.0.0 design

**Status:** Design proposal for owner review; not an implemented or import-validated blueprint.  
**Blueprint key (proposed):** `python-interactive-analytics-studio`  
**Category (proposed):** Python Desktop  
**Targets:** Windows and Linux  
**Purpose:** Generate an independent, working Python desktop analytics reference application, with a comprehensive set of database-backed visual and interactive components that can be adapted by a developer or future LLM to a different analytical problem.

## 1. Scope and principles

Codex Usage Studio and Claude Usage Studio are reference implementations for the architectural pattern: local analytical storage, separation of data acquisition from accounting and reporting, common filtering, Tk desktop charts, detail views, settings, CSV export, and independent deployment. Their provider-specific parsing, token math, prices, and quotas are not generic blueprint features.

Power BI is a reference for interactive analytical controls and visual behavior only. This project is not a BI platform or a clone of Power BI. No drag-and-drop authoring engine, expression language, query designer, or arbitrary user-authored report builder is required. Dashboard composition occurs in developer-owned Python code. Layouts can resize responsively; future applications may add user-configurable layouts separately.

The generated app is a fully functioning reference, **not** a bundle of disconnected chart snippets. Every demonstration visual queries the sample relational database through the same architecture. Controls operate on actual filters, calculations and queries. Every included component has source, a usage example, component documentation and tests appropriate to its responsibilities. Synthetic data must be unmistakably identified. Neither ABS nor an AI provider is required at runtime.

Keep the blueprint more substantial than the existing Python Tkinter starter, but avoid a custom framework that obliges generated projects to retain unnecessary features. A developer must be able to remove demo pages and replace the demo domain without breaking the application shell, database ports or component library.

## 2. Technology and dependency decisions

| Area | Proposed design |
|---|---|
| Runtime | Python 3.12+; verify on Python 3.12 and 3.13 or the supported interpreter versions declared by the release |
| Desktop shell | Tkinter/ttk; conventional native desktop window, layout and keyboard navigation |
| Charts | Matplotlib embedded through its Tk backend; reusable interaction adapters for selection, hover and redraw |
| Custom visuals | Tk Canvas for radial/bullet gauges, sparklines, KPI cards and lightweight indicators where appropriate |
| Persistence | SQLite 3.38+ by default, app-owned data; no dependency on the ABS databases |
| Portable query layer | SQLAlchemy Core (not an ORM requirement); typed repository interfaces shield services from connection, SQL and dialect details |
| Schema evolution | Versioned migration runner with explicit backend-specific migration implementations where needed; migration ledger, backup and rollback/recovery policy; do not assume DDL is transactional on every backend |
| Background work | Standard library threading, queue and cancellation tokens; Tk updates exclusively on UI thread |
| Exports | Standard library CSV with explicit encodings, units, filter context and spreadsheet formula-injection handling |
| Tests | Standard library unittest plus native Tk integration tests; deterministic synthetic fixtures |
| Packaging | Source launchers for each OS; optional native PyInstaller onedir distribution only when separately enabled and verified |

SQLAlchemy Core is proposed because it reduces SQL parameter and common query syntax differences without requiring a full enterprise ORM. Matplotlib provides mature plotting primitives and avoids having to hand-build every graph. Both are proposed dependencies, not yet version-pinned or audited. Before implementation, verify current licenses, direct/transitive requirements, supported Python versions and security posture. Favor permissive licenses, offline operation after setup, and minimal dependency count. Do not introduce a browser, server, telemetry, commercial service or mandatory network access.

## 3. User experience

### 3.1 Application shell

A window with persistent side navigation, toolbar, main dashboard region and status strip. Native layout managers and resizable panes; avoid absolute positioning. Support keyboard navigation and focus visibility, readable scaling, light/dark palettes and explicit labels in addition to hue. Use a default reference viewport around 1440×900 and verify a smaller 1024×768 desktop layout without clipping or inaccessible actions. Avoid horizontal scrolling of the whole window; allow tables and galleries to scroll locally.

Navigation:

1. **Overview** — executive summary, trends, composition, gauges and exceptions.
2. **Trends** — time-series exploration and time granularity controls.
3. **Comparisons** — category, site and asset comparisons.
4. **Distributions** — histogram, box plot, scatter, heatmap and correlations.
5. **Performance** — utilization, progress, thresholds and target comparisons.
6. **Records** — sortable, searchable, paged underlying records and details.
7. **Data quality** — provenance, completeness, rejected rows, missing periods and import diagnostics.
8. **Component gallery** — working examples of all component types, with access to their source/documentation.
9. **Settings** — palette chooser when applicable, display preferences, dataset actions and storage information.

Shared filter bar: date range (inclusive local calendar dates), site and asset type multi-select, asset search, metric and grouping choices where appropriate, reset/clear selection, refresh and CSV. Display active selection and clear it independently of global filters. Explain filtering scope with compact labels. Disable inapplicable controls rather than silently ignoring them. The status strip shows synthetic dataset label, last successful refresh, result count and errors when applicable.

### 3.2 Reference layouts (schematic, not screenshots)

**Overview**

```text
┌───────────────────────────────────────────────────────────────────┐
│ Operations Analytics | Date from/to | Site ▾ | Type ▾ | Reset ↻  │
├─────────────┬─────────────────────────────────────────────────────┤
│ Overview    │ Total output   Availability  Avg utilization  Cost  │
│ Trends      │  [4,800]       [94.2%]       [78.1%]        [$...]  │
│ Comparisons │ ┌─────────────────────────┐ ┌─────────────────────┐ │
│ Distribution│ │ Output and downtime     │ │ Utilization gauge   │ │
│ Performance │ │ over time (line)        │ │  actual / target     │ │
│ Records     │ └─────────────────────────┘ └─────────────────────┘ │
│ Quality     │ ┌──────────────────┐ ┌────────────────────────────┐ │
│ Gallery     │ │ Cost by category │ │ Output by site (bar)        │ │
│ Settings    │ │ (donut)          │ │ Select bar to filter       │ │
│             │ └──────────────────┘ └────────────────────────────┘ │
│             │ Exceptions and record drill-through                │
├─────────────┴─────────────────────────────────────────────────────┤
│ Synthetic data | Filters: 2 | Refresh complete                    │
└───────────────────────────────────────────────────────────────────┘
```

**Trends and detail**

```text
┌───────────────────────────────────────────────────────────────┐
│ Date from/to | Granularity: Day / Week / Month | Metric ▾      │
├───────────────────────────────────────────────────────────────┤
│ Time series · selectable points · legend toggles · hover      │
│ Range selection/zoom                  Selected period: May 8  │
├───────────────────────────┬───────────────────────────────────┤
│ Daily/weekly comparison   │ Records for selected period       │
│ Stacked bars              │ Site | Asset | Output | Downtime  │
│                           │ ...                               │
└───────────────────────────┴───────────────────────────────────┘
```

**Distributions and performance**

```text
┌───────────────────────────────────────────────────────────────┐
│ Metric ▾ | Group ▾ | Threshold slider ──●──── | Clear selection│
├──────────────────────────────┬────────────────────────────────┤
│ Histogram / box plot         │ Scatter · select point       │
├──────────────────────────────┼────────────────────────────────┤
│ Heatmap · select cell        │ Target / actual bullet gauge  │
├──────────────────────────────┴────────────────────────────────┤
│ Filtered results and highlighted exceptions                  │
└───────────────────────────────────────────────────────────────┘
```

Values shown above are illustrative layout labels, not verified calculations or screenshots. Actual native screenshots must be captured and checked at implementation time.

## 4. Visual component catalog

Each component takes typed chart-ready data plus a presentation configuration. No component knows SQL, table names, the demo domain or database connection. Define explicit unit/formatting, empty-state, missing-state, tooltip and selection contracts. Include a gallery page plus representative integrated dashboard use.

| Component | Example dataset/query | Interaction or teaching objective |
|---|---|---|
| KPI card | Total output, total cost, availability, event count | Current/prior comparison; absolute and percent differences with zero-baseline handling |
| Sparkline | Daily output by selected asset/site | Compact trend; explicit missing periods |
| Line chart | Daily/weekly/monthly output | Legend toggles, hover, click period, selected date range |
| Multi-series line | Output by site | Toggle series, shared time axis, distinct series styles |
| Area chart | Output over time | Fill and baseline; honest handling of missing values |
| Stacked area | Output by asset type over time | Composition and total; forbid invalid negative stack semantics |
| Vertical bar | Output per site | Click category; cross-filter other visuals |
| Grouped bar | Actual vs target by site | Comparison with stable category ordering |
| Stacked bar | Downtime minutes by reason and site | Select segment, retain category and series identifiers |
| 100% stacked bar | Downtime reason proportions | Normalize within category; zero denominator is unavailable |
| Horizontal bar | Highest-cost assets | Ranking, scroll or top-N limit, drill to asset |
| Pie/donut | Cost share by category | Select slice; show amount and percent; use for nonnegative proportions only |
| Scatter | Utilization vs cost per asset/day | Hover record identifiers, click point, select subset |
| Histogram | Daily output distribution | Configurable bin width/count; selection filters source values |
| Box plot | Downtime by asset type | Quartiles, median, whisker rule and outliers documented |
| Heatmap | Day of week × hour event count | Cell selection maps to both dimensions; discrete legend |
| Waterfall | Planned vs actual output variance by site | Signed contributions and reconciled endpoints |
| Treemap | Cost grouped by site and asset type | Select nested category; size proportional to nonnegative measure |
| Radial gauge | Actual utilization against configured bounds | Needle/arc, threshold bands, actual and target labels, out-of-range behavior |
| Bullet gauge | Output vs target | Comparative bar and target marker with semantic bands |
| Progress bar | Actual output ÷ planned output | Display over-target actual even when drawing is capped |
| Status indicator | Assets exceeding downtime threshold | Label, icon/shape and color; no color-only interpretation |
| Data table | Filtered paged operational records | Search, stable sort, page size, row selection, export and detail |
| Summary/pivot-style table | Site × month totals | Group/summarize, subtotal and grand total reconciliation |

Implement all rows as working v1 component examples, using Matplotlib primitives or simple Canvas components. A map is not essential to this domain and would introduce geographic data and projection dependencies; reserve it for a later domain-specific extension rather than include a fake map or promise a universal map library. Do not add unsupported 3D or animated visuals merely for catalog breadth.

## 5. Interactive control catalog and event patterns

| Control | Functional demonstration |
|---|---|
| Single-date calendar | Select a day for hourly event analysis |
| Date range (editable start/end and calendar selector) | All applicable charts and tables query the chosen interval; validate start <= end |
| Preset date periods | Last 7/30 days, current month relative to dataset reference date; label that date |
| Slider | Downtime threshold; preview label as dragged, debounce expensive query |
| Range slider | Filter scatter/histogram by utilization range; enforce ordered endpoints |
| Numeric entry/spinbox | Top N assets or histogram bin count with validation |
| Single-select dropdown | Choose measure or time granularity |
| Multi-select list/dropdown | Select multiple sites or asset types; distinguish no restriction from explicitly empty selection |
| Search entry | Case-insensitive asset search through the repository; bounded input |
| Checkboxes | Show comparison or category series; display whether it changes data scope or only visibility |
| Radio or segmented controls | Choose actual / target / variance view |
| Tabs | Switch compatible views without losing relevant filters |
| Splitter and resizable panels | Adjust chart vs record area; persist layout only if useful |
| Legend toggle | Presentation-only visibility change; do not silently change totals |
| Chart mark/point selection | Cross-filter compatible visuals through normalized selection keys |
| Table click/double-click/Enter | Select record or open a detail page; back preserves filters |
| Reset/refresh/export buttons | Explicit reset, refresh current query, filtered CSV export |
| System feedback | Busy indicator, cancel where practical, no data, errors, selected state and stale-result label |

### State and interaction contract

- Immutable `FilterState` includes date range, site IDs, asset type IDs, search, numerical bounds and page-specific dimensions. `ViewState` includes metric, granularity, sorting, paging, chart visibility and transient selection.
- Separate global filters, drill-down context and purely visual preferences. Effective query = global filters AND compatible local constraints AND applicable cross-filter selection. Ignore a chart's own selection dimension only when deliberately rendering alternative categories; document this behavior. Prefer visible selections rather than implicit filter changes.
- Chart emits semantic selection (e.g., `site_id=3`, not pixel coordinate or visible label). Controller validates compatibility, updates state, and requests a dashboard snapshot. Never have chart A call chart B or write SQL.
- Date ranges use documented local calendar boundaries translated to UTC half-open timestamp intervals for event queries. The reporting timezone is explicit; ambiguous DST hours retain offsets. The daily facts use their documented business-date convention.
- Each request carries a monotonically increasing revision. Debounce changes (~200 ms starting setpoint), coalesce pending requests, cancel cooperatively where practical, discard stale responses, and guarantee that a late query cannot overwrite a newer state.
- All visuals for one dashboard revision use a consistent read snapshot. Update rendering coherently; preserve last good results with a stale/error banner when refresh fails. Never report query failure as zero.
- Worker threads own their database connections. UI receives immutable results through a queue; Tk schedules consumption via `after()`. Dispose callbacks and workers safely on exit.
- Table/widget focus is preserved as appropriate. Reset clears both global filters and selection, refresh preserves valid filters; document precise behavior.

## 6. Synthetic domain and relational data model

Use a coherent, fictional **operations and equipment analytics** domain. It is generic enough to demonstrate units, dates, targets, transactions, categories, joins, grouping, distributions and drill-through without embedding AI usage or proprietary business rules. It is a replaceable demonstration, not an imposed schema for new projects.

| Table | Grain/key | Important attributes |
|---|---|---|
| site | One site, site_id PK | Unique site_code, name |
| asset_type | One type, asset_type_id PK | Code, display name |
| asset | One asset, asset_id PK | site_id FK, asset_type_id FK, unique asset_code, commissioning date |
| asset_day | One asset + local business date, composite PK | Scheduled and running minutes, actual output units, planned output units |
| downtime_reason | One reason, reason_id PK | Code, description |
| downtime_event | One event, event_id PK | asset_id FK, UTC start, duration minutes, reason_id FK, local reporting-date association |
| cost_category | One category, category_id PK | Code, name |
| cost_event | One incurred cost, cost_id PK | asset_id FK, UTC timestamp, category_id FK, amount in integer cents, currency |
| source_import | One import attempt, import_id PK | Source label, hash, timestamps, status, row counters |
| import_issue | One diagnostic, issue_id PK | import_id FK, row number, severity, error code, safe message |
| schema_version | One migration entry | Version, application time, checksum |

Use dates and timestamp representations through the adapter; no SQLite-specific date strings assumed by domain services. Store money as integer minor units in the demonstration, aggregate using integer-safe arithmetic and convert to Decimal for display. Default currency USD; do not total mixed currencies. Keep counts integral, rates dimensionless, minutes explicit, and unavailable values nullable. Enable FK enforcement on SQLite connections. Index fact dates, asset IDs, event timestamps and selected compound query paths. Read query plans against a representative fixture before adding indexes. Avoid unnecessary denormalization.

Seed deterministic demonstration data with a fixed anchor date, reproducible random seed and generator version. Proposed default: 4 sites, 4 asset types, 24 assets, 365 days (8,760 complete asset/day combinations before intentionally omitted observations), plus variable event and cost records. Include plausible seasonality, outliers, zero-output days, missing daily records, tied categories and multiple cost events per day. Seed only a newly created demo database or explicit disposable sample; never overwrite real data or silently reseed an existing database. Synthetic records and imports are clearly labeled.

Separate tiny exact test fixture from rich gallery data. Example for one date and two assets:

| Asset | Scheduled min | Running min | Actual units | Planned units | Cost cents |
|---|---:|---:|---:|---:|---:|
| A | 480 | 360 | 80 | 100 | 1250 |
| B | 240 | 216 | 120 | 100 | 2750 |

Expected total output 200, planned output 200, attainment 100%, availability 576/720 = 80%, downtime 144 minutes (with corresponding complete downtime events in fixture), cost $40.00 and cost/unit $0.20. Filtering to A produces 80 units, 80% attainment, 75% availability, 120 minutes downtime and $12.50 cost. Add multiple event rows to test aggregation without fan-out. Use separate tests for missing observations, zero denominators, duplicate input, multiple dates, local time boundaries, rounding and negative adjustments (if allowed).

### Metric definitions and query discipline

- Output: sum of actual units over available daily rows.
- Target attainment: sum(actual) / sum(planned), NULL when no valid denominator. Planned targets on missing observations must be modeled separately if the chosen domain requires complete planned coverage; never silently assume missing records are zero.
- Availability: sum(running minutes) / sum(scheduled minutes); weighted ratio, not average of per-row ratios.
- Downtime: sum of attributed event duration; compare to scheduled minus running only where event coverage and definitions permit. Hour-level duration analysis must split events across intervals if needed; basic heatmap uses event start counts clearly labeled.
- Cost: sum of cost rows over selected scopes; cost per unit = matching-scope cost / output, NULL for zero output. Variance = actual - planned, with signed units.
- Coverage: expected asset-day observations vs observed (derive eligible assets/dates using documented commissioning rule); distinguish missing, zero, filtered and not applicable.
- Prior-period comparisons use the same filter dimensions and defined duration/calendar rule; prior zero or absent makes relative change unavailable; still show absolute difference when both values are defined.
- Aggregate separate fact tables independently at the required grain before joining or composing: never join raw cost and downtime rows to daily facts then sum duplicated daily output.

## 7. Application architecture and relational portability

Dependencies point inward:

```text
Tk shell / dashboard pages / controls / chart components
                  │ UI event / typed snapshot
                  ▼
Controllers + FilterState + Presentation adapters
                  │
                  ▼
Application services (analytics, import, export, settings)
                  │
Domain metric definitions / typed repository protocols
                  │
                  ▼
SQLAlchemy Core repository implementations
                  │
Connection factory / transaction policy / migration runner
                  │
                  ▼
SQLite (v1)        PostgreSQL or SQL Server (future adapter)
```

No database access in widgets. Domain and service modules must not import Tk, Matplotlib or SQLAlchemy. SQLAlchemy Core expressions and SQL dialect choices reside under infrastructure data access. Repositories expose business-focused typed results rather than arbitrary SQL execution or an ORM object to UI. Inject concrete repositories at a composition root. Example interface:

```python
class AnalyticsRepository(Protocol):
    def dashboard_snapshot(self, query: AnalyticsQuery) -> DashboardSnapshot: ...
    def filtered_records(self, query: RecordsQuery) -> RecordPage: ...
    def record_detail(self, record_id: RecordId) -> RecordDetail | None: ...
```

Those names are designs, not shipped APIs. Typed DTOs carry stable IDs, units, data coverage, null semantics and results; paging and sort field enums are validated. Repository queries are parameterized and sort/group columns are allowlisted. Explicit SQL dialect helper functions handle date bucketing, case-insensitive search and any differing expressions. Avoid SQLite-specific `PRAGMA`, `strftime`, upsert syntax, rowid, SQLite connection types or path assumptions outside the SQLite implementation.

Configure backend through app-owned configuration/environment at composition root. SQLite uses a local file and SQLite-only operational settings (foreign keys, WAL where appropriate, busy timeout). Backend migration targets are explicitly chosen; do not claim migrations or locking semantics are automatically portable. Consistent snapshot reads and transaction handling must be implemented for each backend. Keep credentials outside tracked setup and logs; future server providers must have connection timeout, TLS/authentication and least privilege according to deployment needs.

**Backend replacement procedure:** implement/configure a new engine/driver; provide schema migrations and dialect-specific expressions; run repository contract tests against that actual backend; verify numerical agreement, date semantics, transactions, pagination, concurrency, backups and error handling; then switch composition configuration. UI, visual components and domain metric APIs should remain unchanged. For v1, only SQLite is delivered and native-tested; SQL Server/PostgreSQL adapters are extension pathways, not advertised working backends. Include an in-memory fake repository to test services and UI controller independently; SQLite integration tests must exercise actual SQL.

## 8. Data lifecycle, settings and safety

- On first run, initialize a separate app-owned SQLite file, apply checked migrations and populate demonstration data. App storage identity derives from generated project identity, not the blueprint name alone; no shared state between unrelated generated projects. Document location and optional explicit data directory.
- App settings are separate from analytics data and saved atomically. Preserve selected palette and window layout, settings and safe defaults. Do not persist secrets or raw personal data in demo fixtures.
- Include a small working CSV import example for the domain: file preview, typed validation, reversible/transactional import and duplicate policy using stable source keys. Data quality reports counts and reasons. Read-only source files; never modify imports. Explicitly define rejected row behavior (reject entire batch by default, present validation details). Repeat import must not inflate totals; same-file hash is a supplemental check, not the sole record-level identity mechanism. No network ingestion required for v1.
- Provide refresh and a documented sample reset that affects only designated demo data after confirmation. Support backup before migration; use SQLite online backup for live database rather than copying WAL files.
- Data quality distinguishes no records, missing data, invalid input, excluded records and actual zero values. Chart empty state offers a clear filter-reset action where appropriate.
- CSV exports current filtered records and current dashboard aggregates with explicit column headers, units, timezone, grouping and filter context. Metadata may be in a separate sidecar to keep the CSV machine-readable. Prevent accidental executable spreadsheet formulas in untrusted text fields. Do not include secrets.

## 9. Proposed project tree

```text
blueprint.json
blueprint-metadata.json
schema.json
README.md
CHANGELOG.md
examples/
  default.json
  alternate.json
templates/
  README.md
  AGENTS.md
  DESIGN.md
  TASK.md
  HANDOFF.md
  pyproject.toml
  requirements-runtime.txt
  requirements-build.txt
  launch-windows.bat
  launch-linux.sh
  src/__PROJECT_ID__/
    __main__.py
    bootstrap.py
    domain/
      entities.py
      metrics.py
      analytics_models.py
      filter_state.py
      ports.py
    application/
      analytics_service.py
      import_service.py
      export_service.py
      settings_service.py
    infrastructure/
      data/
        engine.py
        schema.py
        migrations/
        sqlite_repository.py
        query_helpers.py
        dialects/
      demo/
        seed.py
        example_import.csv
      settings.py
      paths.py
    ui/
      app.py
      controller.py
      dashboard_state.py
      scheduler.py
      theme.py
      components/
        charts/
        gauges/
        indicators/
        tables/
        controls/
      pages/
        overview.py
        trends.py
        comparisons.py
        distributions.py
        performance.py
        records.py
        quality.py
        gallery.py
        settings.py
    resources/
      default_palette.json
  docs/
    ARCHITECTURE.md
    COMPONENT-CATALOG.md
    DATA-DICTIONARY.md
    METRIC-DEFINITIONS.md
    DATABASE-PORTABILITY.md
    QUERY-AND-REPOSITORY-EXAMPLES.md
    INTERACTION-PATTERNS.md
    UI-LAYOUT-AND-THEMING.md
    IMPORT-EXPORT.md
    MIGRATIONS.md
    CUSTOMIZATION-GUIDE.md
    TESTING.md
    LICENSE-INVENTORY.md
  tests/
    unit/
    integration/
    contracts/
    native_gui/
  scripts/
    verify_demo.py
    measure_queries.py
```

Final file names and manifest rules follow actual ABS validators. The tree is a proposed logical organization, not a prescription that every control requires a separate module. The root `AGENTS.md` describes architecture, safe extension, tests, dependency policy and sample removal. Include meaningful docstrings/type hints, documented units and examples; comments explain non-obvious logic, not merely repeat code.

## 10. ABS integration and palette compatibility

Follow the published ABS contract v1, not a ChatGPT artifact-template skill. Root package is importable as a folder or ZIP without extra wrapper. Use `blueprint.json`, `schema.json`, `blueprint-metadata.json`, and `templates/`. Use supported identifier replacement `__PROJECT_ID__` and explicit render rules; keep non-template code byte-exact. Do not introduce new ABS schema, special-case generation paths or modify existing blueprint versions. Validate against the currently installed ABS implementation; documentation may retain historical governance language, but preserve the current simple import → generate workflow.

Proposed metadata: name Python Interactive Analytics Studio, category Python Desktop, platforms Windows/Linux, technologies Python, Tkinter, Matplotlib, SQLite, SQLAlchemy; keywords dashboard, analytics, visualization, gauges, cross-filtering, relational database, offline, data quality, reporting. Include concise generation instructions and prerequisites. Default generated project must be runnable from source with both OS launchers after documented environment setup; dependency installation is explicit rather than hidden in the generator. Keep blueprint authoritative package in the user's ABS SQLite library after import. Exported ZIP is transport, not an alternative authoritative store.

Use the existing ABS palette manifest capability to emit a project-local JSON bundle at an unused valid path. Require common semantic roles and actual foreground/background contrast pairs as specified by ABS. Derive chart series colors and semantic bands from optional palette roles when supplied; consistent fallbacks, contrast, markers, line styles and hatching distinguish series. Matplotlib and Canvas consume the same resolved theme. Zero selected palettes uses blueprint default without picker; one applies supplied palette without picker; multiple starts at selected default and provides only selected palette choices, persists valid ID and falls back safely. Test restart and theme switching on all visual component families, including chart text, tooltips, ticks, selected marks and table rows. Do not hard-code dark-only chart colors.

Keep the options schema intentionally small: the full reference is the default. Avoid a menu of dozens of chart checkboxes, build-time feature permutations and a complex wizard. Developers can compose/remove pages in source. Consider a single seed/demo-data option only if it improves real workflows without undermining default runnable examples; no seed-less configuration should remove access to source or gallery implementations.

## 11. Guidance for the next LLM or developer

The customization guide must show one complete vertical slice:

1. Choose the new domain and define meaningful measures, units, dimensions, grain and missing-data rules.
2. Replace or extend the sample schema through migrations and new repository queries. Retain the repository/service boundary.
3. Define typed query and result DTOs, use tested portable expressions and add a deterministic fixture.
4. Reuse a component (e.g. time-series line) by mapping domain results to its component input, not by copying SQL into its rendering method.
5. Add a dashboard page composed of existing controls, KPIs and visualizations. Register its controller and selection mapping.
6. Connect a slider and date range to FilterState; add chart-selection cross-filter and table drill-through. Handle empty/error/loading states.
7. Add unit, repository contract and native interaction tests; verify on the target platform.
8. Remove demo-specific menus, seed actions and domain code not needed in the real app; keep framework and component documentation relevant.

For every component include: purpose, screenshot from actual rendered demo, source file/class, public constructor or factory signature, data-shape example, supported configuration, events emitted, query/provider example, embedded dashboard example, theme behavior, empty/missing handling and test references. Include examples of adapting one chart to a second unrelated mock domain without changing the visual class. Provide a source-code map so a fresh coding session can locate the right files quickly.

## 12. Verification and acceptance matrix

Implementation is not complete just because screenshots look plausible.

| Verification | Required evidence |
|---|---|
| Package and import | Validate exact contract, import ZIP/folder into disposable ABS library, verify manifest/digest/metadata, generate new independent project via ordinary workflow |
| Fresh launch | Run both platform launchers from outside project root; verify first-run DB, migrations, sample seed, no dependency on ABS |
| Component coverage | Every catalog component renders from fixture-backed relational query; check empty, nonempty and missing cases; actual native screenshots |
| Correct calculations | Exact test fixture reconciliations including multiple fact rows, weighted ratios, thresholds and zero/missing data |
| Control behavior | Each listed control has at least one automated or native demonstrated interaction and expected query/value change or documented presentation-only effect |
| Cross-filter | Choose site bar, see KPI/donut/table values agree; clear selection restores previous global scope; click heatmap cell and drill through with matching dimensions |
| Drill-down | Chart mark/table selection opens corresponding details; back retains valid filters; data matches selected data keys |
| Time filters | Inclusive UI dates, half-open UTC ranges, week/month boundaries, DST cases and prior-period comparison |
| Data safety | Reject malformed CSV or roll back; repeat import idempotent, foreign keys, migration backup/recovery and source unchanged |
| Database boundary | Fake repo test, SQLite integration tests, dependency checks that UI contains no SQL and domain has no UI/SQLAlchemy imports; backend migration guide reviewed |
| Async and responsiveness | Rapid filter revisions, stale result rejection, cancellation/error handling, no UI updates off main thread, clean shutdown |
| Performance | Measure with default fixture and an enlarged deterministic dataset; report hardware, sizes, cold/warm query times and memory. Proposed target under 500 ms for representative warm queries on documented hardware; adjust only with evidence, never hide failures |
| Palettes | Generate zero/one/multiple choices; verify exact assigned palette, contrast, component rendering, chooser, restart and fallback |
| Layout/accessibility | Native Windows/Linux at default and smaller desktop sizes; scaling, keyboard navigation, selection, readable legends and no unwanted clipping |
| Export | Reconcile row counts and aggregate data to same filtered snapshot; verify CSV encoding/formula protection |
| Independence | Generate two projects with distinct identities; demonstrate separate data/settings, source launch and no conflict |
| Ownership | Preserve existing repository ownership/permissions; generated files readable and stageable by owner's normal Windows account; report if normal-account verification is unavailable |
| Release fidelity | Build reproducible importable ZIP; check archive contents, no credentials/caches/runtime DB; validation, generated tests, results and limitations recorded |

Suggested implementation sequence:

1. Establish skeleton, package contract, palette wiring and DB/repository/fixture contracts.
2. Build shared filter/controller/background-query flow and complete Overview vertical slice.
3. Implement remaining visuals and integrated dashboards, gallery, controls, detail navigation and data quality.
4. Complete CSV import/export, migration/backup and portability documentation.
5. Verify every component and interaction, collect native screenshots, measure performance and regression-check current ABS workflow. Package only after evidence passes.

No changes to the original Codex Usage Studio, Claude Usage Studio or existing ABS blueprints are authorized by this design. No implementation or testing has occurred yet. Proposed technology choices, names, sample domain, and performance target remain design decisions for owner review.

## 13. Design references

- [Codex Usage Studio](https://github.com/guardst7/codex-usage-studio), especially its architecture and accounting documentation.
- [Claude Usage Studio](https://github.com/guardst7/claude-usage-studio), especially its reusable-component design mapping and architecture.
- [ABS blueprint contract](https://github.com/guardst7/application-blueprint-studio/blob/main/docs/blueprint-development/BLUEPRINT-SPECIFICATION.md).
- [ABS palette authoring standard](https://github.com/guardst7/application-blueprint-studio/blob/main/docs/blueprint-development/PALETTE-AUTHORING-STANDARD.md).
- [Current Python Tkinter starter guide](https://github.com/guardst7/application-blueprint-studio/blob/main/blueprints/python-tkinter/README.md).

The ABS public repository documents were reviewed for alignment on this design turn. The installed local ABS version and generated package behavior will need direct verification during implementation.
