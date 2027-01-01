# Studio Starter

A practical desktop starter with a local record library.

## Launch the app

- **Windows:** Double-click `launch-windows.bat` in File Explorer.
- **Linux:** Run `./launch-linux.sh` from the project folder in a desktop session. If a folder transfer stripped its executable permission, run `chmod +x launch-linux.sh` once.

Both launchers use the project's `.venv` if it has a Python interpreter for the current platform. Otherwise they use `python.exe` on Windows or `python3` on Linux from `PATH`. You need Python 3.12 or later with Tcl/Tk and SQLite 3.38 or later. On Windows, select Tcl/Tk and add Python to `PATH` when setting up Python. On Linux, install your distribution's Python Tk component if it is missing. Source runs use only the standard library.

## Run checks

Run these commands from the project folder.

```text
python scripts/headless_check.py
python scripts/smoke_gui.py
```

Open **Data** to create, view, edit, search and delete records or exchange JSON. When the project includes multiple palettes, choose **Settings** to switch and save a palette. **Diagnostics** displays recent application events and the runtime versions. Use Alt+1 through Alt+5 to navigate, F6 to switch between the page and navigation, Ctrl+F to search, Ctrl+N to create a record, and Ctrl+Q to exit. In a form, Ctrl+Enter saves and Escape cancels. The About screen displays the project's configured name, version, author and license.

See the [UI design guide](docs/UI-DESIGN.md) to change the sample's pages, fields, tables and appearance.

If you enabled the relational example during generation, open **Relationships** and see the [Collections and Items guide](docs/RELATIONSHIPS.md). The independent reference source enables the example for development.

Windows data lives under `%LOCALAPPDATA%/<identifier>`. Linux uses `$XDG_DATA_HOME/<identifier>` or `~/.local/share/<identifier>`. Pass `--data-dir PATH` to an isolated test profile. The database and logs are created on first use. Use the Data screen's JSON export to transfer records. Close the application before separately copying its database for archival.

See the [migration guide](docs/MIGRATIONS.md) before changing the SQLite schema. Atomic exports require native hard links in the export directory. If the headless check reports a host block, rerun it with an approved Python environment and a temporary directory on a filesystem that permits links. The original check remains failed.

For a standalone bundle, install the reviewed versions from a wheelhouse on the **same platform** in a dedicated build environment. A compatible Python interpreter with Tcl/Tk is required on the build host.

```text
python -m pip install --no-index --find-links PATH_TO_NATIVE_WHEELHOUSE -r requirements-build.txt
python scripts/package_and_smoke.py --output PATH_TO_NEW_NATIVE_OUTPUT
```

The build command opens the packaged desktop with a disposable profile and fails if the native smoke run fails. On Windows, run `<output>/<slug>/<slug>.exe`. On Linux, run `<output>/<slug>/<slug>`. Keep the rest of that directory beside the launcher. See `docs/DATA-FORMAT.md` and `docs/LICENSE-NOTICES.md` before deployment.
