"""Launch the independent source app with the project's Python environment."""

from importlib import import_module
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from project import PACKAGE

if sys.implementation.name != "cpython" or sys.version_info[:2] not in {(3, 12), (3, 13)} or sqlite3.sqlite_version_info < (3, 38):
    raise SystemExit("Use CPython 3.12 or 3.13 with SQLite 3.38+ and recreate the project .venv.")
try:
    server = import_module(f"{PACKAGE}.server")
except ImportError as error:
    raise SystemExit(f"Startup dependency could not load ({error}). Run .venv's Python with -m pip install -r requirements.txt.") from None

raise SystemExit(server.main())
