# Metadata schema guide
The wizard and the CLI exchange the same JSON setup contract, defined in schemas/project-setup-v1.schema.json. The installed blueprint declares its own manifest conforming to schemas/blueprint-manifest-v1.schema.json and options schema (stored inside blueprint_entries). See examples/ for validated illustrative instances and blueprint-development/BLUEPRINT-SPECIFICATION.md for semantic rules.

## Setup fields
| Field | Meaning |
|---|---|
| contract_version | Required integer 1; reject unsupported contracts. |
| blueprint_id | Stable portable lowercase slug. |
| blueprint_version | Optional numeric SemVer; absent selects currently certified active version in plan. |
| expected_digest | Optional SHA-256; mismatch fails, never substitutes another version. GUI pins after review. |
| repository_parent | Explicit absolute existing approved local directory; not part of deterministic portable provenance. |
| project.name / slug / identifier | Display text, portable folder slug and language-compatible package identifier; distinct and context-escaped. |
| project.version / author / description / license | Generic project metadata; no secrets; version and license must be supported. |
| targets | Nonempty subset of blueprint-supported platforms. |
| options | Blueprint-specific JSON fields validated against selected schema after deterministic default resolution. |
| git.initialize / git.initial_commit | Explicit booleans; initial commit requires init; no remote actions. |

Setup JSON is not executable. The selected package cannot change core policy. Validation order: parse strictly, validate generic schema, resolve exact compatible version, resolve defaults explicitly, validate options and platform/identifier constraints, verify destination and tool prerequisites, produce plan. User confirmation occurs before mutation. Generation validates again and uses exact version/digest. No environment or secret expansion.

## Manifest fields
contract_version, blueprint_id, version, display_name, category, description, target_platforms, mandatory_features, tools, file_rules, checks and certification_samples. See formal schema and specification for exact types/rules. Schema describes UI-supported shape; validation service enforces portable paths, dependencies, duplicate check/tool IDs, referential consistency among rules/paths/options, platform coverage and trusted execution. Unknown fields or unsupported schema features must fail with an actionable diagnostic rather than being silently ignored.

## Example
See examples/example-setup.json. A human wizard produces equivalent metadata; an LLM can write it directly and run the CLI without Tk/display. Do not put passwords or provider credentials into setups.

## Discovery metadata supplied by a blueprint

An optional package-root `blueprint-metadata.json` populates the blueprint's discovery record. It describes the blueprint as a whole across its versions. Find the eight fields, types, clearing values, and complete example in the [package specification](blueprint-development/BLUEPRINT-SPECIFICATION.md#optional-discovery-metadata).

Studio stores text and the category reference in `blueprint_metadata`. Technologies, platforms, and keywords use their existing association tables. Catalog names are trimmed and matched with SQLite's built-in `NOCASE` collation. Missing labels are created when the incoming values are applied. Existing labels and other blueprints' associations remain available if an imported version changes this blueprint's assignments.

For a new blueprint, import fills defaults for omitted fields. For a new version of an existing blueprint, the **Compare Blueprint Metadata** dialog opens if a supplied value differs. **Keep Existing** saves the new version and preserves the current discovery record. **Overwrite** saves the new version and applies supplied values, preserving omitted fields and honoring explicit clears. **Cancel Import** leaves both the library and catalogs as they were. Discovery Metadata remains editable and searchable through the existing GUI and CLI.
