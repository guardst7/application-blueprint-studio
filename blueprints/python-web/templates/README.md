# {{ project.name | html_text }}

{{ project.description | html_text }}

Version {{ project.version | html_text }} · {{ project.author | html_text }} · {{ project.license | html_text }}

## First launch

Use Python 3.12 or later with SQLite 3.38 or later. Run the setup commands once from this directory.

| Windows | Linux |
|---|---|
| `py -3.13 -m venv .venv` | `python3 -m venv .venv` |
| `.\.venv\Scripts\python.exe -m pip install -r requirements.txt` | `.venv/bin/python -m pip install -r requirements.txt` |
| `.\launch_windows.bat` | `./launch_linux.sh` |

Use the installed Python 3.12 or later to create the virtual environment. For offline setup, use `--no-index --find-links PATH_TO_WHEELHOUSE` with compatible local wheels. The launchers reuse the project environment on every run. Keep the launcher executable on Linux. If a folder transfer stripped permissions, run `chmod +x launch_linux.sh`.

Waitress opens your default browser and binds to `127.0.0.1:{{ options.default_port | html_text }}` unless you configure another address or port. If the browser does not open, use the URL printed in the terminal. Press Ctrl+C to stop. Use **New record** to create an entry, select its title to view it, and use **Edit record** or **Delete** to change it. The app asks for confirmation before deletion.

The database defaults to `data/{{ options.database_name | html_text }}.sqlite3`. Existing records survive restarts. See the [operations guide](docs/OPERATIONS.md) for settings, database migrations and backups.

## Develop and test

Run `.\.venv\Scripts\python.exe scripts/check.py --web` on Windows or `.venv/bin/python scripts/check.py --web` on Linux. The suite uses disposable databases and a loopback Waitress listener. Run with `--no-browser` for a terminal-only launch.

Read the [architecture and development guide](docs/DESIGN.md) before replacing the records example. See [dependency licenses](docs/LICENSES.md) for the pinned environment.
