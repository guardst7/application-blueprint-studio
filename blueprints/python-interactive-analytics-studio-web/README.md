# Python Interactive Analytics Studio Web

ABS blueprint `python-interactive-analytics-studio-web` version `1.0.2` uses contract 1. Install its versioned ZIP using **Blueprint Library → Import** or `abs-studio blueprint import --source PATH`. Select **Python Interactive Analytics Studio Web** in **New Project**.

The generated project has nine operations workspaces and 24 chart and table components. It includes a deterministic SQLite fixture, shared filters and chart selection, record drill-through, CSV preview and import, and filtered downloads. It uses Flask and Waitress on loopback, local CSS and JavaScript, and SQLAlchemy Core against SQLite.

| Option | Default | Allowed |
| --- | --- | --- |
| `database_name` | `operations` | 1–40 lowercase ASCII letters, digits, hyphens or underscores. Start with a letter. Windows device names are excluded. |
| `default_port` | `8050` | 1024–65535 |

The target server platforms are Windows and Linux with CPython 3.12 or 3.13, SQLite 3.38+ and a modern browser. [Default setup](examples/default.json) and [configured setup](examples/configured.json) can be used by substituting an absolute project parent. The blueprint supports zero, one or multiple compatible ABS palettes.

Build a release ZIP from the ABS checkout with `PYTHONPATH` set to `src` and run `python blueprints/python-interactive-analytics-studio-web/build_package.py --output PATH`. The builder verifies the package digest across a ZIP round trip. The reviewed ABS generation check compiles Python and validates the generated palette bundle without installing dependencies. Verify first launch with [verify_first_launch.py](verify_first_launch.py) against a newly generated project with no .venv and no .env. The verifier runs the public launcher from a different working directory, checks live dashboard and CSV responses, and exercises offline relaunch and dependency repair. Use `--wheel-dir PATH` for each offline wheel directory. Run the generated `scripts/check.py --web` in the project environment after first launch.

The analytics model, fixture and chart data contracts were adapted from the ABS desktop analytics blueprint. The server and palette approach were adapted from the ABS Python Web Application blueprint. [Generated architecture](templates/DESIGN.md)
