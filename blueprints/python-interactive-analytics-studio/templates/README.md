# {{ project.name | html_text }}

{{ project.description | html_text }}

Explore fictional 2025 operations across four sites, four equipment types and 24 assets. The desktop application owns a local SQLite store and works offline after dependency setup.

## Run

Use CPython 3.12 or 3.13 with Tcl/Tk and SQLite 3.38+. Install prebuilt wheels in a dedicated environment.

**Windows**

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements-runtime.txt
.\launch-windows.bat
```

**Linux**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: -r requirements-runtime.txt
./launch-linux.sh
```

Install your distribution's Python Tk and venv packages if needed. For offline installation, stage the pinned wheels for your target Python and OS and add `--no-index --find-links WHEEL_DIRECTORY` to pip. Set `ANALYTICS_PYTHON` to an absolute executable path to use another prepared environment. Both launchers accept `--data-dir PATH`. By default the app stores data under Local AppData on Windows or XDG data on Linux, qualified by project slug and source-directory identity.

Use **Overview** to select a site bar, then open a record from **Records**. Use **Distributions → Timing and spread** for the hourly heatmap. Open **Settings** to preview the sample CSV, and extend the global date range into January 2026 to include those observations after import.

Run `python scripts/verify_demo.py` with the prepared interpreter. Add `--native` on a real Tk desktop. See the [native screenshots](docs/SCREENSHOTS.md), [testing](docs/TESTING.md), [components](docs/COMPONENT-CATALOG.md), [customization](docs/CUSTOMIZATION-GUIDE.md), [architecture](docs/ARCHITECTURE.md), [data and metrics](docs/DATA-AND-METRICS.md), [interaction patterns](docs/INTERACTION-PATTERNS.md), [CSV workflows](docs/IMPORT-EXPORT.md), [migrations and recovery](docs/MIGRATIONS.md), [database portability](docs/DATABASE-PORTABILITY.md) and [dependency notices](docs/LICENSE-INVENTORY.md).
