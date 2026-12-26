# Studio Starter

A practical desktop starter with a local record library.

Requires Python 3.12 or later with Tcl/Tk and SQLite 3.38 or later. On Linux, use a desktop session and a Python installation with its distribution's Tk component. Source runs use the standard library. Run these commands from the project root on Windows PowerShell or a Linux shell.

```text
python scripts/run.py
python scripts/headless_check.py
python scripts/smoke_gui.py
```

Open **Data** to create, view, edit and delete records or exchange JSON. Choose **Settings** to persist a theme. **Diagnostics** displays recent application events and the runtime versions. Use Alt+1 through Alt+5 to navigate and Ctrl+Q to exit. The About screen displays the project's configured name, version, author and license.

Windows data lives under `%LOCALAPPDATA%/<identifier>`. Linux uses `$XDG_DATA_HOME/<identifier>` or `~/.local/share/<identifier>`. Pass `--data-dir PATH` to an isolated test profile. The database and logs are created on first use. Use the Data screen's JSON export to transfer records. Close the application before separately copying its database for archival.

For a standalone bundle, install the reviewed versions from a wheelhouse on the **same platform** in a dedicated build environment. A compatible Python interpreter with Tcl/Tk is required on the build host.

```text
python -m pip install --no-index --find-links PATH_TO_NATIVE_WHEELHOUSE -r requirements-build.txt
python scripts/package_and_smoke.py --output PATH_TO_NEW_NATIVE_OUTPUT
```

The build command opens the packaged desktop with a disposable profile and fails if the native smoke run fails. On Windows, run `<output>/<slug>/<slug>.exe`. On Linux, run `<output>/<slug>/<slug>`. Keep the rest of that directory beside the launcher. See `docs/DATA-FORMAT.md` and `docs/LICENSE-NOTICES.md` before deployment.
