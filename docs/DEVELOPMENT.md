# Developing Application Blueprint Studio

## Source layout and data ownership

| Module | Responsibility |
|---|---|
| `domain`, `contracts` | Canonical JSON, error categories, setup and options validation |
| `repositories`, `library` | SQLite connection and transaction scopes, migrations, independent backups, history, sealed versions and lifecycle |
| `filesystem`, `packages` | Portable paths, host maintenance locks, ZIP/directory checks, detached exact-byte archives |
| `rendering`, `generation` | Bounded rendering, deterministic plans, stage ownership, exclusive publication and recovery |
| `processes`, `verification` | Trusted subprocess execution, exact evidence and certification coverage |
| `application`, `cli`, `gui`, `gui_library`, `wizard` | Shared use cases, headless JSON, asynchronous native views and schema-driven forms |

The SQLite data dictionary and ownership rules are in [Database design](DATABASE-DESIGN.md). Start with `Studio` for UI-independent use cases. `BlueprintRepository.describe()` loads only bounded controls and optionally a metadata inventory. `snapshot()` checks every stored entry and returns that exact version. Use `Generator.plan()` for a write-free preview. Use `Generator.create()` with the approved pinned setup for publication. `Verification.verify()` creates disposable samples and records real reports. Connections are scoped to the calling thread and phase. The Tk thread reads only completed worker messages.

The runtime migrations are read from `db/migrations` in a checkout. The source wheel and standalone bundle include copies of the same SQL and JSON Schemas as read-only resources. Never edit a shipped migration. Add a numbered script and exercise a real older database and the failure rollback before shipping.

## Native development environments

The same source and dependency declarations apply to Windows and Linux. Each host needs its own wheelhouse, Python environment, and build output. Match the wheelhouse to the host architecture and Python ABI. Python 3.12+ with SQLite 3.38+ is the baseline. Source and GUI runtime also need the host's Tk support. On Linux, use a Python interpreter with the distribution's Tk component and build from the oldest supported host baseline for the intended binary distribution. Install build tools explicitly before packaging.

On a connected staging installation, acquire approved wheels once on each host. Transfer them by the owner's approved method when building offline. Keep wheelhouses and native artifacts apart.

```powershell
py -3.13 -m pip download --only-binary=:all: -r requirements-build.txt --dest .tools/wheels-windows
py -3.13 -m venv .venv
$absPython = '.\.venv\Scripts\python.exe'
& $absPython -m pip install --no-index --find-links .tools/wheels-windows -r requirements-build.txt
$env:PYTHONPATH = (Resolve-Path src).Path
& $absPython scripts/build_abs.py --output dist/windows/abs-studio-1.0.0
```

```bash
python3 -m pip download --only-binary=:all: -r requirements-build.txt --dest .tools/wheels-linux
python3 -m venv .venv
.venv/bin/python -m pip install --no-index --find-links .tools/wheels-linux -r requirements-build.txt
export PYTHONPATH="$PWD/src"
.venv/bin/python scripts/build_abs.py --output dist/linux/abs-studio-1.0.0
```

The build produces a Python wheel, an onedir launcher, a platform archive, third-party notices and `build-evidence.json`. PowerShell and Linux commands in this document use the environment's Python interpreter as `python`. To install a built wheel on a native host, first install `requirements-runtime.txt` from that host's reviewed wheelhouse, then use `python -m pip install --no-index --no-deps PATH_TO_WHEEL`. A standalone installation consists of unpacking the binary archive. Give each test run a fresh `--data-dir`. To remove an installation, remove its unpacked program folder after closing it. Keep or remove runtime data separately according to your backup policy.

## Verification and debugging

```text
python db/verify_databases.py
python -m unittest discover -s tests -v
python tests/native_gui.py
python -m application_blueprint_studio --data-dir PATH_TO_DISPOSABLE_DATA --json doctor
```

