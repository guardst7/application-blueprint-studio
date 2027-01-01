#!/bin/sh
set -eu
project_root=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
setup="$project_root/scripts/setup_environment.py"
analytics_python="$project_root/.venv/bin/python"

if [ -n "${ANALYTICS_PYTHON:-}" ]; then
    analytics_python="$ANALYTICS_PYTHON"
    if [ ! -x "$analytics_python" ]; then
        printf '%s\n' 'ANALYTICS_PYTHON must point to an existing executable. See README.md.' >&2
        exit 1
    fi
    "$analytics_python" -I -B "$setup" --check-python
else
    if ! "$analytics_python" -I -B "$setup" --check-venv >/dev/null 2>&1; then
        base_python=
        for candidate in python3 python3.13 python3.12; do
            if "$candidate" -I -B "$setup" --check-python >/dev/null 2>&1; then
                base_python="$candidate"
                break
            fi
        done
        if [ -z "$base_python" ]; then
            printf '%s\n' 'Install CPython 3.12 or 3.13 with Tcl/Tk and SQLite 3.38+. See README.md.' >&2
            exit 1
        fi
        if ! "$base_python" -I -B -m venv --without-pip "$project_root/.venv"; then
            printf '%s\n' 'Could not create the project .venv. Check permissions and install your Python venv package.' >&2
            exit 1
        fi
    fi
    "$analytics_python" -I -B "$setup"
fi
exec "$analytics_python" -I -B "$project_root/scripts/run.py" "$@"
