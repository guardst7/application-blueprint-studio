# Python Interactive Analytics Studio 1.0.0 verification

**Outcome · PARTIAL.** The sealed ZIP and generated application passed Windows verification. Native Linux and CPython 3.12 execution remain pending. The enlarged full-scope dataset exceeded the proposed 500 ms warm-query target.

## Artifacts and fidelity

| Artifact | Evidence |
| --- | --- |
| [Blueprint source](../../../blueprints/python-interactive-analytics-studio) | ABS contract v1, empty options schema, discovery metadata, deterministic builder, standalone source templates and documentation |
| [Importable version 1.0.0 ZIP](../../blueprints/python-interactive-analytics-studio-1.0.0.zip) | 100 package entries. ABS digest `fc838521af2c9ffaf2ad3bc6da98e880d0c1e1ab5d845d4a394e2b4ee51ed36e`. ZIP SHA-256 `ffbda0ee9357cc69f369b4b57c4001d24588d4e282a8b2495187f51654fee495`. |
| [Generated Operations Analytics reference](../../examples/operations-analytics-reference-1.0.0.zip) | 84 files, including generated ABS provenance. SHA-256 `1220c1ba3b37543220613fa4b7cdfc143f16e00205a957676a1f707cabe38924`. |
| [Live screenshots](../../../blueprints/python-interactive-analytics-studio/templates/docs/SCREENSHOTS.md) | 33 native window captures, including all workspaces, all gallery entries and the smaller viewport |

Two independent builds produced the same ZIP bytes. The isolated library's sealed ZIP export was byte-identical and preserved the Linux launcher mode. Discovery metadata resolved under the ordinary CLI. CLI plan and create generated configurations with zero, one and two palettes. The native ABS wizard discovered version 1.0.0 by its manifest and generated the downloadable reference using its normal generation check. Application and blueprint databases for this verification were separate, disposable stores. The checkout's operational ABS library was outside all imports and generation tests.

After owner authorization, the final ZIP was imported into the operational `db/blueprints.db` used by the checkout launcher. Version row 14 matches the published digest, the discovery metadata is present, and the schema 4 database check passed.

The Windows ABS directory loader returned `source-changed` for the authoring folder in the sandbox and under the normal Windows account. Use the sealed ZIP for import. The folder issue also appears in the existing Tkinter checkpoint.

## Workspaces and controls

Overview, Trends, Comparisons, Distributions, Performance, Records, Data quality, Component gallery and Settings all use the standalone application repository. The brief describes 23 visualization types. Its detailed table enumerates 24 entries, including separate line and multi-series entries and both table types. All listed entries are implemented.

| Family | Implemented components |
| --- | --- |
| Time series | Sparkline, line, multi-series line, area and stacked area |
| Comparison | Vertical, grouped, stacked, 100% stacked and horizontal bars |
| Composition | Pie/donut, waterfall and treemap |
| Distribution | Scatter with Pearson correlation, histogram, box plot and heatmap |
| Performance | Radial gauge, bullet gauge, progress bar and status indicator |
| Summary and records | KPI card, data table and summary/pivot table |

The [component catalog](../../../blueprints/python-interactive-analytics-studio/templates/docs/COMPONENT-CATALOG.md) lists measurement units, query mappings, API inputs, selection keys, missing-value behavior and one native capture for each entry. The [control inventory](../../../blueprints/python-interactive-analytics-studio/templates/docs/INTERACTION-PATTERNS.md) covers both calendars, editable date ranges and presets, threshold and ordered range sliders, histogram bins and Top N spinboxes, dropdowns, site/type multiselect, asset search, checkbox and radio controls, tabs and splitter, legend and mark interactions, table keyboard and paging, reset/refresh/cancel, and record or aggregate CSV export.

## Verified on Windows

Windows 11 x64, CPython 3.13.3, Tk 8.6.15, SQLite 3.49.1.

