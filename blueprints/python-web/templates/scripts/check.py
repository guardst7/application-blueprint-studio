"""Run dependency-free generation checks and, optionally, generated web tests."""

import argparse
from pathlib import Path
import sys
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from project import ROOT

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--web", action="store_true")
args = parser.parse_args()
for source in sorted((ROOT / "src").rglob("*.py")):
    compile(source.read_bytes(), source.relative_to(ROOT).as_posix(), "exec")

loader = unittest.TestLoader()
suite = loader.discover(str(ROOT / "tests"), pattern="test_core.py")
if args.web:
    suite.addTests(loader.discover(str(ROOT / "tests"), pattern="test_web.py"))
result = unittest.TextTestRunner(verbosity=2).run(suite)
raise SystemExit(0 if result.wasSuccessful() and result.testsRun else 1)
