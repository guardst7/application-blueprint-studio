#!/bin/sh
set -eu
project_root=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
analytics_python=${ANALYTICS_PYTHON:-"$project_root/.venv/bin/python"}
if [ ! -x "$analytics_python" ]; then
    printf '%s\n' 'Python environment missing. See README.md for setup.' >&2
    exit 1
fi
exec "$analytics_python" "$project_root/scripts/run.py" "$@"
