"""Prepare the generated project's private environment when its launcher is run."""

import argparse
from contextlib import contextmanager
from importlib.metadata import version
import os
from pathlib import Path
import platform
import sqlite3
import subprocess
import sys
import venv

ROOT = Path(__file__).resolve().parents[1]
ENVIRONMENT = ROOT / ".venv"
REQUIREMENTS = ROOT / "requirements.txt"
INTERPRETER = ENVIRONMENT / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
GREENLET_ARCHITECTURES = {"amd64", "x86_64", "aarch64", "arm64", "ppc64le", "win32"}


def check_python() -> None:
    """Require the supported CPython and SQLite versions before setting up."""
    if sys.implementation.name != "cpython" or sys.version_info[:2] not in {(3, 12), (3, 13)}:
        raise RuntimeError("Use CPython 3.12 or 3.13.")
    if sqlite3.sqlite_version_info < (3, 38):
        raise RuntimeError("Use Python with SQLite 3.38 or later.")


def check_dependencies() -> None:
    """Check exact applicable pins and import the app without opening its database."""
    if Path(sys.prefix).resolve() != ENVIRONMENT.resolve() or sys.prefix == sys.base_prefix:
        raise RuntimeError("The interpreter is outside the project environment.")
    for line in REQUIREMENTS.read_text(encoding="utf-8").splitlines():
        pin, marker, _ = line.partition(";")
        name, expected = pin.strip().split("==")
        if marker and name == "greenlet" and platform.machine().lower() not in GREENLET_ARCHITECTURES:
            continue
        if version(name) != expected:
            raise RuntimeError(f"Expected {name} {expected}.")
    from importlib import import_module
    from project import PACKAGE
    import_module(f"{PACKAGE}.server")


@contextmanager
def configuration_lock():
    """Serialize environment creation and repair for this project only."""
    ENVIRONMENT.mkdir(exist_ok=True)
    with (ENVIRONMENT / ".setup.lock").open("a+b") as guard:
        if os.name == "nt":
            import msvcrt
            guard.seek(0)
            try:
                msvcrt.locking(guard.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as error:
                raise RuntimeError("Another launcher is setting up this project. Try again when it finishes.") from error
        else:
            import fcntl
            try:
                fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as error:
                raise RuntimeError("Another launcher is setting up this project. Try again when it finishes.") from error
        yield


def prepare_environment() -> None:
    """Create or repair the environment in place, then check it in a fresh interpreter."""
    with configuration_lock():
        interpreter = [str(INTERPRETER), "-I", "-B"]
        command = [*interpreter, __file__]
        if not INTERPRETER.is_file() or subprocess.run(
            [*command, "--check-venv"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        ).returncode:
            print("Creating the project Python environment...", flush=True)
            venv.EnvBuilder(with_pip=False).create(ENVIRONMENT)

        probe = [*command, "--check-dependencies"]
        if subprocess.run(probe, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
            return
        print("Installing the pinned web analytics dependencies...", flush=True)
        pip = [*interpreter, "-m", "pip", "--disable-pip-version-check"]
        if subprocess.run([*pip, "--version"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode:
            subprocess.run([*interpreter, "-m", "ensurepip", "--upgrade"], check=True)
        subprocess.run([*pip, "install", "--no-input", "--only-binary=:all:", "--force-reinstall",
                        "-r", str(REQUIREMENTS)], check=True)
        subprocess.run(probe, check=True)


def main() -> None:
    """Return diagnostic failures to the visible launcher."""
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
        if args.check_venv and (Path(sys.prefix).resolve() != ENVIRONMENT.resolve() or sys.prefix == sys.base_prefix):
            raise RuntimeError("The interpreter is outside the project environment.")
        if args.check_dependencies:
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            check_dependencies()
        elif not args.check_venv:
            prepare_environment()
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError, ImportError) as error:
        raise SystemExit(f"Web analytics setup failed: {error}\n"
                         "Check the Python and wheel setup in README.md, then rerun the launcher.") from None


if __name__ == "__main__":
    main()
