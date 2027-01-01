"""Validate the launch interpreter and provision pinned wheels in the project venv."""

import argparse
from importlib.metadata import version
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
REQUIREMENTS = ROOT / "requirements-runtime.txt"


def check_python() -> None:
    """Check host prerequisites without opening a window or installing software."""
    if sys.implementation.name != "cpython" or sys.version_info[:2] not in {(3, 12), (3, 13)}:
        raise RuntimeError("CPython 3.12 or 3.13 is required.")
    import sqlite3
    import tkinter

    if sqlite3.sqlite_version_info < (3, 38):
        raise RuntimeError("SQLite 3.38 or later is required.")
    tkinter.Tcl()


def check_dependencies() -> None:
    """Verify applicable pins and load the native chart and database dependencies."""
    from matplotlib.backends import backend_tkagg  # noqa: F401
    from packaging.requirements import Requirement
    from sqlalchemy import create_engine  # noqa: F401
    from zoneinfo import ZoneInfo

    for line in REQUIREMENTS.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        requirement = Requirement(line)
        if requirement.marker is None or requirement.marker.evaluate():
            if version(requirement.name) not in requirement.specifier:
                raise RuntimeError(f"The installed version does not satisfy {requirement}.")
    ZoneInfo("America/Chicago")


def prepare_environment() -> None:
    """Repair incomplete setup in place and recheck it from a fresh process."""
    python = [sys.executable, "-I", "-B"]
    probe = [*python, __file__, "--check-dependencies"]
    if subprocess.run(probe, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
        return

    print("Installing pinned analytics dependencies into .venv...", flush=True)
    pip = [*python, "-m", "pip", "--disable-pip-version-check"]
    if subprocess.run([*pip, "--version"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode:
        subprocess.run([*python, "-m", "ensurepip", "--upgrade"], check=True)
    # pip can see a distribution's metadata even when its installed files are incomplete.
    subprocess.run([*pip, "install", "--no-input", "--only-binary=:all:", "--force-reinstall",
                    "-r", str(REQUIREMENTS)], check=True)
    subprocess.run(probe, check=True)


def main() -> None:
    """Provide launcher checks and exit with actionable errors on setup failure."""
    parser = argparse.ArgumentParser(description=__doc__)
    checks = parser.add_mutually_exclusive_group()
    checks.add_argument("--check-python", action="store_true")
    checks.add_argument("--check-venv", action="store_true")
    checks.add_argument("--check-dependencies", action="store_true")
    args = parser.parse_args()
    try:
        check_python()
        if args.check_python:
            return
        if Path(sys.prefix).resolve() != ROOT / ".venv" or sys.prefix == sys.base_prefix:
            raise RuntimeError("The project .venv is missing or invalid.")
        if args.check_dependencies:
            check_dependencies()
        elif not args.check_venv:
            prepare_environment()
    except Exception as error:
        raise SystemExit(f"Analytics setup failed: {error}\n"
                         "Check Python prerequisites and wheel availability in README.md, then rerun the launcher.") from error


if __name__ == "__main__":
    main()
