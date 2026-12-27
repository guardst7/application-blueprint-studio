#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
python="$root/.venv/bin/python"
if [ ! -x "$python" ]; then
    printf '%s\n' 'Project Python environment missing. From the project directory, run:' \
        '  python3 -m venv .venv' '  .venv/bin/python -m pip install -r requirements.txt' >&2
    exit 1
fi
exec "$python" -I -B "$root/scripts/run.py" "$@"
