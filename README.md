# Application Blueprint Studio

Application Blueprint Studio creates independent starter projects from immutable blueprint versions. It provides a Tkinter desktop workspace and an equivalent headless CLI. The application starts independently of the blueprint library and maintains two local SQLite databases.

## Run from source

With the project `.venv` set up, double-click **`launch-windows.bat`** on Windows or run **`./launch-linux.sh`** on Linux. Both launchers work from outside the project directory and use the existing environment without requiring activation. Start the Linux launcher from a graphical desktop session.

The source launchers use the Studio databases in `db/` inside this checkout. Use `--data-dir PATH_TO_CHECKOUT/db` before the subcommand when running the CLI directly so it uses the same library.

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

On first launch the desktop validates the existing checkout databases. It initializes both databases in a fresh data directory and never recreates an unexpectedly missing established database. Import a valid ZIP or blueprint folder in Blueprint Library. Validated imports are immediately available to New Project, with no certification or activation step. For explicit CLI administration, run `database initialize --database application --confirm` or `database initialize --database blueprints --confirm`. For source CLI commands, set `PYTHONPATH` to the absolute path to `src` and run the project `.venv` Python with `-m application_blueprint_studio`. An installed wheel provides `abs-studio`. Use `--data-dir` before the subcommand to select the directory holding the two databases.

Blueprint discovery metadata is edited in the Blueprint Library's **Discovery metadata** tab. Category uses a database-backed dropdown; technologies, platforms, and keywords use searchable available/assigned lists, so each association is selected or removed individually. **Manage catalogs** supports all four lookup types. The CLI supports `blueprint metadata show`, `update`, `clear`, `associate`, `search`, and `catalog`; use `--json` for a machine-readable result containing full blueprint metadata. Existing populated libraries migrate with `database migrate --database blueprints --confirm`, which creates a verified pre-migration backup. See the [CLI command reference](docs/CLI-SPECIFICATION.md) for options and examples.

## Import and verify the starter

In Blueprint Library, select **Import folder**, choose `blueprints/python-tkinter`, and confirm that you want to add Python Tkinter Desktop. You can also select **Import Blueprint** and open `artifacts/blueprints/python-tkinter-1.0.1.zip`. In **New Project**, select Python Tkinter Desktop version `1.0.1` to get both launchers. To import changes from the reference source, build a fresh package using the [blueprint build instructions](docs/DEVELOPMENT.md).

The [Python Tkinter Desktop blueprint](artifacts/blueprints/python-tkinter-1.0.1.zip) is provided as an importable package. Review `blueprint validate --source PATH_TO_ZIP`, then run `blueprint import --source PATH_TO_ZIP`. Use `blueprint verify --id python-tkinter --version 1.0.1 --plan` to review all current-host commands. The reviewed native checks require `--allow-execute` and the build-tool environment. Certification and activation are separate owner approvals after both native hosts pass.

Generated projects live outside ABS source and runtime data. The CLI's `--data-dir` selects Studio databases and history; `repository_parent` selects where a project is created. Follow the [project generation guide](docs/PROJECT-GENERATION-GUIDE.md) to locate the repository parent, review the exact plan destination, and generate through the CLI without confusing those paths. Save the wizard plan as JSON for equivalent CLI generation. Use `project plan --config setup.json`, review the result, then use `project create --config setup.json --allow-execute`.

## Python Web Application blueprint

Select **Python Web Application 1.0.0** in **New Project**. To install it in another Studio library, import the [blueprint ZIP](artifacts/blueprints/python-web-1.0.0.zip). The generated project's README explains how to set up its virtual environment and launch Flask through Waitress. See the [blueprint guide](blueprints/python-web/README.md) for options and build instructions.

## Build and test

Run `python db/verify_databases.py` and `python -m unittest discover -s tests -v` in the source environment. Run `python tests/native_gui.py` in a native desktop session. From a host-specific build environment, run `python scripts/build_abs.py --output PATH_TO_NEW_NATIVE_DIRECTORY` to create a wheel and smoke-test a standalone package. Keep the distributed launcher and its `_internal` directory together. On Windows, launch `abs-studio.exe gui`. On Linux, launch `./abs-studio gui`.

See the [developer guide](docs/DEVELOPMENT.md), [operations guide](docs/OPERATIONS.md), [license inventory](docs/LICENSE-INVENTORY.md), and [release verification record](docs/RELEASE-VERIFICATION.md).
