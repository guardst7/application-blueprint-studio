"""Compile in memory and run the independent starter's unit/integration tests."""

import unittest
from project_tools import ROOT, from_source

from_source()
for source in sorted((ROOT / "src").rglob("*.py")):
    compile(source.read_bytes(), source.relative_to(ROOT).as_posix(), "exec")

result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.discover(str(ROOT / "tests")))
raise SystemExit(0 if result.wasSuccessful() and result.testsRun else 1)
