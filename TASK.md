# Implementation plan and tracker
Initial baseline: design ready for implementation; application and real blueprint not implemented. Complete tasks in dependency order. One coherent pass with testing and checkpoints; stop only on material blockers or decisions. Do not spend compute on backlog.

| ID | Work package | Exit evidence | Status |
|---|---|---|---|
| T00 | Inspect repo, preserve status, confirm project and branch; inventory Python/Tk/SQLite and local prerequisites | baseline, environment, Git plan | COMPLETE |
| T01 | Review delivered schemas/DBs, ADRs, contracts; run db verifier; validate JSON schemas; establish app packaging/config | no unresolved contract inconsistencies, tests reproducible | IN PROGRESS |
| T02 | Core domain, errors, services, SQLite repositories, migrations, app-data resolution, backup/recovery | unit + real SQLite negative/integrity tests | IN PROGRESS |
| T03 | Package parsing, validation, import, inventory, compare/export, certification/activation | fixture round-trip, invalid package, atomic import, immutable snapshot and lifecycle tests | IN PROGRESS |
| T04 | Setup schemas/defaults, declarative planning, template rendering and no-clobber staged publication, recovery/Git | deterministic outputs, failure/cancel and path tests | IN PROGRESS |
| T05 | Verification coordinator/authorization, platform evidence and certification gates | trusted fixture checks, blocked/fail/pass cases; bounded process runner | IN PROGRESS |
| T06 | Headless CLI and JSON response contract | CLI end-to-end tests, no-display run, exit codes | IN PROGRESS |
| T07 | Functional independent Python Tkinter reference project, then parameterized package | baseline features tested, executable starter; reviewed contract | NOT STARTED |
| T08 | Tkinter GUI screens/wizard using services, cancellation and recovery | real UI smoke tests, GUI/CLI plan equivalence | NOT STARTED |
| T09 | Build importable blueprint artifact, test generated projects on Windows/Linux, certify/activate on approved evidence | platform report, exact version/digest, license inventory, no false certification | NOT STARTED |
| T10 | Developer kit and independent contract fixture showing discovery without changing core | extension walkthrough and tests, complete documents | NOT STARTED |
| T11 | Build standalone ABS Windows/Linux artifacts; run full release gates and report remaining gaps | packaging, native runtime, full traceability, handoff | NOT STARTED |

## Rules for updating
Record commands, tool versions, exit codes and evidence paths. Status values: NOT STARTED, IN PROGRESS, BLOCKED, PARTIAL, COMPLETE; mark COMPLETE only with exit evidence. If Windows/Linux verification cannot run in current environment, retain BLOCKED/ PARTIAL and give exact native commands and consequence. No unapproved commits/pushes to remote. Treat the pristine databases as deliverable starting files, not operational fixtures to mutate.

## Implementation evidence

- Baseline was clean `main` at `a0ebd02` in `C:\Repos\application-blueprint-studio`. Local work is on `release-1-implementation`.
- Windows host uses Python 3.13.3, SQLite 3.49.1 and Tcl/Tk 8.6.15. A real Tk root opened and closed. WSL is unavailable on this host.
- `py -3.13 db/verify_databases.py` exited 0 and verified both delivered seeds on copies.
- With `$env:PYTHONPATH='src'`, `py -3.13 -m unittest discover -s tests -v` exited 0 with five repository tests, covering real SQLite lifecycle, maintenance exclusion, migration backup and rollback, corrupt recovery and transaction rollback.
- Windows testing tools are isolated in `.tools/python-windows` and were installed offline from `.tools/wheels-windows`. Neither directory is tracked.
- With `$env:PYTHONPATH='src;.tools/python-windows'`, `py -3.13 -m unittest discover -s tests -v` exited 0 with 12 tests. The additional cases directly exercise ZIP and directory fidelity, binary previews, version compare and delete, transactional rollback, immutable entries, strict schemas and rejection of unsafe names and archive entry types.
- The same command exited 0 with 19 tests after adding planning, authorization, verification, publication and CLI. Tests exercised real scoped Windows subprocesses, timeout and environment redaction, concurrent no-replace, deterministic tracked bytes, cancellation, a simulated journal failure after actual rename, evidence transfer and missing-platform blocking, and a headless entry point with no `tkinter` import. Synthetic fixture certification in disposable databases gives no production blueprint credit.
