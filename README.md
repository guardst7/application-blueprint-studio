# Application Blueprint Studio

Application Blueprint Studio creates independent starter projects from immutable blueprint versions. It provides a Tkinter desktop workspace and an equivalent headless CLI. The application starts independently of the blueprint library and maintains two local SQLite databases.

## Run from source

Use Python 3.12 or later with SQLite 3.38 or later. The desktop also needs Tcl/Tk and a local display. Use a separate Python environment and a wheelhouse prepared on the same platform. The runtime lock is `requirements-runtime.txt`. Native build environments use `requirements-build.txt` instead.

**Windows PowerShell**

```powershell
py -3.13 -m venv .venv
$absPython = '.\.venv\Scripts\python.exe'
& $absPython -m pip install --no-index --find-links .tools/wheels-windows -r requirements-runtime.txt
$env:PYTHONPATH = (Resolve-Path src).Path
& $absPython -m application_blueprint_studio --json doctor
& $absPython -m application_blueprint_studio gui
```

**Linux**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install --no-index --find-links .tools/wheels-linux -r requirements-runtime.txt
export PYTHONPATH="$PWD/src"
.venv/bin/python -m application_blueprint_studio --json doctor
.venv/bin/python -m application_blueprint_studio gui
```

The GUI can initialize missing databases in **Settings**. In the CLI, run `database initialize --database application --confirm` and `database initialize --database blueprints --confirm`. Prefix CLI commands with `python -m application_blueprint_studio` from the configured source environment or use `abs-studio` from an installed wheel. Use `--data-dir` before the subcommand to select a separate runtime directory. The supplied files in `db/` are seed artifacts.

## Import and verify the starter

The [Python Tkinter Desktop blueprint](artifacts/blueprints/python-tkinter-1.0.0.zip) is provided as an importable package. Review `blueprint validate --source PATH_TO_ZIP`, then run `blueprint import --source PATH_TO_ZIP`. Use `blueprint verify --id python-tkinter --version 1.0.0 --plan` to review all current-host commands. The reviewed native checks require `--allow-execute` and the build-tool environment. Certification and activation are separate owner approvals after both native hosts pass.

Generated projects live outside ABS source and runtime data. Save the exact wizard plan as JSON for equivalent CLI generation. Use `project plan --config setup.json`, review the results, then use `project create --config setup.json --allow-execute`.

## Build and test

Run `python db/verify_databases.py` and `python -m unittest discover -s tests -v` in the source environment. Run `python tests/native_gui.py` in a native desktop session. From a host-specific build environment, run `python scripts/build_abs.py --output PATH_TO_NEW_NATIVE_DIRECTORY` to create a wheel and smoke-test a standalone package. Keep the distributed launcher and its `_internal` directory together. On Windows, launch `abs-studio.exe gui`. On Linux, launch `./abs-studio gui`.

See the [developer guide](docs/DEVELOPMENT.md), [operations guide](docs/OPERATIONS.md), [license inventory](docs/LICENSE-INVENTORY.md), and [release verification record](docs/RELEASE-VERIFICATION.md).
