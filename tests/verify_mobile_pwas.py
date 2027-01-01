"""Generate a real mobile PWA palette matrix from a disposable library copy."""

import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys


CHECKOUT = Path(__file__).resolve().parents[1]
CASES = {
    "zero": (),
    "single": ("--palette", "forest-mint-dark"),
    "multi": ("--palette", "forest-mint-dark", "--palette", "warm-coral-light",
              "--default-palette", "warm-coral-light"),
}
MOBILE = ("pwa-mobile-basic", "pwa-mobile-interactive")


def main() -> None:
    """Use normal CLI entry points and retain the projects at a fresh external work path."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--packages", type=Path)
    parser.add_argument("--reference-repos", type=Path)
    args = parser.parse_args()
    root = args.work.resolve()
    if root == CHECKOUT or CHECKOUT in root.parents:
        parser.error("Choose a project directory outside the ABS checkout.")
    root.mkdir()
    data = root / "data"
    data.mkdir()
    with closing(sqlite3.connect((CHECKOUT / "db/blueprints.db").as_uri() + "?mode=ro", uri=True)) as source:
        with closing(sqlite3.connect(data / "blueprints.db")) as target:
            source.backup(target)
    (data / ".blueprints.maintenance").touch()
    environment = dict(os.environ, PYTHONPATH=str(CHECKOUT / "src"))

    def cli(*arguments):
        command = [sys.executable, "-m", "application_blueprint_studio", "--data-dir", str(data),
                   "--json", *map(str, arguments)]
        result = subprocess.run(command, cwd=CHECKOUT, env=environment, capture_output=True,
                                encoding="utf-8", timeout=90)
        if result.returncode:
            raise RuntimeError(result.stdout + result.stderr)
        return json.loads(result.stdout)["data"]

    cli("database", "initialize", "--database", "application", "--confirm")
    if args.packages:
        for key in MOBILE:
            cli("blueprint", "import", "--source", args.packages / f"{key}-1.0.0.zip")
    generation = {}
    for key in (*MOBILE, "pwa-interactive-workspace"):
        for variant, flags in CASES.items():
            if key not in MOBILE and variant != "zero":
                continue
            slug = f"{key}-{variant}"
            setup = json.loads((CHECKOUT / "blueprints" / key / "examples/default.json").read_bytes())
            setup.pop("blueprint_version", None)
            setup["repository_parent"] = str(root)
            setup["project"].update(slug=slug, identifier=slug.replace("-", "_"))
            config = root / f"{slug}.json"
            config.write_text(json.dumps(setup), encoding="utf-8")
            plan = cli("project", "plan", "--config", config, *flags)
            result = cli("project", "create", "--config", config, "--allow-execute", *flags)
            assert result["verification"] == "passed"
            provenance = json.loads((root / slug / ".abs-provenance.json").read_bytes())
            assert plan["digest"] == provenance["digest"]
            generation[slug] = {"destination": str(root / slug), "digest": plan["digest"],
                                "verification": result["verification"]}
            print(f"{slug}: passed", flush=True)
    if args.reference_repos:
        for folder, alias in (("say-it-here", "say"), ("take-my-meds", "meds"), ("chord-room", "chord")):
            shutil.copytree(args.reference_repos / folder / "dist", root / "references" / alias / "dist")
    (root / "generation.json").write_text(json.dumps(generation, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
