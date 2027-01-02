# {{ project.name | html_text }}

{{ project.description | html_text }}

This local web application explores a synthetic operations dataset. First launch seeds 24 assets across four sites and 8,709 asset-day observations for 2025. It runs from this project with CPython 3.12 or 3.13, SQLite 3.38+, and a modern browser.

## Launch

Run the generated launcher from the project folder. On Windows, double-click `launch_windows.bat` or run `.\launch_windows.bat` in PowerShell. On Linux, run `./launch_linux.sh`.

The first launch creates `.venv` and installs the pinned wheels from the configured pip index. Later launches reuse the local environment and can run offline. If dependency setup is interrupted, rerun the launcher to continue. The app uses built-in settings and command-line options. A dotenv file is unnecessary.

For offline first launch, set `PIP_NO_INDEX=1` and set `PIP_FIND_LINKS` to the wheelhouse path, then run the same launcher. The wheelhouse must contain every pinned wheel for the selected interpreter and platform. If the Windows launch window closes after an error, run the batch launcher from an open terminal to read the diagnostic.


Waitress prints the URL and opens it in a browser. The default is `http://127.0.0.1:{{ options.default_port | html_text }}/`. Use `--no-browser` to print the URL only, `--port 8157` to avoid an occupied port, and `--data-dir PATH` to use a different local storage directory. Press Ctrl+C in the launch terminal to stop the server. The default database is `data/{{ options.database_name | html_text }}.sqlite3`.

## Explore and manage data

- Start on **Overview** for metrics, trends and exceptions. Set shared filters, click an applicable chart mark, and clear the chart selection independently. Drag over a trend or draw a rectangle in Scatter to narrow results. Multi-series legends change display visibility.
- Open **Records** for sort, page size, paging and asset-day details. **Data quality** shows coverage gaps, import history and diagnostics. **Component gallery** can display any of the 24 components using the current filters.
- In **Settings**, download the sample CSV, preview it, and confirm the complete batch. The supplied example uses January 2026 dates. Extend the reporting interval to see the imported observations. Use **Undo latest import** to reverse the last accepted batch. **Reset sample data** regenerates the synthetic facts and preserves accepted imports.
- **Export CSV** downloads a ZIP containing all filtered records or a group summary, plus JSON with the exact query and snapshot count. **Chart data** exposes chart values and actionable marks using a table.

## Verify and customize

Run `scripts/check.py --web` with the project environment's Python for the test suite. Point `--data-dir` at a separate directory for manual checks. See [design](DESIGN.md), [components](docs/COMPONENTS.md), [metrics](docs/DATA-AND-METRICS.md), [database recovery](docs/MIGRATIONS.md), and [licenses](docs/LICENSES.md).
