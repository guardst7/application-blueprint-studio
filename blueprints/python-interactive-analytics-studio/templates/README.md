# {{ project.name | html_text }}

{{ project.description | html_text }}

Explore fictional 2025 operations across four sites, four equipment types and 24 assets. The desktop application owns a local SQLite store and works offline after dependency setup.

## Run

Use CPython 3.12 or 3.13 with Tcl/Tk and SQLite 3.38+. Run the launcher for your platform.

**Windows**

```powershell
.\launch-windows.bat
```

**Linux**

```sh
./launch-linux.sh
```

On first launch, the launcher creates `.venv` in the project and installs prebuilt wheels pinned in `requirements-runtime.txt`. Allow access to your configured package index, or set `PIP_NO_INDEX=1` and `PIP_FIND_LINKS` to the absolute path to a wheel directory for your Python version and platform. Linux may require your distribution's Python Tk and venv packages. A working environment is reused on later launches. If setup is interrupted, rerun the launcher to complete it. If the environment is still unusable, close the application, rename the project’s `.venv` and relaunch to recreate it.

Set `ANALYTICS_PYTHON` to an absolute executable path to use another prepared environment. With this override, you manage that environment’s dependencies. Both launchers accept `--data-dir PATH`. By default the app stores data under Local AppData on Windows or XDG data on Linux, qualified by project slug and source-directory identity.

Use **Overview** to select a site bar, then open a record from **Records**. Use **Distributions → Timing and spread** for the hourly heatmap. Open **Settings** to preview the sample CSV, and extend the global date range into January 2026 to include those observations after import.

Run `python scripts/verify_demo.py` with the prepared interpreter. Add `--native` on a real Tk desktop. See the [native screenshots](docs/SCREENSHOTS.md), [testing](docs/TESTING.md), [components](docs/COMPONENT-CATALOG.md), [customization](docs/CUSTOMIZATION-GUIDE.md), [architecture](docs/ARCHITECTURE.md), [data and metrics](docs/DATA-AND-METRICS.md), [interaction patterns](docs/INTERACTION-PATTERNS.md), [CSV workflows](docs/IMPORT-EXPORT.md), [migrations and recovery](docs/MIGRATIONS.md), [database portability](docs/DATABASE-PORTABILITY.md) and [dependency notices](docs/LICENSE-INVENTORY.md).
