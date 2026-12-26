# Application Blueprint Studio

Application Blueprint Studio creates independent starter projects from immutable blueprint versions. It provides a Tkinter desktop workspace and an equivalent headless CLI. The application starts independently of the blueprint library and maintains two local SQLite databases.

## Run from source

With the project `.venv` set up, double-click **`launch-windows.bat`** on Windows or run **`./launch-linux.sh`** on Linux. Both launchers work from outside the project directory and use the existing environment without requiring activation. Start the Linux launcher from a graphical desktop session.

### One-time environment setup

Use Python 3.12 or later with SQLite 3.38 or later. The desktop also needs Tcl/Tk and a local display. Use a separate Python environment and a wheelhouse prepared on the same platform. The runtime lock is `requirements-runtime.txt`. Native build environments use `requirements-build.txt` instead.

**Windows PowerShell**

```powershell
py -3.13 -m venv .venv
$absPython = '.\.venv\Scripts\python.exe'
& $absPython -m pip install --no-index --find-links .tools/wheels-windows -r requirements-runtime.txt
.\launch-windows.bat
```

**Linux**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install --no-index --find-links .tools/wheels-linux -r requirements-runtime.txt
./launch-linux.sh
```

On first launch the desktop initializes both databases automatically. It validates existing databases and never recreates an unexpectedly missing established database. Import a valid ZIP or blueprint folder in Blueprint Library; validated imports are immediately available to New Project, with no certification or activation step. For explicit CLI administration, run `database initialize --database application --confirm` or `database initialize --database blueprints --confirm`. For source CLI commands, set `PYTHONPATH` to the absolute path to `src` and run the project `.venv` Python with `-m application_blueprint_studio`. An installed wheel provides `abs-studio`. Use `--data-dir` before the subcommand to select a separate runtime directory. The supplied files in `db/` are seed artifacts.

## Import and verify the starter

In Blueprint Library, select **Import folder**, choose `blueprints/python-tkinter`, and confirm that you want to add Python Tkinter Desktop. You can also select **Import Blueprint** and open `artifacts/blueprints/python-tkinter-1.0.1.zip`. In **New Project**, select Python Tkinter Desktop version `1.0.1` to get both launchers. To import changes from the reference source, build a fresh package using the [blueprint build instructions](docs/DEVELOPMENT.md).

The [Python Tkinter Desktop blueprint](artifacts/blueprints/python-tkinter-1.0.1.zip) is provided as an importable package. Review `blueprint validate --source PATH_TO_ZIP`, then run `blueprint import --source PATH_TO_ZIP`. Use `blueprint verify --id python-tkinter --version 1.0.1 --plan` to review all current-host commands. The reviewed native checks require `--allow-execute` and the build-tool environment. Certification and activation are separate owner approvals after both native hosts pass.

Generated projects live outside ABS source and runtime data. Save the exact wizard plan as JSON for equivalent CLI generation. Use `project plan --config setup.json`, review the results, then use `project create --config setup.json --allow-execute`.

## Build and test

Run `python db/verify_databases.py` and `python -m unittest discover -s tests -v` in the source environment. Run `python tests/native_gui.py` in a native desktop session. From a host-specific build environment, run `python scripts/build_abs.py --output PATH_TO_NEW_NATIVE_DIRECTORY` to create a wheel and smoke-test a standalone package. Keep the distributed launcher and its `_internal` directory together. On Windows, launch `abs-studio.exe gui`. On Linux, launch `./abs-studio gui`.

See the [developer guide](docs/DEVELOPMENT.md), [operations guide](docs/OPERATIONS.md), [license inventory](docs/LICENSE-INVENTORY.md), and [release verification record](docs/RELEASE-VERIFICATION.md).