The headless suite uses disposable databases and projects. The native test uses an actual Tk display. The standalone build launches the installed executable with absent and corrupt libraries. A Windows subprocess sandbox can prevent Tcl from reading bundled files even when ordinary Python can see them. Keep genuine native execution evidence and report the restriction with the failed command. The configured tools and data paths are printed by `doctor` and plan previews.

The CLI emits one UTF-8-safe JSON object with `--json`. See the [CLI design](CLI-SPECIFICATION.md) for the common contract. `blueprint verify --plan` reviews exact commands before `--allow-execute`. `history recover` reconciles interrupted jobs. `history clean-stage --job ID --confirm` removes an owned stage only. `database migrate --database NAME --confirm` creates a pre-migration backup for a pending supported migration. `blueprint revoke` requires an inactive version. The `profile` and `settings` command groups provide the corresponding shared GUI operations.

If startup shows recovery, run `database check` and restore the affected database from a verified detached backup. Copy `.db` files through ABS's backup command while the application may be running. Avoid copying WAL sidecars to another host. Review `history show` before rerunning a published or interrupted project. A no-replace conflict preserves the existing destination.

## Author a blueprint

Follow the [blueprint development guide](blueprint-development/BLUEPRINT-DEVELOPER-GUIDE.md), [package contract](blueprint-development/BLUEPRINT-SPECIFICATION.md), [acceptance checklist](blueprint-development/BLUEPRINT-ACCEPTANCE-CHECKLIST.md) and [reusable prompt](../prompts/ADD-BLUEPRINT-PROMPT.md). The exact style of ordinary extension is demonstrated by `tests/fixture_package.py` and `tests/native_gui.py`. The fixture installs through the package API, exposes its independent option in the wizard and produces a plan shared by GUI and CLI.

Version-one form schemas allow closed object groups, scalar fields and arrays of enumerated choices. `properties` uses portable names. Local `$defs` references must be acyclic and bounded. Constrained patterns use flat character classes with at most one repetition. Option schemas may use supported Boolean/conditional schema keywords. Values are validated against Draft 2020-12 in the service after explicit defaults are applied. Templates support escaped lookups with `py_literal`, `json_value`, `html_text` or `identifier` and a scalar equality branch with literal operands. File copy preserves raw bytes. `templates/docs/DEMO-DATA.md` demonstrates strict option matching in the first package. The generated project documents `.abs-setup.json` as portable metadata with its host path omitted.

Build the first archive with `python scripts/build_blueprint.py --output PATH_TO_NEW_ZIP`. Review and validate before import. Transfer exact-version evidence using `blueprint evidence-export` and explicit `blueprint evidence-import` on the owner library. Importing a native report is an owner attestation. Plan commands and checksums identify the exact reviewed package.

To build an importable folder from the Tkinter reference, run `python scripts/build_blueprint.py --format directory --output PATH_TO_NEW_FOLDER`. Select that output with **Import folder**. The source at `blueprints/python-tkinter` needs this build step to produce `templates/`. Select ZIP when package identity must match across hosts. Directory formats store the modes available on the host, which can change the digest even when all paths and file bytes match. To import a changed blueprint alongside the installed version, update the version in `blueprint.json` before building.

## Mobile PWA blueprints

The mobile starters use the declarative PWA package and palette contracts. Basic Mobile demonstrates a compact records utility with persistent bottom navigation. Interactive Mobile demonstrates a visual tool bench with grouped navigation and independent tool state. See [Mobile PWA design notes](blueprint-development/MOBILE-PWA-DESIGN.md) for the reference review and implementation details.

```powershell
python scripts/build_pwa_blueprint.py --blueprint pwa-mobile-basic --output PATH_TO_NEW_BASIC_ZIP
python scripts/build_pwa_blueprint.py --blueprint pwa-mobile-interactive --output PATH_TO_NEW_INTERACTIVE_ZIP
```

Import the archives using the ordinary Library import or `blueprint import --source PATH`. Generate using **New Project** or `project create`. Each generated README describes the Node.js 22+ build and Windows and Linux launchers. The generated browser runtime uses local assets and the palette snapshot created by ABS.
