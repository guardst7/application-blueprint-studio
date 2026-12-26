# Implementation plan and tracker
Initial baseline: design ready for implementation; application and real blueprint not implemented. Complete tasks in dependency order. One coherent pass with testing and checkpoints; stop only on material blockers or decisions. Do not spend compute on backlog.

| ID | Work package | Exit evidence | Status |
|---|---|---|---|
| T00 | Inspect repo, preserve status, confirm project and branch; inventory Python/Tk/SQLite and local prerequisites | baseline, environment, Git plan | COMPLETE |
| T01 | Review delivered schemas/DBs, ADRs, contracts; run db verifier; validate JSON schemas; establish app packaging/config | no unresolved contract inconsistencies, tests reproducible | COMPLETE |
| T02 | Core domain, errors, services, SQLite repositories, migrations, app-data resolution, backup/recovery | unit + real SQLite negative/integrity tests | COMPLETE |
| T03 | Package parsing, validation, import, inventory, compare/export, certification/activation | fixture round-trip, invalid package, atomic import, immutable snapshot and lifecycle tests | COMPLETE |
| T04 | Setup schemas/defaults, declarative planning, template rendering and no-clobber staged publication, recovery/Git | deterministic outputs, failure/cancel and path tests | COMPLETE |
| T05 | Verification coordinator/authorization, platform evidence and certification gates | trusted fixture checks, blocked/fail/pass cases; bounded process runner | COMPLETE |
| T06 | Headless CLI and JSON response contract | CLI end-to-end tests, no-display run, exit codes | PARTIAL |
| T07 | Functional independent Python Tkinter reference project, then parameterized package | baseline features tested, executable starter; reviewed contract | COMPLETE |
| T08 | Tkinter GUI screens/wizard using services, cancellation and recovery | real UI smoke tests, GUI/CLI plan equivalence | PARTIAL |
| T09 | Build importable blueprint artifact, test generated projects on Windows/Linux, certify/activate on approved evidence | platform report, exact version/digest, license inventory, no false certification | BLOCKED |
| T10 | Developer kit and independent contract fixture showing discovery without changing core | extension walkthrough and tests, complete documents | COMPLETE |
| T11 | Build standalone ABS Windows/Linux artifacts; run full release gates and report remaining gaps | packaging, native runtime, full traceability, handoff | BLOCKED |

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
- Final Windows regression run used `$env:PYTHONPATH=(Resolve-Path src).Path` and the isolated Python 3.13.3 build environment. `python db/verify_databases.py` and `python -m unittest discover -s tests -v` exited 0. All 22 tests passed, including two concurrent generators, a real local Git initial commit with user hooks disabled, and process-tree timeout cleanup.
- `python tests/native_gui.py` exited 0 on Windows. In a native Tk window it exercised seven screens, recovery, a lazy file preview, a synthetic blueprint's schema-derived options, setup save/load through profiles, identical GUI/CLI plans, generation, history and resizing. Platform-wide usability and manual visual acceptance remain open.
- From the independent reference directory, `python scripts/headless_check.py` passed five SQLite and record tests, and `python scripts/smoke_gui.py` passed. The exact default and demo blueprint samples then each passed their compile/test, native GUI and standalone checks on Windows. The evidence envelope is `artifacts/evidence/python-tkinter-1.0.0-windows.json`.
- `scripts/build_blueprint.py` reproduced the same portable package digest and ZIP bytes. The artifact is `artifacts/blueprints/python-tkinter-1.0.0.zip`. Its package digest is `2b95f8d6a73b0a3fa0f144b8a78df485a4fdffcf1ea27f4b5cbb8c856505e101`.
- `python scripts/build_abs.py --output dist/windows/abs-studio-1.0.0-verified` produced the Windows archive and Python wheel with native notices and preserved wheel-license paths. The packaged ABS recovery smoke passed with missing and corrupt libraries. A disposable installation of the built wheel initialized `application.db` using bundled SQL and validated the blueprint using its bundled schema. Build evidence and hashes are in `artifacts/evidence/abs-1.0.0-windows-build.json`.
- Linux CLI without a display, desktop and packaging tests, exact Linux blueprint evidence, and owner review remain required. See `docs/RELEASE-VERIFICATION.md` for commands. The production blueprint is imported only into disposable validation libraries and remains uncertified and inactive.
