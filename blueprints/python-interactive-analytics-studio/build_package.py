"""Build a portable and deterministic ABS contract v1 archive."""

import argparse
import json
from pathlib import Path

from application_blueprint_studio.packages import Entry, export_package, load_package, validate_entries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    source = Path(__file__).resolve().parent
    paths = [source / name for name in ("blueprint.json", "blueprint-metadata.json", "schema.json",
                                        "README.md", "CHANGELOG.md", "LICENSE")]
    for directory in ("templates", "examples"):
        paths.extend(path for path in (source / directory).rglob("*") if path.is_file()
                     and not any(part in {"__pycache__", ".venv", "build", "dist"} for part in path.relative_to(source).parts)
                     and path.suffix not in {".pyc", ".db", ".db-wal", ".db-shm"})
    entries = []
    for path in sorted(paths):
        relative = path.relative_to(source).as_posix()
        data = path.read_bytes() if path.suffix == ".png" else path.read_text(encoding="utf-8").encode("utf-8")
        if path.suffix == ".bat":
            data = data.replace(b"\n", b"\r\n")
        entries.append(Entry(relative, data, 0o755 if path.suffix == ".sh" else 0o644))
    package = validate_entries(entries)
    result = export_package(package, args.output, "zip")
    published = load_package(args.output)
    if published.digest != package.digest:
        raise RuntimeError("Built ZIP failed digest round-trip.")
    print(json.dumps({**result, "entries": len(package.entries), "digest": package.digest}))


if __name__ == "__main__":
    main()
