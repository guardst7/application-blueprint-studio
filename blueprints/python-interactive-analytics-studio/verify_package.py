"""Verify a reviewed package through ABS in a new disposable test directory."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--work", required=True, type=Path)
    parser.add_argument("--palettes", type=Path, help="Directory containing slate-blue light/dark palette packages")
    args = parser.parse_args()
    source = Path(__file__).resolve().parent
    work = args.work.resolve()
    work.mkdir()
    library = work / "library"
    env = os.environ.copy()
    env["PYTHONPATH"] = str(source.parents[1] / "src")
    env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env["PATH"]

    def cli(*command):
        result = subprocess.run(
            [sys.executable, "-m", "application_blueprint_studio", "--data-dir", str(library), "--json", *command],
            cwd=work, env=env, text=True, capture_output=True, encoding="utf-8", timeout=90,
        )
        try:
            response = json.loads(result.stdout)
        except ValueError as error:
            raise RuntimeError(f"{command}: {result.stdout}\n{result.stderr}") from error
        if result.returncode:
            raise RuntimeError(f"{command}: {json.dumps(response)}\n{result.stderr}")
        print(" ".join(command[:2]), response["status"], flush=True)
        return response

    for database in ("application", "blueprints"):
        cli("database", "initialize", "--database", database, "--confirm")
    archive = args.archive.resolve()
    installed = cli("blueprint", "import", "--source", str(archive))
    key = "python-interactive-analytics-studio"
    metadata = cli("blueprint", "metadata", "show", "--id", key)
    modes = {"zero": ([], None)}
    if args.palettes:
        light, dark = "slate-blue-light", "slate-blue-dark"
        for palette in (light, dark):
            cli("palette", "import", "--source", str((args.palettes / palette).resolve()))
        modes.update(one=([dark], dark), multiple=([light, dark], light))
    template = json.loads((source / "examples" / "default.json").read_text(encoding="utf-8"))
    generated = {}
    for mode, (palettes, default) in modes.items():
        setup = template | {"repository_parent": str(work), "palettes": palettes}
        setup["project"] = template["project"] | {"slug": f"analytics-{mode}", "identifier": f"analytics_{mode}"}
        if default:
            setup["default_palette"] = default
        path = work / f"setup-{mode}.json"
        path.write_text(json.dumps(setup, indent=2), encoding="utf-8")
        plan = cli("project", "plan", "--config", str(path))
        create = cli("project", "create", "--config", str(path), "--allow-execute")
        generated[mode] = {"path": str(work / setup["project"]["slug"]), "create": create, "plan": plan}
    verified = cli("database", "check", "--database", "blueprints")
    (work / "evidence.json").write_text(json.dumps(dict(
        installed=installed, metadata=metadata, generated=generated, checked=verified
    ), indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
