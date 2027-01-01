"""Run generated unit and SQLite tests, with optional native-Tk verification."""

import argparse
import os
from pathlib import Path
import subprocess
import sys

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--native", action="store_true")
parser.add_argument("--screens", type=Path)
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
env = os.environ.copy()
env["PYTHONPATH"] = os.pathsep.join((str(root / "src"), str(root / "tests"), env.get("PYTHONPATH", "")))
subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"], cwd=root, env=env, check=True)
if args.native:
    command = [sys.executable, "tests/native_gui.py"]
    if args.screens:
        command += ["--screens", str(args.screens.resolve())]
    subprocess.run(command, cwd=root, env=env, check=True)
