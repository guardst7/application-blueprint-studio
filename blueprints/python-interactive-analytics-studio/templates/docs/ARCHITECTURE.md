# Architecture and source map

The package below `src/` is named by the generated project identifier. Relative imports keep the implementation independent of its generated name.

| Boundary | Implementation and responsibilities |
| --- | --- |
| Desktop | `ui/app.py` owns Tk and immutable query construction. `ui/controls.py` and `ui/theme.py` provide native controls and shared styling. |
| Visualization | `ui/visual_data.py` defines generic inputs. `ui/visuals.py` renders and emits keys. `ui/operations.py` maps the operations snapshot into those neutral inputs. |
| Services | `application.py` computes coverage, sorts and pages records, composes the snapshot, handles CSV, and owns background dispatch. |
| Domain and ports | `domain.py` defines frozen domain/query/result types, local-date boundaries, independent fact totals and the `AnalyticsRepository` protocol. |
| SQLite | `infrastructure/sqlite_repository.py` parameterizes queries and controls transactions. `schema.py` declares tables and migrations. `seed.py` generates deterministic data. |
| Composition | `bootstrap.py` combines components and injects storage. `infrastructure/settings.py` handles project identity and settings. |

A query revision carries filters, view state and semantic selection. The SQLite adapter reads current and prior facts and recent diagnostics in one explicitly begun transaction on a worker-owned connection. Application services derive typed outputs and visual projections on the worker. Tk consumes the latest response on the GUI thread. Every chart and table in a workspace is replaced as a group from that snapshot.

`SQLiteRepository._scope` selects eligible assets with SQLAlchemy Core and binds inclusive daily dates and UTC event bounds. It fetches the three fact streams independently via typed mapping. It intersects cohort-based predicates by asset-day identity in the adapter. `AnalyticsService.snapshot` computes sorted records, paging, coverage and totals. `ui/operations.py` contains mappings used by both dashboards and gallery. For larger datasets, move business-focused grouped queries and paging into the adapter while preserving the protocol's snapshot and denominator semantics.
