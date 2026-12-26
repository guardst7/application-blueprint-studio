"""Run a real Tcl/Tk desktop session with a disposable local profile."""

import importlib
from pathlib import Path
from tempfile import TemporaryDirectory
from project_tools import TARGET, from_source

from_source()
module, function = TARGET.split(":", 1)
with TemporaryDirectory(prefix="starter-native-") as directory:
    root = Path(directory)
    run = getattr(importlib.import_module(module), function)
    raise SystemExit(run(["--data-dir", str(root / "data"), "--smoke", "--smoke-report", str(root / "smoke.json")]))
