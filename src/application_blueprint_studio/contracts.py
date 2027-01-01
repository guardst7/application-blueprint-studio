"""Version-one manifest, setup and options validation without network resolution."""

from __future__ import annotations

from copy import deepcopy
from functools import lru_cache
import keyword
import re
from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError
from referencing import Registry

from .domain import StudioError, read_json
from .filesystem import portable
from .repositories import resource

DRAFT = "https://json-schema.org/draft/2020-12/schema"
PLATFORMS = {"windows", "linux"}
POLICY = "1"
SCHEMA_TYPES = {"object", "string", "integer", "number", "boolean", "array"}
ANNOTATIONS = {"title", "description", "default", "deprecated"}
OPTION_KEY = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,63}\Z")
SECRET_KEY = re.compile(r"password|secret|credential|api[-_]?key|access[-_]?token|private[-_]?key", re.I)
VERSION = re.compile(r"(?:0|[1-9][0-9]{0,31})\.(?:0|[1-9][0-9]{0,31})\.(?:0|[1-9][0-9]{0,31})\Z")


@lru_cache(maxsize=2)
def contract(name: str) -> dict:
    """Read and meta-validate one bundled official Draft 2020-12 schema."""
    schema = read_json(resource("schemas") / f"{name}-v1.schema.json")
    Draft202012Validator.check_schema(schema)
    return schema


def validate(schema: dict, data: Any, *, section: str) -> None:
    """Check an instance, reporting its first invalid field without echoing its value."""
    error = next(Draft202012Validator(schema, registry=Registry()).iter_errors(data), None)
    if error:
        field = ".".join(str(part) for part in error.absolute_path)
        rule = error.validator
        if rule == "required":
            missing = [key for key in error.validator_value if key not in error.instance]
            field = ".".join(filter(None, [field, missing[0]]))
        label = ".".join(filter(None, [section, field]))
        raise StudioError(2, "schema-validation", f"{label} does not satisfy {rule}.", field=label)


def _safe_pattern(pattern: str) -> None:
    """Limit author regexes to flat character classes and linear-length repetition."""
    # This author-supplied subset excludes groups, branches, assertions and backreferences.
    tokens = re.findall(r"\[(?:\\.|[^\\\]])*\]|\\.|\{[0-9]+(?:,[0-9]*)?\}|.", pattern)
    outside = [t for t in tokens if not t.startswith("[")]
    repeats = [t for t in outside if t in {"+", "*", "?"} or t.startswith("{")]
    if (len(pattern) > 128 or len(repeats) > 1 or any(t in {"(", ")", "|", "[", "]", "{"} for t in outside)
            or any(re.fullmatch(r"\\[1-9gk]", t) for t in outside)
            or any(int(n) > 4096 for t in repeats for n in re.findall(r"[0-9]+", t))):
        raise StudioError(2, "option-pattern", "Option patterns must use flat portable character classes and at most one repetition.")
    try:
        re.compile(pattern)
    except re.error as exc:
        raise StudioError(2, "option-pattern", "Options schema contains an invalid pattern.") from exc


