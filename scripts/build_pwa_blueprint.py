"""Assemble an ABS PWA authoring tree into a deterministic package."""

import argparse
import json
from pathlib import Path

from application_blueprint_studio.packages import Entry, export_package, load_package, validate_entries
from build_blueprint import license_template

SOURCE = Path(__file__).resolve().parents[1] / "blueprints" / "pwa-interactive-workspace"


def entries(source: Path = SOURCE) -> list[Entry]:
    """Preserve binary icons and normalize portable text and launcher modes."""
    result = []
    for path in sorted(source.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(source).as_posix()
        if path.suffix == ".png":
            data = path.read_bytes()
        else:
            text = path.read_text(encoding="utf-8")
            if relative == "templates/launch-windows.bat":
                text = text.replace("\n", "\r\n")
            data = text.encode("utf-8")
        mode = 0o755 if relative == "templates/launch-linux.sh" else 0o644
        result.append(Entry(relative, data, mode))
    result.append(Entry("templates/LICENSE", license_template().encode("utf-8"), 0o644))
    return result


def main() -> None:
    """Publish a ZIP and verify the portable package survives the import reader."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--blueprint",
        choices=("pwa-interactive-workspace", "pwa-mobile-basic", "pwa-mobile-interactive"),
        default=SOURCE.name,
    )
    args = parser.parse_args()
    package = validate_entries(entries(SOURCE.with_name(args.blueprint)))
    result = export_package(package, args.output, "zip")
    if load_package(args.output).digest != package.digest:
        raise RuntimeError("Published ZIP did not preserve the package digest.")
    print(json.dumps({**result, "entries": len(package.entries)}))


if __name__ == "__main__":
    main()
