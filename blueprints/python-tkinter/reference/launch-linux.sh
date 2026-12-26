#!/usr/bin/env bash
set -e

project=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
python="$project/.venv/bin/python"
if [[ ! -x "$python" ]]; then
    if ! python=$(command -v python3); then
        echo "Python was not found. Install Python 3.12 or later with Tcl/Tk, or create the project's .venv." >&2
        exit 1
    fi
fi

if ! "$python" -I -B -c "import sys; sys.version_info >= (3, 12) or sys.exit('Python 3.12 or later is required.'); import tkinter, sqlite3; tkinter.Tcl(); sqlite3.sqlite_version_info >= (3, 38) or sys.exit('SQLite 3.38 or later is required.')"; then
    echo "Check that your Python supports Tcl/Tk and SQLite 3.38 or later. Install your distribution's Python Tk package if tkinter is missing. See README.md." >&2
    exit 1
fi

exec "$python" -E -s -B "$project/scripts/run.py" "$@"
