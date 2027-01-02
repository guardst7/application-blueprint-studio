"""Import, round-trip, inspect, and generate from the release in a disposable ABS library."""

import argparse
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

SOURCE = Path(__file__).resolve().parent
CHECKOUT = SOURCE.parents[1]
VERSION = json.loads((SOURCE / "blueprint.json").read_bytes())["version"]
ARCHIVE = CHECKOUT / "artifacts/blueprints" / f"{SOURCE.name}-{VERSION}.zip"
CASES = {
    "zero": (),
    "single": ("forest-mint-dark",),
    "multi": ("forest-mint-dark", "warm-coral-light"),
}


def verify(root: Path) -> None:
    """Publish each setup under a new test root outside the ABS checkout."""
    if root.exists() or root.is_relative_to(CHECKOUT):
        raise ValueError("Choose a new verification root outside the ABS checkout.")
    library = root / "verification-library"
    library.mkdir(parents=True)
    command = [sys.executable, "-m", "application_blueprint_studio", "--data-dir", str(library), "--json"]
    environment = dict(os.environ, PYTHONPATH=str(CHECKOUT / "src"))

    def call(*args: str, expected: int = 0) -> dict:
        completed = subprocess.run([*command, *args], env=environment, text=True, encoding="utf-8",
                                   capture_output=True, cwd=CHECKOUT, timeout=90)
        result = json.loads(completed.stdout)
        if completed.returncode != expected:
            raise RuntimeError(result)
        print(result["command"], result["status"], flush=True)
        return result

    for name in ("blueprints", "application"):
        call("database", "initialize", "--database", name, "--confirm")
    src = sqlite3.connect((CHECKOUT / "db/blueprints.db").as_uri() + "?mode=ro", uri=True)
    try:
        for key in CASES["multi"]:
            row = src.execute(
                "SELECT content FROM color_palette_entries WHERE palette_id=? AND path='tokens.json'",
                (key,),
            ).fetchone()
            if row is None:
                raise RuntimeError(f"The checkout library needs the {key} palette for this test.")
            folder = root / key
            folder.mkdir()
            (folder / "tokens.json").write_bytes(row[0])
            call("palette", "import", "--source", str(folder))
    finally:
        src.close()

    identity = ("--id", SOURCE.name, "--version", VERSION)
    call("blueprint", "import", "--source", str(ARCHIVE))
    call("blueprint", "show", *identity, "--files")
    sealed = root / "sealed.zip"
    call("blueprint", "export", *identity, "--output", str(sealed), "--format", "zip")
    assert sealed.read_bytes() == ARCHIVE.read_bytes()
    rejected = call("blueprint", "import", "--source", str(ARCHIVE), expected=4)
    assert rejected["diagnostics"][0]["code"] == "version-exists"
    for case, palettes in CASES.items():
        sample = "configured" if case == "multi" else "default"
        setup = json.loads((SOURCE / f"examples/{sample}.json").read_bytes())
        setup["repository_parent"] = str(root)
        setup["project"].update(slug=f"analytics-web-{case}", identifier="studio_web")
        setup["palettes"] = list(palettes)
        if case == "multi":
            setup["default_palette"] = "warm-coral-light"
        config = root / f"{case}.json"
        config.write_text(json.dumps(setup), encoding="utf-8")
        call("project", "create", "--config", str(config), "--allow-execute")
        package = root / setup["project"]["slug"] / "src/studio_web"
        bundle = json.loads((package / "palette-bundle.json").read_bytes())
        assert set(item["id"] for item in bundle["palettes"]) == set(palettes)
        assert bundle["default"] == (palettes[-1] if palettes else None)
    bad = json.loads((root / "zero.json").read_bytes())
    bad["options"]["default_port"] = 80
    invalid = root / "invalid.json"
    invalid.write_text(json.dumps(bad), encoding="utf-8")
    call("project", "plan", "--config", str(invalid), expected=2)
    call("database", "check", "--database", "blueprints")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    verify(parser.parse_args().root.resolve())
