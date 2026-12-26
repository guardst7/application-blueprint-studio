# Implementation plan and tracker

## Python Tkinter Desktop launcher correction

- Version `1.0.1` adds `launch-windows.bat` and `launch-linux.sh` at the generated project root. Both call the existing `scripts/run.py`. The builder records Linux mode `0755` and writes Windows batch files with CRLF. The existing `1.0.0` ZIP retained SHA-256 `7bed0249341d4b29bb0cdee385de0711643fa7e662047d7ed6659ca2c78031cb`.
- `artifacts/blueprints/python-tkinter-1.0.1.zip` has package digest `f49b7a17179b72825afa58e8f9a720f00da144ab7b28e351cf94bd6ac94adec0`. On Windows, `.tools/check-tkinter-launchers.py` verified ZIP export and reimport, launcher bytes and Linux mode, and actual generation with five passing starter tests. Native Windows batch launches from another directory passed using system Python and `.venv`. Missing Python, missing Tcl/Tk, and an application startup error each displayed diagnostics and paused. Python 3.13.3, Tcl/Tk 8.6.15, and SQLite 3.49.1 were used.
- `C:\Repos\my-test-bp-project-1` received the two launchers and README instructions in local commit `939e5d3`. Its Windows batch launcher passed the native smoke check using a disposable data directory.
- Full ABS suite, 27 tests, and `tests/native_gui.py` passed on Windows. Linux mode is stored in Git and the ZIP. Git Bash passed syntax and missing-Python checks. Native Linux startup remains unverified because WSL and a Linux desktop are unavailable here.

## Release 1 work tracker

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
| T12 | Add source GUI launchers for Windows and Linux | native launches, startup diagnostics, preserved data, executable Linux script, regression suite | PARTIAL |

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

## T12 launcher evidence

- Added `launch-windows.bat` and `launch-linux.sh`. Updated `README.md`, `TASK.md`, and `HANDOFF.md`. Both wrappers use the documented project `.venv`, run the existing `python -m application_blueprint_studio gui` entry point, and leave data resolution with ABS.
- Windows native test `$absNative = (Get-Content .tools/native-python-windows.txt).Trim(); & $absNative .tools/check-launcher-windows.py` exited 0. A real ABS window opened and closed with exit 0 both from a disposable project path containing spaces and from a different working directory. Both existing runtime database hashes matched before and after each launch. Missing Python and missing packages displayed help and paused before exit 1. An intentional application startup error paused and preserved exit 2. Evidence is `.tools/launcher-checks-windows.json`. Runtime was Python 3.13.3, SQLite 3.49.1, and Tcl/Tk 8.6.15.
- This checkout's formerly missing `.venv` was set up once from the pinned local Windows wheels with `pip install --no-index --find-links .tools/wheels-windows -r requirements-runtime.txt`. `pip check` passed. Launching the exact project-root `launch-windows.bat` then opened a visible ABS window and returned 0 on normal close. The test used a disposable application-data path. Evidence is `.tools/launcher-checkout-windows.json`.
- With `PYTHONPATH` set to `src` and the same Python environment, `python -m unittest discover -s tests -v` passed all 22 tests and `python db/verify_databases.py` passed both seeds, with exit 0 for each. Logs are `.tools/launcher-regression-windows.log` and `.tools/launcher-seeds-windows.log`.
- `git ls-files --stage -- launch-linux.sh` records mode `100755` (Git 2.55.0.windows.5). The file has LF line endings. With Git for Windows Bash 5.3.15, `sh -n launch-linux.sh` returned 0 and `sh launch-linux.sh` reported the missing Linux `.venv` and returned 1. Native Linux startup, errors, signals, and data preservation remain unverified because the current host has no Linux runtime.

## UI/UX enhancement implementation (2026-12-26)

- Focused implementation commit: `ce1cd82` (`Implement desktop UI and startup redesign`). Pre-existing launcher changes and overlapping README/TASK/HANDOFF work remain outside that commit.
- Startup lifecycle now uses `.abs-install-state.json` in the runtime data directory. A genuinely fresh directory initializes both independent stores; an `initializing` marker safely resumes only that known interrupted first setup. A `ready` marker plus a missing database fails into recovery and never recreates it. Existing stores are migrated through the existing backed-up migration service and validated. No database schema, ownership, package, or generation contracts changed.
- The desktop startup runs in its worker queue with visible progress. Startup failures open a recovery screen whose Data Management area remains available. Home and Projects use actual generation-job records because the existing application has no separate saved-project table. New Project remains the existing explicit generation wizard. Blueprint import, profiles, history, settings and help remain reachable. Database functions are under Settings → Administration.
- Shared ttk styling now provides light/dark palettes and visible primary actions. Empty Home and Library states have direct next steps. Help and the GUI/operations guides describe the actual startup and recovery flow.
- With `PYTHONPATH=src;.tools/python-windows`, `py -3.13 -m unittest discover -s tests -v` exited 0; all 25 tests passed in 57.938 seconds. The three new startup tests cover fresh initialization and second-launch database-byte preservation, safe resumption from the explicit interrupted marker, and refusal to recreate an established missing database. `py -3.13 db/verify_databases.py` exited 0 for both seed stores. `py -3.13 tests/native_gui.py` exited 0 and exercised all seven destinations, recovery access, import/library inspection, wizard/profile, GUI/CLI plan parity, generation/history, and resize.
- A real desktop launch with the repository `.venv` and isolated `%TEMP%\abs-ui-review-20261226` data initialized both databases and opened Home. Home and Settings → Administration were visually reviewed; the primary action contrast issue was corrected and rechecked. Screenshots were shown during the session; durable screenshot files have not been archived. Linux desktop verification and owner visual approval remain outstanding.

