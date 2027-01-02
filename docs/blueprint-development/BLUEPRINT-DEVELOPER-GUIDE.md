# Blueprint Developer Guide (human and LLM)
Read AGENTS.md, BLUEPRINT-SPECIFICATION.md, JSON Schemas, docs/TESTING.md and SECURITY.md. Work from a detached exported package or new directory; database content is immutable. Never edit active version or ABS application code just to add an ordinary template.

Use the [palette authoring standard](PALETTE-AUTHORING-STANDARD.md) when creating or modifying a UI-capable blueprint.

## PWA blueprint authoring standard

These requirements apply when creating or modifying an authorized PWA blueprint. They apply to the files the browser receives from the generated project's published build. Any technology may be used if it meets the requirements.

### Canonical deployment path and manifest identity

- **Canonical deployment path.** Set the public directory where the application is served as an explicit build or deployment input. Use a normalized origin-relative directory with a leading and trailing slash and no query or fragment. Use `/` for an origin-root deployment and preserve the host's actual path spelling and case. For a GitHub Pages project site at `https://example.github.io/field-notes/`, use `/field-notes/`. A slug-based default is appropriate only when it matches the public path. Allow overrides such as `/tools/field-notes/` for a nested mount or a repository name that differs from the slug. Serve or redirect the directory URL to its trailing-slash form so relative links resolve under the directory. The checkout path, publishing source folder, and build output folder do not establish the public URL. [GitHub Pages project URL example](https://docs.github.com/en/get-started/start-your-journey/deploying-your-website-automatically)
- **Explicit and unique `id`.** Generate a valid same-origin manifest ID from the canonical deployment path and an immutable application key, such as the original project slug. Serialize it as an unambiguous origin-relative value. On one origin, two apps must never resolve to the same ID. Browsers that recognize manifest IDs can treat a matching ID as an update to an installed app, even when the manifests, names, or launch URLs differ. A constant such as `"/"` or a template-wide ID can therefore prevent independent installation. [Web App Manifest ID processing](https://www.w3.org/TR/appmanifest/#id-member)
- **Launch URL independence.** Derive `id` separately from `start_url`. Relative `start_url` resolves against the **manifest URL**, and the result must be same-origin with the installing document. Relative `id` resolves against the **origin of the processed start URL**. For a manifest under `/field-notes/`, `"./"` launches under `/field-notes/` as `start_url` but identifies the origin root as `id`. Include the deployment directory explicitly in `id`. With an absent or invalid ID, the browser falls back to the processed start URL for identity. An ordinary launch-route or query change can then give an existing app a second install identity. [Start URL processing](https://www.w3.org/TR/appmanifest/#start_url-member), [ID processing](https://www.w3.org/TR/appmanifest/#id-member)
- **Release continuity.** Store or document the identity inputs and the resulting ID with the deployment configuration. Keep the effective ID fixed across builds, releases and updates. Build hashes, versions, timestamps, branding and launch preferences must stay out of the identity inputs. Changing the origin (scheme, host or port), the effective ID pathname or its query can change install identity. Fragments are ignored for ID comparison. Changing the canonical deployment path or an identity-bearing slug changes an ID generated from those inputs. Treat a move as a separate deployment unless the existing identity is deliberately preserved and the move is verified. With a valid explicit ID on the same origin, changes to names, icons, release versions, launch routes or the manifest location do not themselves change the spec-defined identity. Keep the manifest discoverable by existing installations and verify update behavior in the supported browsers. [ID processing](https://www.w3.org/TR/appmanifest/#id-member), [Chromium update guidance](https://developer.chrome.com/docs/capabilities/pwa-manifest-id)

### Names, paths and isolation

- **Project names.** Generate `name` and `short_name` from the project information. Use the full project display name for `name` and a readable project-specific abbreviation or configured short label for `short_name`. Serialize both as JSON, including Unicode and punctuation. Check that the installed labels identify the project and do not show a generic blueprint name.
- **Repository-relative URLs.** Generate a same-origin `start_url` and an explicit manifest `scope` covering the canonical directory. The start URL must be inside that scope. Keep stylesheet, script, manifest, icon and other resource references under the deployment directory. With the manifest in the deployment root, use `"./"` for manifest scope and paths like `"./icons/app-192.png"` for manifest icons. Resolve manifest URLs relative to the manifest, HTML URLs relative to the document base, CSS URLs relative to their stylesheet, and module imports relative to their importing module. For nested entry documents or a relocated manifest, compute the paths from the correct base or use URLs prefixed with the configured mount. A leading slash on a resource such as `/icons/app-192.png` skips the repository directory. [Manifest scope](https://www.w3.org/TR/appmanifest/#scope-member), [Manifest image resources](https://www.w3.org/TR/appmanifest/#image-resources)
- **Service worker scope.** Put the worker script at the deployment root and explicitly register it with the canonical directory URL as scope. Resolve both URLs from a stable app base so a nested route cannot register a different worker. Manifest scope governs app navigation. Service worker scope separately governs which clients the worker can control. A worker in a deeper directory is limited by that directory by default. Never widen a subdirectory worker to the origin root with a registration option or a `Service-Worker-Allowed` header. Restrict fetch handling and offline fallbacks to the app's resources and routes, since a controlled client can request resources outside the app. An origin-root worker naturally has a broad scope. Use disjoint sibling directories for independent apps on a shared origin, or use a separate origin for a root worker when registration scopes must not overlap. [Worker registration](https://developer.mozilla.org/en-US/docs/Web/API/ServiceWorkerContainer/register), [Worker fetch events](https://developer.mozilla.org/en-US/docs/Web/API/Service_Worker_API/Using_Service_Workers)
- **Cache namespaces.** Construct an unambiguous, stable namespace from the app key and canonical deployment directory or URL, followed by a separate release key. Include the deployment in the namespace so two instances with the same slug at different paths stay isolated. Use that app's named cache for reads and writes. Generic names such as `"offline-v1"` and lookups that search every cache can pick up another app's data. [CacheStorage](https://developer.mozilla.org/en-US/docs/Web/API/CacheStorage)
- **Cache cleanup.** Verify ownership before deleting any cache, including activation cleanup and failed-install cleanup. Match the full application namespace with an unambiguous delimiter and recognize the expected cache-name format or use an explicit list of owned caches. Keep the active release and any release still needed. Delete only obsolete owned caches once the replacement is ready. Cache Storage is shared across paths on the same origin. Deleting every key except the new active key can remove another app's offline resources even when both workers have correctly scoped registrations. [CacheStorage deletion](https://developer.mozilla.org/en-US/docs/Web/API/CacheStorage/delete)
- **Independent installation.** Two generated apps at different directories on one origin must have distinct effective IDs, project labels, worker registrations and cache namespaces. Each must launch its own app. An update or cleanup in one app must leave the other's installation and offline behavior intact. These conventions provide operational isolation. Origin-level storage and security rules still apply to both apps.

### Reference implementation example

PWA Interactive Workspace 1.0.2 is the reference for these requirements. For North Harbor Notes (slug `north-harbor-notes`) deployed at `https://example.test/north-harbor-notes/`, its generated manifest includes the following fields. The ID's `?app=` query preserves the legacy identity in this blueprint. Other blueprints may choose another stable encoding.

```json
{
  "name": "North Harbor Notes",
  "short_name": "North Harbor Notes",
  "id": "/north-harbor-notes/?app=north-harbor-notes",
  "start_url": "./?app=north-harbor-notes",
  "scope": "./",
  "display": "standalone",
  "icons": [
    { "src": "./icons/workspace-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any" },
    { "src": "./icons/workspace-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any maskable" }
  ]
}
```

- The build defaults to `/<slug>/`. In the generated project, `node build/build.mjs /tools/field-notes/` sets that mount explicitly, and `node build/build.mjs /` sets the origin root. Publish the printed release directory's contents at the configured mount. At `/tools/field-notes/` the same slug produces `/tools/field-notes/?app=north-harbor-notes` as the ID. At `/` it produces `/?app=north-harbor-notes`. The relative start URL, scope and icon paths work at all three mounts. The build takes `name` from the project and uses its first 24 Unicode code points as `short_name`. [Manifest builder](../../blueprints/pwa-interactive-workspace/templates/build/build.mjs), [HTML entry point](../../blueprints/pwa-interactive-workspace/templates/app/index.html)
- The app derives the deployment root from its entry module URL. It registers `service-worker.js` at that root and uses the root as scope. The worker derives its root from `self.registration.scope`. It caches the release inventory and recognizes the app directory URL, the original slug-qualified launch URL and `index.html` as shell navigations. A new launch route or query may also require updating the worker's navigation handling to preserve offline launch. [Entry module](../../blueprints/pwa-interactive-workspace/templates/app/workspace.mjs), [Registration](../../blueprints/pwa-interactive-workspace/templates/app/pwa.mjs), [Worker template](../../blueprints/pwa-interactive-workspace/templates/build/worker.mjs)
- The reference namespace is `abs-pwa-cache:` followed by the JSON array of project slug and absolute deployment root, then a colon. A 64-character lowercase hexadecimal release digest follows that prefix. During activation the worker deletes only names with the exact prefix and valid digest suffix, excluding the active cache. Fetches look in that release's cache by name. [Scope and cache helpers](../../blueprints/pwa-interactive-workspace/templates/app/scope.mjs), [Worker template](../../blueprints/pwa-interactive-workspace/templates/build/worker.mjs)

The 1.0.2 evidence verifies explicit ID generation at different mounts and stability when changing the launch URL in the identity check. The earlier 1.0.1 Brave evidence covers independent installation, update cleanup, and offline relaunch on one origin. [1.0.2 verification](../../TASK.md#pwa-manifest-identity-102), [1.0.1 Brave verification](../../TASK.md#generated-pwa-isolation-in-brave)

### Migrate an existing implicit ID

1. Inspect the already deployed release at its actual origin and mount. Record the browser-computed app ID before changing the manifest, using **Application → Manifest → Computed App Id** in Chromium DevTools. Check the installed identity as well when verifying an upgrade. Preserve the full effective pathname and query, including the trailing slash and URL encoding. Copying the raw relative `start_url` into `id` can resolve to a different path.
2. Add an explicit `id` that resolves to the recorded identity. For example, a legacy launch URL of `./?app=north-harbor-notes` under a manifest at `/north-harbor-notes/manifest.webmanifest` yields `/north-harbor-notes/?app=north-harbor-notes` as the explicit ID. Workspace 1.0.2 generates that same value when built with the original slug and canonical mount.
3. First verify that the existing installation receives the explicit ID as an update with its launch URL unchanged. Then preserve the ID when changing `start_url`, for example to `./index.html?mode=resume#settings`. Verify the existing installation keeps the same identity and launches the intended route, including offline if supported. [Chromium migration and verification steps](https://developer.chrome.com/docs/capabilities/pwa-manifest-id)

### PWA verification checklist

- [ ] Inspect the emitted manifest and resolve its fields at `/`, a GitHub Pages-style repository path and a custom nested mount. Verify explicit same-origin IDs, correct launch and scope URLs, project-specific names and reachable icons and resources.
- [ ] Build an update with a different version and in-scope launch URL. Verify the effective ID is unchanged at the same origin and mount. For a migration, compare it with the previous installed browser-computed ID and verify an in-place update.
- [ ] Serve two generated apps at sibling directories on one test origin. Inspect their resolved IDs and actual worker script URLs and scopes. Install both in a supported browser and launch each from its own install entry.
- [ ] Update one app and inspect Cache Storage. Confirm only its obsolete caches are removed, its active cache remains, and the second app retains its caches and launches offline. Record the browser, deployment paths, and observed results.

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

## Verify the first launch of generated projects

Use the exact versioned package you intend to deliver. Import it into a disposable ABS library and generate a new project through the normal wizard or CLI. Generation checks can compile and validate sources without installing dependencies. They establish that ABS can publish the project.

For desktop and local web blueprints that ship a launch script, start the documented public launcher directly on a fresh output folder. Use only the advertised host prerequisites and a clean launch environment. For Python, start with no project `.venv`, no preinstalled app dependencies in the host interpreter, and no developer interpreter override. A pinned dependency install belongs in the generated launch workflow where first launch needs it. A local offline wheelhouse is valid when the public launcher performs the install itself. If a real configuration file is required, ship safe defaults or have the launcher create one and document the fields and source. A Python virtual environment (`.venv`) and a dotenv file (`.env`) serve different purposes.

Run the public launcher from outside its folder to catch working-directory assumptions. Verify an actual application action through the running interface, such as navigation and a database-backed workflow. Check subsequent startup without network and persistence after restart. For a bootstrap that installs dependencies, simulate a failed or incomplete installation in a disposable project and check the next run repairs it, or gives an actionable diagnostic for a genuinely missing prerequisite.

Record the platform and interpreter, exact package digest, setup, launcher command, first-run state, install source, observed runtime behavior, and recovery results. Record pre-provisioned developer or test environments as separate checks. A successful launch after manually preparing the runtime is evidence for the prepared environment only. Keep an automated clean-launch recipe with the blueprint when practical. See the [analytics web first-launch verifier](../../blueprints/python-interactive-analytics-studio-web/verify_first_launch.py).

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
