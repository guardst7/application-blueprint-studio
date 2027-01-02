"""Compile generated sources and optionally run the real Flask and SQLite tests."""

import argparse
from pathlib import Path
import json
import sqlite3
import sys
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from project import PACKAGE, ROOT


def main() -> int:
    """Run without installing dependencies during ABS generation."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--web", action="store_true", help="Run the tests in the prepared project environment")
    args = parser.parse_args()
    if sys.implementation.name != "cpython" or sys.version_info[:2] not in {(3, 12), (3, 13)}:
        parser.error("Use CPython 3.12 or 3.13.")
    if sqlite3.sqlite_version_info < (3, 38):
        parser.error("Use SQLite 3.38 or later.")
    for directory in ("src", "scripts", "tests"):
        for source in sorted((ROOT / directory).rglob("*.py")):
            compile(source.read_bytes(), source.relative_to(ROOT).as_posix(), "exec")
    bundle = ROOT / "src" / PACKAGE / "palette-bundle.json"
    data = json.loads(bundle.read_text(encoding="utf-8"))
    if data["default"] not in {None, *(item["id"] for item in data["palettes"])}:
        parser.error("The generated palette default was not included in the bundle.")
    if args.web:
        suite = unittest.TestLoader().discover(str(ROOT / "tests"))
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        return 0 if result.wasSuccessful() and result.testsRun else 1
    print("Generated Python source and palette bundle checked. Run scripts/check.py --web after setup.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
