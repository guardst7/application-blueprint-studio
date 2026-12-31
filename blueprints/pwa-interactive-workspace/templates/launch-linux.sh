#!/bin/sh
set -eu
if ! command -v node >/dev/null 2>&1; then
    echo "Install Node.js 22 or newer and make sure node is on PATH." >&2
    exit 1
fi
project_dir=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
exec node "$project_dir/build/serve.mjs" "$@"
