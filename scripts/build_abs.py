"""Build and exercise an Application Blueprint Studio distribution on this host."""

from __future__ import annotations

import argparse
import importlib.metadata as metadata
import json
import os
from pathlib import Path
import platform
import shutil
import sqlite3
import subprocess
import sys
import tempfile

from application_blueprint_studio import __version__
from application_blueprint_studio.domain import canonical, digest
from application_blueprint_studio.filesystem import checked_path, no_replace
from application_blueprint_studio.processes import platform_id

ROOT = Path(__file__).resolve().parents[1]
PIN = "6.16.0"
NAME = "abs-studio"
RUNTIME = ("attrs", "Jinja2", "jsonschema", "jsonschema-specifications", "MarkupSafe", "referencing", "rpds-py", "typing-extensions")
BUILD = ("PyInstaller", "pyinstaller-hooks-contrib", "altgraph", "packaging", "setuptools", "wheel", "pefile", "pywin32-ctypes")


def _python_license_files(destination: Path, tcl_version: str) -> list[str]:
    prefixes = (Path(sys.base_prefix), Path(sys.base_prefix) / "share")
    candidates = {
        "python": [prefix / name for prefix in prefixes for name in ("LICENSE.txt", "LICENSE", "doc/python3/copyright")],
        "tcl": [Path(sys.base_prefix) / "tcl" / "tcl8.6" / "tcllicense.terms", Path("/usr/share/doc/tcl8.6/copyright"),
                ROOT / "docs" / "licenses" / f"tcl-{tcl_version}.terms"],
        "tk": [Path(sys.base_prefix) / "tcl" / "tk8.6" / "license.terms", Path("/usr/share/doc/tk8.6/copyright")],
    }
    missing = []
    for name, paths in candidates.items():
        source = next((path for path in paths if path.is_file()), None)
        if source:
            shutil.copyfile(source, destination / (name + "-LICENSE.txt"))
        else:
            missing.append(name)
    return missing


def notices(directory: Path, tcl_version: str) -> dict:
    """Copy observed runtime and build-tool notices and record missing native notices."""
    directory.mkdir()
    packages = []
    for scope, names in (("runtime", RUNTIME), ("build", BUILD)):
        for name in names:
            try:
                distribution = metadata.distribution(name)
            except metadata.PackageNotFoundError:
                continue
            files = []
            for file in distribution.files or ():
                if not any(part.endswith(".dist-info") for part in file.parts):
                    continue
                if not any(hint in file.name.upper() for hint in ("LICENSE", "COPYING", "NOTICE")):
                    continue
                source = Path(distribution.locate_file(file))
                name_path = directory / (name + "-" + distribution.version) / file
                if source.is_file():
                    name_path.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(source, name_path)
                    files.append(name_path.relative_to(directory).as_posix())
            license_id = distribution.metadata.get("License-Expression")
            if not license_id:
                classifiers = [value.removeprefix("License :: OSI Approved :: ")
                               for value in distribution.metadata.get_all("Classifier", []) if value.startswith("License :: OSI Approved :: ")]
                license_id = ", ".join(classifiers) or (distribution.metadata.get("License") or "").split("\n", 1)[0]
            packages.append({"name": name, "version": distribution.version, "scope": scope,
                             "license_metadata": license_id, "notice_files": files})
    return {"packages": packages, "missing_native_notice_files": _python_license_files(directory, tcl_version)}


def _environment(root: Path) -> dict:
    env = {key: value for key, value in os.environ.items() if key not in {"PYTHONPATH", "PYTHONHOME", "TCL_LIBRARY", "TK_LIBRARY"}}
    env.update(PYTHONUSERBASE=str(root / "userbase"), PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1",
               PYINSTALLER_CONFIG_DIR=str(root / "cache"), PIP_NO_INDEX="1", PIP_NO_CACHE_DIR="1")
    return env