## Product workflow correction (2026-12-26)

- Audit found import rejected packages without docs/examples/README/LICENSE/CHANGELOG and required certification samples; generation resolved only active certified versions; wizard listed only certified versions; library import added an extra approval dialog.
- Package contract now requires controls, templates, and generation checks for each target. Documentation/examples/license files and certification samples/checks are optional. Digest, safe path, schema, size, and template validation remain mandatory.
- Imported versions can be selected and generated directly. Existing active versions remain preferred; otherwise the most recently imported version is the default. Import validation is followed by immediate atomic library install. The primary sidebar is Home, Projects, Blueprint Library, Settings, Help. Governance actions were removed from ordinary library controls; verification remains available.
- Windows results: full suite 26 passed (`py -3.13 -m unittest discover -s tests -v`); native Tk workflow passed (`py -3.13 tests/native_gui.py`); both DB seed checks passed (`py -3.13 db/verify_databases.py`). Linux visual/runtime checks remain unverified.

## Tkinter blueprint folder import fix

- The owner-selected `blueprints/python-tkinter` folder holds the reference app and build inputs. The build script creates `templates/`. When that folder is selected, the desktop asks in plain language whether to add Python Tkinter Desktop to the library. The library shows the imported version and points to New Project. Other imports report the missing package entry in plain language.
- `scripts/build_blueprint.py --format directory --output PATH_TO_NEW_FOLDER` builds a folder and checks its paths and bytes with the importer. A folder built under `.tools/blueprint-packages/python-tkinter-1.0.0` imported and reloaded from disposable SQLite with all 41 entries. The ZIP build reproduced the bundled ZIP byte for byte.
- Windows Python 3.13.3 verified all 27 automated tests and both database seed checks. After revising the dialog text, `tests/native_gui.py` passed a Windows rerun that confirmed cancel and import behavior, the installed digest, and the New Project message. Linux desktop behavior remains unverified. The worktree retains this fix alongside the prior workflow edits.
- Windows visual review found and fixed the primary action contrast issue. Home and Administration were visually inspected on the actual Tk window. Screenshots were shown during the session; durable screenshot files have not yet been archived.

### Remaining native Linux launcher checks

Run in Bash from the project root on a Linux desktop with the documented `.venv` set up. Record each result with the Linux Python, Tk, SQLite and shell versions.

```bash
repo="$PWD"
test -x "$repo/launch-linux.sh" && sh -n "$repo/launch-linux.sh"
"$repo/.venv/bin/python" -c 'import sys, sqlite3, tkinter; print(sys.version.split()[0], sqlite3.sqlite_version, tkinter.Tcl().call("info", "patchlevel"))'
scratch=$(mktemp -d)
project="$scratch/ABS project with spaces"
mkdir -p "$project/db" "$scratch/Other folder" "$scratch/no-python" "$scratch/no-packages"
cp -p "$repo/launch-linux.sh" "$project/"
cp -R "$repo/src" "$repo/docs" "$project/"
cp -R "$repo/db/migrations" "$project/db/"
ln -s "$repo/.venv" "$project/.venv"

for database in application blueprints; do
  PYTHONPATH="$project/src" "$project/.venv/bin/python" -P -m application_blueprint_studio \
    --data-dir "$scratch/profile/application-blueprint-studio" database initialize --database "$database" --confirm
done
sha256sum "$scratch/profile/application-blueprint-studio/"*.db > "$scratch/before.sha256"
(cd "$project" && XDG_DATA_HOME="$scratch/profile" ./launch-linux.sh); echo "project exit=$?"
(cd "$scratch/Other folder" && XDG_DATA_HOME="$scratch/profile" "$project/launch-linux.sh"); echo "outside exit=$?"
sha256sum -c "$scratch/before.sha256"

env -u DISPLAY -u WAYLAND_DISPLAY XDG_DATA_HOME="$scratch/profile" "$project/launch-linux.sh"; echo "display exit=$?"
cp -p "$repo/launch-linux.sh" "$scratch/no-python/"
"$scratch/no-python/launch-linux.sh"; echo "missing Python exit=$?"
cp -p "$repo/launch-linux.sh" "$scratch/no-packages/"
"$repo/.venv/bin/python" -m venv --without-pip "$scratch/no-packages/.venv"
"$scratch/no-packages/launch-linux.sh"; echo "missing packages exit=$?"

XDG_DATA_HOME="$scratch/profile" "$project/launch-linux.sh" &
launcher_pid=$!
read -r -p 'After the GUI opens, press Enter to test SIGTERM. '
ps -p "$launcher_pid" -o args=
kill -TERM "$launcher_pid"
wait "$launcher_pid"; echo "signal exit=$?"
sha256sum -c "$scratch/before.sha256"

PYTHONPATH="$repo/src" "$repo/.venv/bin/python" -m unittest discover -s tests -v
"$repo/.venv/bin/python" db/verify_databases.py
```

For each normal launch, observe the actual GUI before closing it and confirm exit 0. Expect exit 3 and a display message without a graphical session, exit 1 and a useful message for each missing prerequisite, and exit 143 from Bash after SIGTERM. The PID before SIGTERM should be running Python. Both database hashes and both regression commands should pass.
