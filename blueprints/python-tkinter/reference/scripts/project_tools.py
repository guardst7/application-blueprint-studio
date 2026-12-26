"""Locate the standalone project entry point without depending on ABS."""

import os
from pathlib import Path
import sys
import tomllib

ROOT = Path(__file__).resolve().parents[1]
PROJECT = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
COMMAND, TARGET = next(iter(PROJECT["gui-scripts"].items()))
MODULE = TARGET.split(":", 1)[0].split(".", 1)[0]
HOST = "windows" if os.name == "nt" else "linux"


def from_source() -> None:
    """Run checked-out project code without installing it or modifying its tree."""
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(ROOT / "src"))