def options_schema(schema: Any) -> dict:
    """Check the bounded schema subset used by the generic wizard and planner."""
    if (not isinstance(schema, dict) or schema.get("$schema") != DRAFT
            or schema.get("type") != "object" or schema.get("additionalProperties") is not False
            or not isinstance(schema.get("properties"), dict) or not isinstance(schema.get("required"), list)):
        raise StudioError(2, "options-schema", "Use a closed Draft 2020-12 object with properties and required fields.")
    definitions = schema.get("$defs", {})
    if not isinstance(definitions, dict) or len(definitions) > 64:
        raise StudioError(2, "options-schema", "Use at most 64 local option definitions.")
    visits = 0

    def walk(node: Any, trail: tuple[str, ...] = (), *, root: bool = False, constraint: bool = False) -> None:
        nonlocal visits
        visits += 1
        if not isinstance(node, dict) or len(trail) > 12 or visits > 512:
            raise StudioError(2, "options-complexity", "Options schema is too complex for the version-one wizard.")
        node_type = node.get("type")
        fields = set(node)
        if "$ref" in node:
            ref = node["$ref"]
            match = re.fullmatch(r"#/\$defs/([A-Za-z0-9_-]+)", ref) if isinstance(ref, str) else None
            if not match or match[1] not in definitions or fields - {"$ref", *ANNOTATIONS} or match[1] in trail:
                raise StudioError(2, "schema-reference", "Only bounded, acyclic local $defs references are allowed.")
            walk(definitions[match[1]], (*trail, match[1]), constraint=constraint)
            return
        common = ANNOTATIONS | {"type", "enum", "const", "allOf", "anyOf", "oneOf", "not", "if", "then", "else"}
        shapes = {
            "object": {"properties", "required", "additionalProperties", "dependentRequired", "dependentSchemas", "minProperties", "maxProperties"},
            "string": {"minLength", "maxLength", "pattern"},
            "integer": {"minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum", "multipleOf"},
            "number": {"minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum", "multipleOf"},
            "array": {"items", "minItems", "maxItems", "uniqueItems"},
            "boolean": set(),
        }
        allowed = common | (set().union(*shapes.values()) if constraint else shapes.get(node_type, set()))
        if root:
            allowed |= {"$schema", "$defs", "$id"}
        if fields - allowed or (not constraint and node_type not in SCHEMA_TYPES):
            raise StudioError(2, "options-keyword", "Options schema contains an unsupported keyword or control type.")
        if "pattern" in node:
            _safe_pattern(node["pattern"])
        if node_type == "object" and not constraint and node.get("additionalProperties") is not False:
            raise StudioError(2, "options-schema", "Every option object must declare additionalProperties:false.")
        properties = node.get("properties", {})
        if not isinstance(properties, dict) or len(properties) > 64:
            raise StudioError(2, "option-properties", "An option group may contain at most 64 named properties.")
        for key, value in properties.items():
            if not OPTION_KEY.fullmatch(key) or SECRET_KEY.search(key):
                raise StudioError(2, "option-name", "Option names must be portable and may not request secrets.")
            walk(value, (*trail, ""), constraint=constraint)
        dependencies = node.get("dependentSchemas", {})
        for child in dependencies.values():
            walk(child, (*trail, ""), constraint=True)
        if "items" in node:
            items = node["items"]
            if not isinstance(items, dict) or "enum" not in items:
                raise StudioError(2, "option-array", "Option arrays need a fixed set of item choices.")
            walk(items, (*trail, ""))
        for key in ("not", "if", "then", "else"):
            if key in node:
                walk(node[key], (*trail, ""), constraint=True)
        for key in ("allOf", "anyOf", "oneOf"):
            for child in node.get(key, []):
                walk(child, (*trail, ""), constraint=True)
        if "default" in node:
            if any(key in node for key in ("properties", "$defs")) and isinstance(node["default"], dict):
                value = defaults(node, node["default"], schema)
            else:
                value = node["default"]
            # Include local definitions when validating a standalone child default.
            validate({"$defs": definitions, **node}, value, section="schema.default")

    try:
        Draft202012Validator.check_schema(schema)
        walk(schema, root=True)
        for key, node in definitions.items():
            walk(node, (key,))
    except (SchemaError, TypeError, AttributeError, RecursionError) as exc:
        raise StudioError(2, "options-schema", "Options schema does not meet Draft 2020-12 or the version-one subset.") from exc
    return schema


def option_node(node: dict, root: dict) -> dict:
    """Resolve a previously validated local schema reference for form controls."""
    while "$ref" in node:
        node = dict(root["$defs"][node["$ref"].rsplit("/", 1)[1]],
                    **{k: v for k, v in node.items() if k != "$ref"})
    return node


def defaults(schema: dict, values: Any, root: dict | None = None) -> Any:
    """Apply explicitly annotated defaults without replacing user-supplied values."""
    root = schema if root is None else root
    if not isinstance(values, dict):
        return deepcopy(values)
    result = deepcopy(values)
    for key, node in option_node(schema, root).get("properties", {}).items():
        node = option_node(node, root)
        if key not in result and "default" in node:
            result[key] = deepcopy(node["default"])
        if key in result and isinstance(result[key], dict):
            result[key] = defaults(node, result[key], root)
    return result


def setup_contract(setup: Any) -> dict:
    """Validate shared setup shape and its portable project identifiers."""
    validate(contract("project-setup"), setup, section="setup")
    project = setup["project"]
    if not VERSION.fullmatch(project["version"]) or ("blueprint_version" in setup and not VERSION.fullmatch(setup["blueprint_version"])):
        raise StudioError(2, "semantic-version", "Use three bounded numeric semantic version components.")
    portable(project["slug"])
    portable(project["identifier"])
    if keyword.iskeyword(project["identifier"]) or project["identifier"] == "__main__":
        raise StudioError(2, "project-identifier", "Choose an identifier that is not a Python keyword.", field="project.identifier")
    for field, value in project.items():
        if any(ord(char) < 32 and char not in "\n\r\t" for char in value):
            raise StudioError(2, "project-text", "Remove control characters from project metadata.", field=f"project.{field}")
    return setup


def resolve_setup(setup: dict, manifest: dict, schema: dict, expected: str) -> dict:
    """Pin setup identity and defaults to the exact validated snapshot."""
    result = deepcopy(setup_contract(setup))
    if (result["blueprint_id"] != manifest["blueprint_id"]
            or result.get("blueprint_version", manifest["version"]) != manifest["version"]):
        raise StudioError(2, "blueprint-identity", "Setup selects a different blueprint version.")
    if result.get("expected_digest", expected) != expected:
        raise StudioError(4, "digest-mismatch", "The selected blueprint does not match the expected digest.")
    if set(result["targets"]) - set(manifest["target_platforms"]):
        raise StudioError(3, "unsupported-target", "Select target platforms supported by this blueprint.", field="targets")
    result["blueprint_version"] = manifest["version"]
    result["expected_digest"] = expected
    result["options"] = defaults(schema, result["options"])
    validate(schema, result["options"], section="options")
    if "palettes" in result:
        result["palettes"].sort()
    return result
