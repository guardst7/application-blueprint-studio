"""Resolve the generated project source from its own location."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = {{ project.identifier | py_literal }}
sys.path.insert(0, str(ROOT / "src"))
