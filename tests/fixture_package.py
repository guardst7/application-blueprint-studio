"""Create the synthetic schema-driven blueprint used only for contract tests."""

from application_blueprint_studio.domain import canonical
from application_blueprint_studio.packages import Entry, METADATA_FILE, export_package, validate_entries


def config(parent="__ABS_TEST_ROOT__", *, summary="A test project", slug="example", options=None, targets=None):
    return {"contract_version": 1, "blueprint_id": "synthetic-contract", "repository_parent": str(parent),
            "project": {"name": "Fixture Project", "slug": slug, "identifier": "fixture_app", "version": "0.1.0",
                        "author": "Fixture", "description": summary, "license": "MIT"},
            "targets": targets or ["windows", "linux"], "options": options or {},
            "git": {"initialize": False, "initial_commit": False}}


def fixture(version="1.0.0", *, manifest_update=None, schema_update=None, targets=None):
    targets = targets or ["windows", "linux"]
    manifest = {"contract_version": 1, "blueprint_id": "synthetic-contract", "version": version,
                "display_name": "Synthetic Contract", "description": "Fixture for engine regression tests",
                "category": "test", "target_platforms": targets, "mandatory_features": ["sample"],
                "tools": [{"id": "python", "executable": "python", "requirement": "Python 3.12+"}],
                "file_rules": [{"path": "__PROJECT_ID__/sample.py", "mode": "render"},
                               {"path": "variant.txt", "mode": "copy", "when_option": {"key": "demo", "equals": True}}],
                "checks": [{"id": phase, "phase": phase, "platforms": targets, "tool": "python",
                            "argv": ["check.py"], "cwd": ".", "timeout_seconds": 15}
                           for phase in ("generation", "certification")],
                "certification_samples": ["examples/default.json"]}
    schema = {"$schema": "https://json-schema.org/draft/2020-12/schema", "type": "object",
              "properties": {"demo": {"type": "boolean", "default": False, "description": "Include the variant."}},
              "required": ["demo"], "additionalProperties": False}
    manifest.update(manifest_update or {})
    schema.update(schema_update or {})
    return [Entry("blueprint.json", canonical(manifest)), Entry("schema.json", canonical(schema)),
            Entry("docs/guide.md", b"synthetic fixture\n"),
            Entry("examples/default.json", canonical(dict(config(targets=targets), blueprint_id=manifest["blueprint_id"]))),
            Entry("README.md", b"Fixture\r\n"), Entry("CHANGELOG.md", b"Fixture\n"), Entry("LICENSE", b"Fixture\n"),
            Entry("templates/.gitignore", b"__pycache__/\r\n"), Entry("templates/icon.bin", b"\x00\xff\r\n", 0o640),
            Entry("templates/empty", None), Entry("templates/variant.txt", b"variant\n"),
            Entry("templates/check.py", b"from fixture_app import sample\nassert isinstance(sample.VALUE, str)\n"),
            Entry("templates/__PROJECT_ID__/sample.py", b"VALUE = {{ project.description | py_literal }}\n")]


def metadata_fixture(path, version="1.0.0", *, metadata=None, **options):
    """Write a disposable directory or ZIP with optional discovery metadata."""
    entries = fixture(version, **options)
    if metadata is not None:
        entries.append(Entry(METADATA_FILE, canonical(metadata)))
    export_package(validate_entries(entries), path, "zip" if path.suffix == ".zip" else "directory")
    return path


def review_fixture(host, version="1.0.0"):
    """Build a package with a failed command, missing executable and passing command."""
    tools = [{"id": "python", "executable": "python", "requirement": "Python 3.12+"},
             {"id": "missing", "executable": "abs-fixture-missing-runtime", "requirement": "Fixture runtime 2+"}]
    checks = [{"id": name, "phase": "generation", "platforms": [host], "tool": tool,
               "argv": [script], "cwd": ".", "timeout_seconds": 15}
              for name, tool, script in (("test-failure", "python", "fail.py"),
                                         ("missing-runtime", "missing", "check.py"),
                                         ("passing", "python", "check.py"))]
    return validate_entries([*fixture(version, targets=[host], manifest_update={"tools": tools, "checks": checks}),
                             Entry("templates/fail.py", b"print('Fixture assertion details')\nraise SystemExit(9)\n")])
