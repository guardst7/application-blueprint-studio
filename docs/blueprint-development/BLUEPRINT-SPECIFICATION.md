# Blueprint package specification v1
Normative extension contract. Core package validation uses docs/schemas/blueprint-manifest-v1.schema.json. Setup validation uses docs/schemas/project-setup-v1.schema.json, then the selected package's schema.json. JSON is UTF-8, no duplicate keys or non-finite numbers. Unknown fields rejected unless explicitly allowed by the published schema. Version labels are SemVer (initially numeric major.minor.patch only, no prerelease/build identifiers; revisit if needed); contract version 1. Blueprint key lowercase slug (ASCII). Package must be portable and declarative, never imported into ABS runtime.

## Directory format
```text
blueprint.json                   # manifest, required; exact bytes stored
blueprint-metadata.json          # optional discovery metadata
schema.json                      # blueprint-specific options schema, required
templates/                       # entire generated project tree; required
  README.md
  AGENTS.md
  src/__PROJECT_ID__/
  tests/
  ...
  examples/                        # optional certification setups named in manifest
  default.json
  docs/                            # optional blueprint architecture and developer docs
README.md                        # optional package guide
LICENSE                          # optional blueprint distribution license
CHANGELOG.md                     # optional changes and incompatibilities
```
Additional verification assets/docs may exist outside templates; they are stored/exported but never copied into generated projects unless present in templates. No dependency cache, Git internals, runtime data or secrets. Directory import and ZIP import use package root directly (no extra wrapper directory); archive entries must use safe POSIX relative paths; no symlinks or unsupported entry types.

## Optional discovery metadata

Add a UTF-8 JSON object named `blueprint-metadata.json` at the root of a package directory or ZIP. The file has a 1 MiB limit. Studio rejects malformed JSON, duplicate keys, unknown fields, and invalid types.

| Field | Accepted value | Explicit clear |
|---|---|---|
| `name` | String | `""` |
| `description` | String, with optional newlines | `""` |
| `category` | Catalog name or `null` | `null` |
| `technologies` | Array of catalog names | `[]` |
| `platforms` | Array of catalog names | `[]` |
| `keywords` | Array of catalog names | `[]` |
| `generation_instructions` | String, with optional newlines | `""` |
| `prerequisites` | String, with optional newlines | `""` |

Each field is optional. Omit a field to retain its current value or use its normal default on first import. Those defaults are the manifest display name and description, empty instructions and prerequisites, and no catalog assignments. Encode line breaks as `\n` in JSON strings. Catalog values are human-readable names. Studio trims surrounding whitespace, rejects blank names and NUL characters, and uses SQLite's catalog collation (ASCII case-insensitive) to reuse existing entries. On import it creates missing entries and stores their IDs in the existing category reference and association tables. Array order and repeated equivalent names do not affect assignments.

```json
{
  "name": "Example Application Blueprint",
  "description": "A reusable application foundation.\nIncludes an offline workspace.",
  "category": "Web/PWA App",
  "technologies": ["HTML", "CSS", "JavaScript"],
  "platforms": ["Windows", "Linux", "Web Browser"],
  "keywords": ["PWA", "offline", "responsive"],
  "generation_instructions": "Generate the application starter.\nExtend it according to the project requirements.",
  "prerequisites": "A compatible modern web browser."
}
```

Studio treats the file as descriptive data. It is included byte-for-byte in the immutable package inventory, digest, and export. Its root placement keeps it out of the generated project. Later edits to the installed discovery record do not rewrite any package snapshot. The manifest and options schema keep their existing contracts.

A new blueprint imports its supplied metadata automatically. When importing a new version of an installed blueprint, Studio compares only supplied fields. A package without metadata or with equivalent values imports normally. A difference requires **Keep Existing** or **Overwrite**. Overwrite applies the incoming values to supplied fields, including explicit clears. **Cancel Import** discards the entire operation. Studio commits changes to the version, metadata, and catalogs in one transaction. Duplicate version labels are rejected.

## Manifest contract
See machine-readable schema and illustrative manifest in docs/examples/. Required for local use: identity, version, display name, description/category, target platforms, contract version, explicit mandatory features, declared tools/prerequisites, file rules, and generation checks for each declared target. Certification checks and sample setups are optional release-governance inputs. `schema.json` and a nonempty `templates/` tree are required; documentation, examples, README, LICENSE, and CHANGELOG are optional. The version index is derived from the manifest and checked on import and read. Compatibility v1 means generator supports contract 1, target platforms are supported, and generation prerequisites are available on the current host.

### Options schema
schema.json is a Draft 2020-12 JSON Schema describing only setup.options. It must be an object with properties and additionalProperties:false, clear descriptions, types, defaults where safe, and required fields. GUI supported subset: object groups, boolean, string/text or enum, integer/number, arrays of enumerated values. Constraints such as min/max and pattern enforced by validator; dependencies via declarative JSON Schema, no evaluation of arbitrary code. Reject remote $ref; local references allowed only if bounded and resolved inside schema. Reject unsupported schema/UI keywords that cannot be implemented safely (keep first blueprint simple); GUI/CLI share authoritative validation. Explicitly resolve missing defaults recursively (JSON Schema default itself is annotation); never replace user-supplied false/0/empty or synthesize required values without a documented default. Present validation failures with field paths.

