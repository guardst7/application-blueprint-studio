# Blueprint Developer Guide (human and LLM)
Read AGENTS.md, BLUEPRINT-SPECIFICATION.md, JSON Schemas, docs/TESTING.md and SECURITY.md. Work from a detached exported package or new directory; database content is immutable. Never edit active version or ABS application code just to add an ordinary template.

## Initial Python Tkinter blueprint — required reference behavior
ID python-tkinter, version 1.0.0 proposed; target Windows and Linux; Python 3.12+, Tkinter/ttk and standard-library sqlite3. Build and validate a normal reference project *first*, then convert it to the manifest/package. Do not use ABS as the reference or share compiled/runtime dependency with ABS. The generated app is generic, but it must demonstrate real working functionality rather than static placeholders.

| Feature | Required concrete functionality |
|---|---|
| Application shell/navigation | Start real Tk window, menu/sidebar or clear navigation; Home, Data, Settings, Logs/Diagnostics, About, exit; resizable/keyboard accessible. No empty dead-end button. |
| Themes/settings | Light/dark plus system preference fallback; persist changes in SQLite; restart proves settings retained. Local app-data directory, not executable/CWD. |
| Data | Generic explicitly labeled starter records (e.g., title/notes, timestamps) with create/view/edit/delete and confirmation; empty valid initial database, optional demo records; parameterized SQL; schema version and migration; separate access layer. |
| Import/export | Export/import starter data via documented JSON format; validate, handle duplicates by explicit policy (v1 reject rather than overwrite), transaction on import, meaningful errors. No loss of local data after failed import. |
| Logging/error handling | Structured rotating local logs, diagnostic viewer with redacted environment/runtime version, meaningful visible errors; exception boundary and no silent failure. |
| About/version | App name/version/author/license and documentation, read from generated configuration; source name/identifier/version correct. |
| Reusable components | Navigation shell, ttk theme/style definitions, common dialog/form/status helpers isolated from storage and core logic. |
| Tests | Unit and real SQLite integration tests incl CRUD, settings restart, import/export invalid data; native GUI smoke with deterministic test mode opening/closing and checking navigation/theme; no display-dependent tests in headless normal generation. |
| Documentation/governance | README install/run/test and packaging instructions; DESIGN, AGENTS, TASK, HANDOFF, license, docstrings; maintainable starter code. |
| Packaging | Reproducible separate Windows/Linux build scripts, source launch without separate DB service, optional standalone packaging dependency pinned/reviewed (no auto install). Verify package can start and operate on intended host. |
| App isolation | Generated app has its own data DB migrations and resources, never uses ABS database/source or shared runtime modules. |

Example generated layout:
```text
AGENTS.md README.md DESIGN.md TASK.md HANDOFF.md LICENSE CHANGELOG.md
pyproject.toml .gitignore
src/__PROJECT_ID__/{__main__.py,application.py,config.py,core/,data/,services/,ui/,resources/}
tests/{unit/,integration/,smoke/}
docs/ scripts/
```
Use only dependencies justified for the starter. Baseline functionality mandatory; first options demonstrate schema-driven customization (initial_theme light/dark/system and include_demo_data boolean), no feature combinations added unless validated. Core shell/theme/logging/settings etc must work regardless of demo option. License choice uses approved bundled license texts with applicable attribution; project license cannot erase existing third-party notices. Render identifiers and metadata safely, test quotes/Unicode names. Native and packaged smoke required for blueprint certification on both platforms. Generation checks should be headless compile/import and application test suite; certification checks also prove native GUI and package behavior.

## Add a future blueprint
1. Confirm owner authorized exactly the framework, platforms, and features. Create independent work directory/branch; inspect baseline tests. New blueprint does not alter existing versions.
2. Read contract/schema; check actual SDK versions, licensing, build/test tooling on each target. Document genuine prerequisites and unsupported combinations.
3. Implement working reference project and tests (including actual common functionality). Approve reference behavior, then parameterize only necessary content with explicit render rules. Ensure no secret/dev path/runtime data.
4. Create blueprint.json, schema.json, examples, docs, templates, LICENSE and CHANGELOG. Use matching key/version. Explain configuration fields and render escaping. Verify all supported platform/feature combinations.
5. Run validate command against directory; review exact file output plan. Import unverified version; do not activate.
6. Run blueprint verify on actual target platforms using disposable generation paths and appropriate approved tooling. Transfer verification evidence only through a designed, validated workflow; for initial local-only app, run on each host with a portable verified library backup then return to a single authoritative library sequentially. Do not merge database copies or mark other-host checks passed. If cross-host evidence collection cannot be achieved safely, record BLOCKED and request a decision; see OPERATIONS.md for evidence transfer procedure.
7. Run package round-trip tests, all security checks and existing blueprint regression suite. Record exact versions, logs, checksums and status. Certify against current matrix after all evidence passes and owner approves. Activate explicitly.
8. Export package as portable archive; record digest/release notes and update roadmap. Owner decides external Git commit or distribution. Do not silently update installed snapshots or generated projects.

## Change existing blueprint
Export chosen installed version to new location; inspect/compare; edit and bump manifest version, changelog; validate/reimport as new version; verify/certify/activate. Existing projects and old blueprint versions remain untouched. To rollback choose older certified compatible version. Use source Git optionally for exported work, not mandatory library dependency.

## Supply discovery metadata with a package

Place `blueprint-metadata.json` next to `blueprint.json` and start from the complete [package metadata example](BLUEPRINT-SPECIFICATION.md#optional-discovery-metadata). Describe capabilities and prerequisites you have verified. Use human-readable labels for category, technologies, platforms, and keywords. Omit any field that the importer should leave alone. Use the explicit clearing values only when clearing an existing value is intended.

Write generation instructions that apply across installed versions of the blueprint. When describing version selection, say to use the latest installed version unless a specific version is requested. Keep technology requirements such as minimum Python or Node.js versions in prerequisites.

Run `abs-studio blueprint validate --source ./package` before import to check the package and optional metadata. In a disposable library, verify the imported values with `abs-studio --json blueprint metadata show --id YOUR-BLUEPRINT-ID` and include a discovery search in the smoke check. For a new version, review any comparison before deciding whether to keep installed metadata or apply the package metadata. The same import command serves humans and automated callers. See [CLI examples](../CLI-SPECIFICATION.md#review-metadata-during-import).

For the Tkinter starter, review its [UI evaluation guide](../../blueprints/python-tkinter/docs/ui-evaluation.md) alongside the acceptance checklist. The [generated customization guide](../../blueprints/python-tkinter/reference/docs/UI-DESIGN.md) shows where to supply each app's pages, table columns, fields and callbacks.
