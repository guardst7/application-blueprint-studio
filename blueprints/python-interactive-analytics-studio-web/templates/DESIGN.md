# Web analytics studio design

The desktop analytics studio supplies the operations domain, fixture, aggregation rules, and chart-ready models. The Python Web Application blueprint supplies the Flask application factory pattern, Waitress launch, request protections, and generated palette adapter. This project runs independently from source with a project-local Python environment and database.

| Layer | Responsibility |
| --- | --- |
| `domain.py`, `application.py` | Immutable query state, totals and prior period, stable record ordering, coverage, CSV validation. |
| `infrastructure/` | SQLite and SQLAlchemy Core, versioned migrations, deterministic seed, atomic writes and request-local connections. |
| `query.py`, `routes.py` | Validate URL inputs, render one coherent read snapshot, confirm dataset operations, and package CSV with matching context. |
| `visuals/`, `templates/`, `static/` | Prepare typed chart-ready data, render accessible browser controls and tables, and draw interactive charts on canvas. |
| `web.py`, `server.py` | HTTP app factory, loopback listener, request bounds, session-bound form confirmation, logging and graceful shutdown. |

Shared filters and semantic chart selection are encoded in the URL. An explicit form submission or chart selection creates a single browser navigation and a new SQLite read snapshot. Browser navigation handles request replacement and back history. Selection applies to all workspaces and exports until cleared. Legend controls alter visibility in the current chart without changing query totals. Trend brushing filters the complete selected period. Scatter brushing applies numeric availability and cost bounds to all eligible observations in the current base scope, including points outside the visual sample.

Import parses at most 4 MiB, accepts up to 20,000 observations, and holds up to eight previews in memory for ten minutes. A form token binds the preview to the browser session. Confirming consumes the preview and revalidates against SQLite in its write transaction. A competing write can cause a rejection, which is recorded for diagnosis. Restart requires a new preview. Database changes are transactional.

The web adaptation uses a responsive grid, locally scrollable tables, browser date controls, and browser navigation history. Display scale and palette selection are stored per project ID, mount and origin. Optional chart roles apply when distinct and at least 3:1 against the surface. Readable light or dark chart colors fill missing or unsuitable roles. Local charts and scripts ship in the source package. The server binds to loopback and accepts same-origin interactions.
