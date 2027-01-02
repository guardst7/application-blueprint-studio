#!/bin/sh
set -eu
root=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
setup="$root/scripts/setup_environment.py"
python="$root/.venv/bin/python"
if "$python" -I -B "$setup" --check-venv >/dev/null 2>&1; then
    "$python" -I -B "$setup"
else
    base_python=
    for candidate in python3 python3.13 python3.12; do
        if "$candidate" -I -B "$setup" --check-python >/dev/null 2>&1; then
            base_python="$candidate"
            break
        fi
    done
    if [ -z "$base_python" ]; then
        printf '%s\n' 'Install CPython 3.12 or 3.13 with SQLite 3.38+. See README.md.' >&2
        exit 1
    fi
    "$base_python" -I -B "$setup"
fi
exec "$python" -I -B "$root/scripts/run.py" "$@"
