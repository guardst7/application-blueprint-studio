"""Assemble and verify the Tkinter reference as an importable v1 ZIP or folder."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from application_blueprint_studio.packages import Entry, export_package, load_package, validate_entries

SOURCE = Path(__file__).resolve().parents[1] / "blueprints" / "python-tkinter"
REFERENCE = SOURCE / "reference"
IGNORE = {"__pycache__", "build", "dist", ".venv"}
FIELDS = {"NAME": "project.name", "IDENTIFIER": "project.identifier", "VERSION": "project.version",
          "AUTHOR": "project.author", "DESCRIPTION": "project.description", "LICENSE": "project.license",
          "INITIAL_THEME": "options.initial_theme", "INCLUDE_DEMO": "options.include_demo_data",
          "INCLUDE_RELATIONAL": "options.include_relational_example"}


def read_source(path: Path) -> bytes:
    """Use LF UTF-8 on either build host for deterministic portable source bytes."""
    return path.read_text(encoding="utf-8").encode("utf-8")


def transform(relative: str, text: str) -> str:
    """Parameterize only reviewed locations in the already functional reference."""
    if relative == "src/studio_starter/config.py":
        lines = text.splitlines(keepends=True)
        result = []
        for line in lines:
            name = line.partition(" = ")[0]
            result.append(f"{name} = {{{{ {FIELDS[name]} | py_literal }}}}\n" if name in FIELDS else line)
        if sum(line.partition(" = ")[0] in FIELDS for line in lines) != len(FIELDS):
            raise ValueError("Reference configuration declarations changed.")
        return "".join(result)
    if relative == "src/studio_starter/__main__.py":
        return text.replace("from studio_starter.app", "from {{ project.identifier | identifier }}.app")
    if relative == "pyproject.toml":
        return (text.replace('name = "studio-starter"', "name = {{ project.slug | json_value }}")
                .replace('version = "0.1.0"', "version = {{ project.version | json_value }}")
                .replace('description = "A practical desktop starter with a local record library"',
                         "description = {{ project.description | json_value }}\nauthors = [{name = {{ project.author | json_value }}}]\nlicense-files = [\"LICENSE\"]")
                .replace('studio-starter = "studio_starter.app:main"',
                         '{{ project.slug | json_value }} = "{{ project.identifier | identifier }}.app:main"'))
    if relative == "README.md":
        return (text.replace("# Studio Starter", "# {{ project.name | html_text }}")
                .replace("A practical desktop starter with a local record library.", "{{ project.description | html_text }}")
                .replace("If you enabled the relational example during generation, open **Relationships** and see the "
                         "[Collections and Items guide](docs/RELATIONSHIPS.md). The independent reference source enables "
                         "the example for development.\n\n",
                         "{% if options.include_relational_example == true %}Open **Relationships** and see the "
                         "[Collections and Items guide](docs/RELATIONSHIPS.md).\n\n{% endif %}")
                .replace("<identifier>", "{{ project.identifier | identifier }}")
                .replace("<slug>", "{{ project.slug | html_text }}"))
    return text


def license_template() -> str:
    """Embed exact approved license texts with a declarative project-license branch."""
    chunks = []
    for index, selected in enumerate(("MIT", "Apache-2.0", "GPL-3.0-only", "proprietary")):
        directive = "if" if index == 0 else "elif"
        chunks.append(f"{{% {directive} project.license == {selected!r} %}}")
        chunks.append((SOURCE / "licenses" / f"{selected}.txt").read_text(encoding="utf-8").strip() + "\n")
    chunks.append("{% endif %}")
    return "".join(chunks)


def entries() -> list[Entry]:
    """Return a complete portable in-memory package with host-independent modes."""
    items = [Entry(name, read_source(SOURCE / name), 0o644) for name in
             ("blueprint.json", "schema.json", "README.md", "LICENSE", "CHANGELOG.md", "docs/options.md",
              "docs/ui-evaluation.md", "docs/verification.md",
              "examples/default.json", "examples/demo.json", "examples/relational.json")]
    for path in sorted(REFERENCE.rglob("*")):
        relative = path.relative_to(REFERENCE)
        if not path.is_file() or any(part in IGNORE or part.endswith((".egg-info", ".pyc")) for part in relative.parts):
            continue
        if relative.as_posix() == "LICENSE":
            continue
        mapped = "/".join("__PROJECT_ID__" if component == "studio_starter" else component for component in relative.parts)
        text = transform(relative.as_posix(), read_source(path).decode("utf-8"))
        if mapped == "launch-windows.bat":
            text = text.replace("\n", "\r\n")
        mode = 0o755 if mapped == "launch-linux.sh" else 0o644
        items.append(Entry(f"templates/{mapped}", text.encode("utf-8"), mode))
    items.append(Entry("templates/LICENSE", license_template().encode("utf-8"), 0o644))
    items.append(Entry("templates/docs/DEMO-DATA.md", b"# Demo record\n\nThe labeled example is created only on the first launch. Open Data to edit or delete it.\n", 0o644))
    return items


def main() -> int:
    """Publish a new portable package and check the result with the importer."""
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output", type=Path, required=True)
    cli.add_argument("--format", choices=("zip", "directory"), default="zip")
    args = cli.parse_args()
    package = validate_entries(entries())
    result = export_package(package, args.output, args.format)
    published = load_package(args.output)
    if args.format == "zip" and published.digest != package.digest:
        raise RuntimeError("Published ZIP did not preserve the complete package digest.")
    if args.format == "directory":
        if [(entry.path, entry.content) for entry in published.entries] != [(entry.path, entry.content) for entry in package.entries]:
            raise RuntimeError("Published folder did not preserve the package paths and bytes.")
        result.update(digest=published.digest, mode_loss=published.digest != package.digest)
    print(json.dumps({**result, "blueprint_id": package.manifest["blueprint_id"],
                      "version": package.manifest["version"], "entries": len(package.entries)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
