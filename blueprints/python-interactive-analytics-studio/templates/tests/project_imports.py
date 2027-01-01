"""Resolve the project module selected through the generation setup."""

import importlib
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

def module(suffix):
    return importlib.import_module("{{ project.identifier | identifier }}." + suffix)
