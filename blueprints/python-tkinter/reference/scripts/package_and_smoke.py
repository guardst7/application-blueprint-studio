"""Build and exercise this host's standalone bundle using preinstalled tooling."""

import argparse
from importlib.metadata import PackageNotFoundError, version
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from project_tools import COMMAND, HOST, MODULE, PROJECT, ROOT

PIN = "6.16.0"


def build(output: Path | None) -> None:
    """Build from reviewed local tools and require a real standalone GUI smoke report."""
    try:
        if version("pyinstaller") != PIN:
            raise ValueError("version mismatch")
    except (PackageNotFoundError, ValueError):
        raise SystemExit(f"Install reviewed PyInstaller {PIN} in this interpreter from the native wheelhouse.") from None
    if output is not None and os.path.lexists(output):
        raise SystemExit("Choose a new output directory for the native bundle.")
    with TemporaryDirectory(prefix=f"starter-build-{HOST}-") as directory:
        root = Path(directory)
        command = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--log-level", "WARN",
                   "--onedir", "--name", COMMAND, "--paths", str(ROOT / "src"), "--specpath", str(root / "spec"),
                   "--workpath", str(root / "build"), "--distpath", str(root / "dist")]
        if os.name == "nt":
            command.append("--windowed")
        palette = ROOT / "src" / MODULE / "palette-bundle.json"
        if palette.is_file():
            command.extend(["--add-data", f"{palette}:{MODULE}"])
        command.append(str(ROOT / "src" / MODULE / "__main__.py"))
        subprocess.run(command, cwd=root, check=True, timeout=600)
        bundle = root / "dist" / COMMAND
        launcher = bundle / (COMMAND + (".exe" if os.name == "nt" else ""))
        report = root / "smoke.json"
        subprocess.run([str(launcher), "--data-dir", str(root / "profile"), "--smoke", "--smoke-report", str(report)],
                       cwd=root, check=True, timeout=90)
        result = json.loads(report.read_text(encoding="utf-8"))
        if result["status"] != "passed" or result["platform"] != sys.platform or not (root / "profile" / "records.sqlite3").is_file():
            raise SystemExit("Packaged desktop did not produce a verified native smoke report.")
        if output is not None:
            output.mkdir(parents=True, exist_ok=False)
            shutil.copytree(bundle, output / COMMAND)
            for path in ("README.md", "LICENSE", "docs/LICENSE-NOTICES.md"):
                source = ROOT / path
                if source.is_file():
                    shutil.copy2(source, output / source.name)
        print(json.dumps({"event": "standalone-smoke", "host": HOST, "version": PROJECT["version"],
                          "pyinstaller": PIN, "smoke": result, "output": str(output) if output else None}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    build(parser.parse_args().output)
