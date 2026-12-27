"""Build a deterministic, importable Python Web Application blueprint ZIP."""

import argparse
import json
from pathlib import Path

from application_blueprint_studio.packages import Entry, export_package, load_package, validate_entries

from build_blueprint import license_template

SOURCE = Path(__file__).resolve().parents[1] / "blueprints" / "python-web"


def entries() -> list[Entry]:
    """Load portable source bytes with executable Linux mode and native batch line endings."""
    result = []
    for path in sorted(SOURCE.rglob("*")):
        relative = path.relative_to(SOURCE).as_posix()
        if not path.is_file() or "__pycache__" in path.parts or path.suffix == ".pyc":
            continue
        data = path.read_text(encoding="utf-8")
        if relative == "templates/launch_windows.bat":
            data = data.replace("\n", "\r\n")
        mode = 0o755 if relative == "templates/launch_linux.sh" else 0o644
        result.append(Entry(relative, data.encode("utf-8"), mode))
    result.append(Entry("templates/LICENSE", license_template().encode("utf-8"), 0o644))
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    package = validate_entries(entries())
    result = export_package(package, args.output, "zip")
    if load_package(args.output).digest != package.digest:
        raise RuntimeError("Published ZIP does not preserve the source package digest.")
    print(json.dumps({**result, "blueprint_id": package.manifest["blueprint_id"],
                      "version": package.manifest["version"], "entries": len(package.entries)}))


if __name__ == "__main__":
    main()