- [Generated project tests](generated-tests.txt) passed all 13 cases. Exact SQLite fixtures reconciled 200 actual units, 80% weighted availability, 144 downtime minutes and USD 40.00, with multiple independent fact rows and two DST-repeated hours. Tests also cover current/prior, bins and bridge reconciliation, missing and zero observations, zero denominators, site/date/metric filters, empty and invalid requests, cancellation and stale revisions.
- SQLite initialized 8,709 observed asset-days out of 8,760 expected. CSV preview, rejection, duplicate prevention, accepted import, reversal, source preservation, export and its context sidecar passed. The migration suite checked foreign keys, a real online backup, schema upgrade, checksum rejection and missing database recovery behavior.
- Live Windows Tk drove site-bar selection, interval drag, legend toggles, explicit empty site selection, asset search, calendars, presets, histogram bins, variance radio, comparison checkbox, ordered bounds, heatmap cohort and record activation, back, paging, sort, threshold, CSV preview/import/export and palette switching. File pickers and confirmation dialogs received test inputs. The gallery rendered each database-derived component. Light/dark viewpoints included 1440×865 and 1024×734. Default and single-palette native runs omitted the chooser. Multi-palette switching and restart used the generated palette snapshot and unavailable selection fallback logic.
- [Batch launcher evidence](windows-launchers.json) shows that the extracted reference ZIP and a separately generated project opened native windows from a different working directory, initialized both migrations and closed cleanly. A database mutation in the first data directory was absent from the second. Both settings files were persisted under their own project identity.
- ABS passed all 40 regression tests, both seed database checks, the native Tk test, and the native palette workflow. Only the new blueprint and the task/handoff records were changed.

## Performance and platform limits

| Scope | Observed asset-days | Cold read | Median of five warm reads | Traced Python allocation peak |
| --- | ---: | ---: | ---: | ---: |
| One year | 8,709 | 246.1 ms | 227.0 ms | 16.7 MB |
| Four years | 34,837 | 1,001.8 ms | 947.3 ms | 66.0 MB |

The measurements cover a complete service snapshot, including DTO conversion and record sorting. They exclude drawing, initialization and native memory outside Python's allocation tracing. The host used an AMD64 processor with 16 logical processors. [Raw timings](performance.json) · [Representative SQLite index plans](query-plans.json)

The pinned CPython 3.12 x64 wheel set resolved for Windows and Linux. Native CPython 3.12 and native Linux were unavailable for execution on this host. The tests used Windows CPython 3.13.3. Licensing, supported wheel versions, and the scoped Pillow advisory are recorded in the [dependency inventory](../../../blueprints/python-interactive-analytics-studio/templates/docs/LICENSE-INVENTORY.md). Source launchers are included for both platforms. Standalone binary packaging was outside this assignment.

## Reproduce

From the ABS root, set `PYTHONPATH=src` and use the ABS environment for `blueprints/python-interactive-analytics-studio/build_package.py --output UNUSED_ZIP` and `blueprints/python-interactive-analytics-studio/verify_package.py --archive ZIP --work UNUSED_PATH_OUTSIDE_ABS --palettes PALETTE_PACKAGE_DIRECTORY`. That palette repository must contain slate-blue-light and slate-blue-dark. The verifier creates its own library and three generated projects. Run `scripts/verify_demo.py --native` with the generated runtime requirements, optionally adding `--screens DIRECTORY` on Windows. For launcher and storage checks, use the same runtime interpreter with `blueprints/python-interactive-analytics-studio/verify_windows_launchers.py GENERATED_PROJECT_A GENERATED_PROJECT_B`. The [generated README](../../../blueprints/python-interactive-analytics-studio/templates/README.md) provides local setup.

ABS regressions were run with `PYTHONPATH=src;tests` using `python -m unittest discover -s tests -v`, `python db/verify_databases.py`, `python tests/native_gui.py` and `python tests/native_palettes.py`.

The working branch is `main`, based on `4f9ab2f`. The normal Windows account `seant` could read and stage all 101 deliverable paths in temporary Git storage. The real Git index and the pre-existing untracked blueprint design and example assets were preserved. The source changes remain uncommitted.
