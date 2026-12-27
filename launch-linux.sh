#!/bin/sh
set -eu

root=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
python="$root/.venv/bin/python"
if [ ! -x "$python" ]; then
    printf 'Project Python environment missing at %s. See README.md for setup.\n' "$python" >&2
    exit 1
fi

if "$python" -I -c 'import sys; sys.version_info >= (3, 12) or sys.exit("Python 3.12 or later is required."); import jinja2, jsonschema, tkinter'; then
    export PYTHONPATH="$root/src"
    exec "$python" -P -m application_blueprint_studio --data-dir "$root/db" gui
else
    status=$?
    printf 'Check that .venv has Python 3.12 or later, Tcl/Tk, and the packages in requirements-runtime.txt. See README.md for setup.\n' >&2
    exit "$status"
fi