### Setup and file rules
Generic setup fields are in project-setup-v1.schema.json. Exact requested version optional; if absent plan resolves current certified active version; create revalidates against plan/current state and pins exact digest at start. GUI review must pin version/digest and replan if changed; headless caller may set expected_digest to require exact package. Target platform selection must be a nonempty subset of manifest platforms. Destination root must be absolute and approved; slug becomes new child folder; do not accept arbitrary destination paths elsewhere. Check actual platform/path length and reserved names. Git settings are independent of template and explicit. License from approved list or explicit custom text file supplied through a documented safe mechanism (v1 only MIT, Apache-2.0, GPL-3.0-only, proprietary; no fabricated license text or implied transfer of third-party license).

Template path output = path relative to templates/, replace only whole path component __PROJECT_ID__ with validated project.identifier. No arbitrary path expression. Files default to copy unchanged; manifest file_rules can mark exact paths (relative to templates/) as render or copy and optional when_option equality (top-level scalar options key, strict type equality). Every rule references an existing regular file; no duplicate rules, unknown options, or glob expansion. If conditional exclusion leaves empty directories, retain explicit directories unless a collision; verify all included references. Do not substitute text in binary files. Validate output paths and uniqueness after mapping. Reserve .abs-provenance.json and .abs-setup.json at root (generator owns); reject blueprint conflict and ensure no secrets. Deterministic generation uses canonical UTF-8 JSON for those two records, sorted keys, LF; provenance includes key, version, digest, contract and resolved non-secret options/project metadata; omit job ID, timestamp and machine-local paths from tracked deterministic records except explicitly recorded destination in operational DB. .abs-setup.json omits host-local repository_parent (portable setup fragment, documented); user may restore it when reusing.

### Rendering
Only explicit render rules use UTF-8 Jinja2 restricted sandbox and StrictUndefined; default copy is byte-exact, preventing accidental edits. Render context is plain dictionaries project, options, targets; no environment, paths, DB, tools, network, arbitrary objects. Approved filters: py_literal for validated JSON-compatible values encoded as Python literal; json_value for JSON/JS data (not inline HTML script; use separate JS resource); html_text for HTML with context-safe escaping; identifier for validated identifier, and basic string transforms if documented/tested. No unrestricted Python calls/imports. Use context-specific escaping; never use plain text string interpolation into code quotes. No unresolved template expressions should survive rendered files except legitimate escaped literal syntax; syntax and baseline tests required. Bound output and execution, report exact file/error. Preserve accents and line endings of copied files; rendered UTF-8 LF deterministically.

## Verification recipes and evidence
Manifest declares tools by identifier/executable (simple name, no path), optional minimum-version/prerequisite notes; platform-specific checks list stable ID, phase generation or certification, platforms, tool, argv, cwd ('.' or safe relative), timeout_seconds. Resolve tools from owner-approved configuration and PATH; review exact command; reject unknown tools or forbidden execution. No shell execution, arbitrary metadata token substitution in argv, install/network by default. For Python resolve trusted external interpreter (packaged ABS sys.executable is not necessarily Python). Examples: python -m compileall -q src; python -m unittest discover -s tests. Recipe arguments are reviewed static data. Environment sanitized and bounded; subprocess cwd in generated stage. A check must be required for its applicable platform; no optional check bypass for certification. Every host requires generation checks; certification additionally runs all applicable certification checks and all declared sample setups. Require off-platform evidence from actual platform execution, not simulation; do not claim a skipped check passed. Store structured reports with package digest, policy version, sample, command, versions, output/status and durations. Certify after all target host/platform combinations and contract round-trip/regression evidence passed. Verify against current policy; explicit approval and separate activation.

Certification sample JSON files use normal setup shape, except repository_parent is the literal '__ABS_TEST_ROOT__' replaced with an isolated absolute temporary parent by harness before validation; always pin version and digest from installed package (not external active pointer); Git flags false unless sample specifically tests init in a disposable repo. Fixtures may be synthesized for core contracts, but production package needs default and representative option variant.

## Digest and portable fidelity
For every package entry including directories and control files, calculate SHA-256 of raw file bytes, file size, kind and portable_mode (POSIX 0..511 or null). Do not include mtime/owner/ACL/xattrs (not supported portable metadata), ZIP compression or archive order. Normalize relative path NFC and reject if source spelling is not NFC. Require all parent directories explicitly in canonical inventory (synthesize missing ZIP directory entries using null portable_mode). For digest build UTF-8 canonical JSON array sorted by relative_path (Unicode code point), each item keys exactly path, kind, size, sha256, mode with nulls where appropriate. Serialize using json.dumps(sort_keys=True, ensure_ascii=False, separators=(',',':'), allow_nan=False). SHA-256 of those bytes is package digest. Hash contents at import, independently verify on read/export/generation; do not trust supplied hash. Path key = NFC(path).casefold(), uniqueness across file/directory.
Directory export retains regular file bytes, hidden files, explicit directories and modes where host supports them. ZIP export carries POSIX mode metadata when available; on directory round-trip across platforms with different permission semantics, bytes/paths remain exact, but mode preservation is best effort and may require ZIP transfer. Clearly report any mode loss; do not call a different digest identical. Do not promise timestamps, symlinks, native ACLs or external metadata. Preserve raw control-file bytes on export (including formatting/encodings of all supported data). The installed DB stores unsupported mode as null, not invented permission. Re-import changed package requires distinct version label (update manifest with changelog); original version always preserved unless explicitly deleted.

## Evolution
Schema IDs and contract versions are independent of blueprint version and database schema. Ordinary addition must not change core or GUI. New contract capabilities may need an explicit approved engine/contract change with compatibility tests, migration plan and docs. Do not hide framework special cases in renderer. See developer guide/checklist.

## Palette capability

A UI-capable blueprint declares palette compatibility and its generated JSON output in the manifest. See the [palette authoring standard](PALETTE-AUTHORING-STANDARD.md).