def _installed_smoke(bundle: Path, root: Path, environment: dict) -> dict:
    """Exercise the exact standalone GUI plus CLI against absent and corrupt libraries."""
    executable = bundle / (NAME + (".exe" if os.name == "nt" else ""))
    profile = root / "standalone-profile"
    command = [str(executable), "--data-dir", str(profile)]

    def call(arguments: list[str], *, seconds: int = 30) -> subprocess.CompletedProcess:
        return subprocess.run([*command, *arguments], cwd=root, env=environment, capture_output=True,
                              text=True, encoding="utf-8", timeout=seconds, check=True)

    before = json.loads(call(["--json", "doctor"]).stdout)["data"]
    if before["databases"]["blueprints"]["code"] != "database-missing":
        raise RuntimeError("Standalone CLI did not report absent library.")
    absent = root / "gui-absent.json"
    call(["gui", "--smoke", "--smoke-report", str(absent)], seconds=90)
    for name in ("application", "blueprints"):
        call(["--json", "database", "initialize", "--database", name, "--confirm"])
    (profile / "blueprints.db").write_bytes(b"corrupt disposable fixture")
    corrupt = root / "gui-corrupt.json"
    call(["gui", "--smoke", "--smoke-report", str(corrupt)], seconds=90)
    results = {key: json.loads(path.read_text(encoding="utf-8")) for key, path in (("absent", absent), ("corrupt", corrupt))}
    if (any(item["status"] != "passed" or item["platform"] != sys.platform for item in results.values())
            or results["corrupt"]["database_states"]["blueprints"]["status"] != "recovery"
            or results["corrupt"]["database_states"]["application"]["status"] != "available"):
        raise RuntimeError("Standalone GUI failed the documented recovery acceptance check.")
    return results


def build(output: Path) -> dict:
    """Publish a native onedir archive, Python wheel, notices and actual smoke evidence."""
    if metadata.version("PyInstaller") != PIN:
        raise RuntimeError(f"Install pinned PyInstaller {PIN} from the native wheelhouse.")
    host = platform_id()
    output = checked_path(output.absolute(), missing=True)
    output.parent.mkdir(parents=True, exist_ok=True)
    if os.path.lexists(output):
        raise FileExistsError(f"Choose a new build output: {output}")
    with tempfile.TemporaryDirectory(dir=output.parent, prefix=f".abs-{host}-build-") as temp:
        root = Path(temp)
        stage = root / "release"
        stage.mkdir()
        environment = _environment(root)
        wheel_dir = stage / "wheel"
        wheel_dir.mkdir()
        subprocess.run([sys.executable, "-m", "pip", "wheel", "--no-deps", "--no-build-isolation", "--no-index",
                        "--wheel-dir", str(wheel_dir), str(ROOT)], cwd=root, env=environment, timeout=300, check=True)
        module = ROOT / "src" / "application_blueprint_studio"
        argv = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--log-level", "WARN", "--onedir",
                "--name", NAME, "--paths", str(ROOT / "src"), "--specpath", str(root / "spec"),
                "--workpath", str(root / "build"), "--distpath", str(root / "dist")]
        for source, destination in ((ROOT / "db" / "migrations", "migrations"), (ROOT / "docs" / "schemas", "schemas"),
                                    (ROOT / "docs", "docs")):
            argv.extend(["--add-data", f"{source}:application_blueprint_studio/resources/{destination}"])
        argv += ["--recursive-copy-metadata", "jsonschema", "--recursive-copy-metadata", "Jinja2", str(module / "__main__.py")]
        subprocess.run(argv, cwd=root, env=environment, timeout=600, check=True)
        bundle = root / "dist" / NAME
        smoke = _installed_smoke(bundle, root, environment)
        shutil.copytree(bundle, stage / NAME, symlinks=True)
        inventory = notices(stage / NAME / "licenses", smoke["absent"]["tk"])
        shutil.copyfile(ROOT / "README.md", stage / NAME / "README.md")
        shutil.copyfile(ROOT / "docs" / "LICENSE-INVENTORY.md", stage / NAME / "LICENSE-INVENTORY.md")
        archive = Path(shutil.make_archive(str(stage / f"{NAME}-{__version__}-{host}"),
                                          "zip" if host == "windows" else "gztar", root_dir=stage, base_dir=NAME))
        wheel = next(wheel_dir.glob("*.whl"))
        evidence = {"version": __version__, "platform": host, "machine": platform.machine(), "python": platform.python_version(),
                    "sqlite": sqlite3.sqlite_version, "pyinstaller": PIN, "smoke": smoke, "license_inventory": inventory,
                    "archive": {"name": archive.name, "sha256": digest(archive.read_bytes())},
                    "wheel": {"name": wheel.name, "sha256": digest(wheel.read_bytes())}}
        (stage / "build-evidence.json").write_bytes(canonical(evidence) + b"\n")
        no_replace(stage, output)
    return {"output": str(output), **evidence}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    print(json.dumps(build(parser.parse_args().output), indent=2))
