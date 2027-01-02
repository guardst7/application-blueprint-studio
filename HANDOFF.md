# Handoff

## Python Interactive Analytics Studio Web 1.0.2 first launch

Version 1.0.2 is installed in the checkout library. In **New Project**, choose **Python Interactive Analytics Studio Web 1.0.2**, generate, and run `launch_windows.bat` or `./launch_linux.sh`. The launcher prepares the private environment on first use. See the generated README for offline wheels and diagnostics.

The existing `C:\Repos\web-anlalytics-test-1` was repaired in place by provisioning its missing environment. Its original launcher served the dashboard and a filtered CSV. [Import ZIP](artifacts/blueprints/python-interactive-analytics-studio-web-1.0.2.zip) · [Verification](artifacts/evidence/python-interactive-analytics-studio-web/1.0.2/VERIFICATION.md) · [First-launch guide](docs/blueprint-development/BLUEPRINT-DEVELOPER-GUIDE.md#verify-the-first-launch-of-generated-projects)

## Python Interactive Analytics Studio Web 1.0.1

The checkout library includes **Python Interactive Analytics Studio Web 1.0.1**. Select it in **New Project**. The generated README shows how to prepare a local Python environment, start the loopback server, and use the analytics workspaces. The first launch seeds 8,709 observations. **Component gallery** provides the 24 reusable examples. Use **Settings** to preview an import and **Export CSV** to download the current scope and its query context.

The default port is 8050 and the default database is `data/operations.sqlite3`. Both are available as generation options. Native Linux and CPython 3.12 remain pending. [Import ZIP](artifacts/blueprints/python-interactive-analytics-studio-web-1.0.1.zip) · [Design](blueprints/python-interactive-analytics-studio-web/templates/DESIGN.md) · [Verification](artifacts/evidence/python-interactive-analytics-studio-web/VERIFICATION.md)

## Blueprint Library default tab

Open **Blueprint Library** from the sidebar. **Discovery metadata** opens first and shows the selected blueprint's read-only details. Use **Edit** to make changes, or switch to **Overview and evidence** or **File inventory**. Reopening the Library returns to **Discovery metadata**. [Windows preview](artifacts/evidence/blueprint-library-discovery-metadata-windows.png)

## Studio color palette

In **Settings → General**, choose **Studio color palette**. Studio applies and saves the palette as soon as it is selected. **Built-in theme** restores the existing theme preference. If a selected palette is unavailable, Studio uses the built-in theme and explains the fallback in Settings. [Windows capture](artifacts/evidence/studio-color-palette-windows.png) · [Desktop design](docs/GUI-DESIGN.md)

## New Project review plan

Open **New Project** and proceed to **Review plan**. Confirm the destination, project and blueprint summaries, selected options and palettes, and check preflight. **Pending** checks run after **Generate**. Blocked and skipped checks show their reasons beside the status. **Technical details** contains the planned files, exact commands, digest and plan JSON. Use **Copy CLI command** there to copy the generation command for the saved setup. [Windows capture](artifacts/evidence/new-project-review-plan-windows.png) · [Wizard design](docs/GUI-DESIGN.md#wizard)

## Review generation checks before publication

New Project shows each check's status and reason, with **View output** for captured diagnostics. If any check needs attention, choose **Publish with warnings**, **Cancel generation**, or **Decide later**. Open a pending job in Projects or Generation History to resume. The published result and job history show the accepted checks.

In JSON mode, `project create --allow-execute --config PATH` returns `review-required` when a decision is needed. Use the returned job ID and review digest with `project publish --confirm --job ID --review DIGEST` or `project cancel --confirm --job ID --review DIGEST`. Both commands apply to the existing stage. [CLI contract and examples](docs/CLI-SPECIFICATION.md#review-generation-checks)

## Python Interactive Analytics Studio 1.0.1

The checkout library includes **Python Interactive Analytics Studio 1.0.1**. Select it in **New Project**, then start the generated app with `launch-windows.bat` or `./launch-linux.sh`. First launch creates `.venv` and installs the pinned wheels. The generated README covers offline wheels and recovery. The original 1.0.0 project remains available for comparison.

The Windows launcher created a clean environment and opened a populated dashboard. Restart reused that environment. Native Linux is unverified on the available host. [Import ZIP](artifacts/blueprints/python-interactive-analytics-studio-1.0.1.zip) · [Native window capture](artifacts/evidence/python-interactive-analytics-studio/1.0.1/windows-first-launch.png) · [Verification report](artifacts/evidence/python-interactive-analytics-studio/1.0.1/VERIFICATION.md)

## New Project result screen

Start Studio with `launch-windows.bat` on Windows or `./launch-linux.sh` on Linux. In **New Project**, review and authorize generation. The final screen confirms verified publication and shows the project author, description, folder, verification result and elapsed time. **Blueprint used** shows the exact version's category, technologies and prerequisites. Use **Open project folder** or **Open README** to continue, or expand **Technical details** to copy the original result JSON and CLI command.

The [native Windows screenshot](artifacts/evidence/new-project-result-windows.png) shows a real PWA generation from a disposable library. Native Linux verification remains pending. [Test scope and commands](TASK.md#new-project-result-screen)

## New Project autofill

Start Studio with `launch-windows.bat` and open **New Project**. The project details form starts with `C:\Repos` and `Sean T.` in this checkout. Enter a project name to fill the folder slug and Python identifier. Each field remains editable, and successful wizard generation remembers the repository parent and author for the next project.

Windows verification covered defaults before generation, live name suggestions, manual edits and wizard navigation, loaded profiles, failed and declined generation, and defaults after reopening Studio. See [TASK.md](TASK.md#new-project-autofill) for the test commands. Native Linux remains unverified.

## Python Interactive Analytics Studio 1.0.0

The checkout's Blueprint Library includes **Python Interactive Analytics Studio 1.0.0**. Choose it in New Project. The [versioned blueprint ZIP](artifacts/blueprints/python-interactive-analytics-studio-1.0.0.zip) is available for other libraries. The [generated reference ZIP](artifacts/examples/operations-analytics-reference-1.0.0.zip) contains the Windows-verified source output of the native wizard. The generated README documents runtime setup and launchers.

- [Blueprint source and package build](blueprints/python-interactive-analytics-studio/README.md)
- [Native captures of all workspaces and component gallery entries](blueprints/python-interactive-analytics-studio/templates/docs/SCREENSHOTS.md)
- [Windows results, benchmark and pending platform checks](artifacts/evidence/python-interactive-analytics-studio/VERIFICATION.md)

The import into `db/blueprints.db` was verified by the installed version, matching package digest, discovery metadata and the database check. Native Linux and CPython 3.12 verification remain pending.

## Mobile PWA starters

The checkout library includes **PWA – Basic Mobile** and **PWA – Interactive Mobile**, both at 1.0.0. Select either in **New Project**. The generated README gives launcher, build, and test commands. The static runtime uses its own assets and the ABS palette snapshot created at generation.

Native Windows installation and relaunch passed for Pocket Records and Shape Lab in Brave 159.1.101.68. Both reopened from separate Start Menu shortcuts with the test server stopped and retained their data and palettes. Updating Pocket Records preserved its installed identity and left Shape Lab running with its original release. The dedicated test profile and its two shortcuts remain available.

- [Basic Mobile ZIP](artifacts/blueprints/pwa-mobile-basic-1.0.0.zip)
- [Interactive Mobile ZIP](artifacts/blueprints/pwa-mobile-interactive-1.0.0.zip)
- [Verification and remaining platform limits](artifacts/evidence/pwa-mobile/VERIFICATION.md)

## Windows repository file access

Three older blueprint ZIPs had a private Windows ACL from the export workspace. Their files now inherit permissions from `artifacts/blueprints`, and new Windows exports inherit from their destination. As `seant`, all 83 present files were readable and `git add -A` staged all 84 changed paths in temporary Git storage. The real index was preserved. See the [verification record](TASK.md#windows-repository-file-access).

## Unified color palette integration

Checkout `db/blueprints.db` is on schema 4 with five palettes. New Project and unpinned CLI setups select Python Tkinter Desktop 1.3.2, Python Web Application 1.1.1 and PWA Interactive Workspace 1.1.0. The older sealed snapshots remain. The Windows runtime matrix passed all three palette configurations. Native Linux remains unverified. Read the [palette authoring standard](docs/blueprint-development/PALETTE-AUTHORING-STANDARD.md), [CLI examples](docs/PROJECT-GENERATION-GUIDE.md#color-palettes), and the verification status in [TASK.md](TASK.md#unified-color-palette-integration).

## PWA blueprint authoring standard

For new or modified PWA blueprints, start with the [PWA blueprint authoring standard](docs/blueprint-development/BLUEPRINT-DEVELOPER-GUIDE.md#pwa-blueprint-authoring-standard) linked from `AGENTS.md`. It includes the 1.0.2 example, migration steps, and a verification checklist.

## PWA manifest identity 1.0.2

PWA Interactive Workspace 1.0.2 introduced a stable manifest ID from the generated project slug and deployment directory. Builds default to `/<slug>/`. For an existing installation at the domain root or a different repository path, pass its canonical directory to `node build/build.mjs` to preserve the installation identity. See the [deployment instructions](blueprints/pwa-interactive-workspace/templates/docs/OPERATIONS.md) and [verification record](TASK.md#pwa-manifest-identity-102).

## Generated PWA isolation in Brave

PWA Interactive Workspace 1.0.1 generated two independently installable apps at sibling repository paths on one origin. Brave verified distinct identities, scopes, standalone windows, isolated release cleanup and offline relaunch. The setup name and slug drive install metadata. The canonical deployment URL and slug must stay fixed across updates because the manifest identity is the resolved start URL. Version 1.0.1 was the highest installed version for that run. See [TASK.md](TASK.md#generated-pwa-isolation-in-brave) for the library records, browser evidence and regression results.

## Blueprint version visibility and metadata correction

The Blueprint Library lists each installed blueprint once. Use **Version** to inspect or export an older snapshot. In **New Project**, choosing a blueprint refreshes its versions and defaults to the highest numeric version. CLI setups can omit `blueprint_version` for the same default or pin a specific version and digest. The CLI inventory still lists every installed version. See the [desktop workflow](docs/GUI-DESIGN.md) and [CLI contract](docs/CLI-SPECIFICATION.md).

The checkout's live PWA metadata and its authoring `blueprint-metadata.json` now recommend the latest installed version unless one is specified. The checkout still has both original PWA snapshots installed, with their original metadata bytes. The version selection work requires no migration. Windows regression, native Tk, database integrity, original archive round-trip, and normal-account file checks are recorded in [TASK.md](TASK.md#blueprint-version-visibility-and-metadata-correction). The earlier metadata importer and PWA checkpoint are both on GitHub `main` through `51b39b3`.

## PWA – Interactive Workspace 1.0.1

Version 1.0.1 is installed in the checkout's `db/blueprints.db` alongside the original 1.0.0. Workspace Field Notes has the correction in place and its ABS provenance still identifies 1.0.0. Windows Brave verified installation, the update from the original build, standalone offline launch, and direct offline links to Data and Settings with saved values. See the [release record](TASK.md#pwa--interactive-workspace-101), [Brave evidence](artifacts/evidence/pwa-workspace-brave-windows.json), and [package build instructions](blueprints/pwa-interactive-workspace/README.md).

## Blueprint package metadata import

Directory and ZIP imports accept optional package-root `blueprint-metadata.json`. New blueprints receive the supplied fields automatically. Existing blueprints get a comparison when supplied values differ. **Cancel Import** discards the operation, **Keep Existing** installs the package, and **Overwrite** installs the package and applies supplied fields. The shared import transaction keeps the package and its discovery metadata consistent. SQLite remains at schema v3 with the existing normalized relationships.

For headless use, run `blueprint import --source PATH`. Conflict exit code 4 returns the comparison in `data.metadata_comparison` in JSON mode. Rerun with `--metadata-resolution keep-existing` or `--metadata-resolution overwrite` and pass its `review` value to `--expected-metadata-review` to apply the decision to the reviewed snapshot. The core checks the same token for the desktop dialog. See the [CLI specification](docs/CLI-SPECIFICATION.md#review-metadata-during-import) and [package example](docs/blueprint-development/BLUEPRINT-SPECIFICATION.md#optional-discovery-metadata).

Implemented on `main` from `9a243a3`. Windows verification passed 39 automated tests, the native Tk suite, and both database seed checks using the checkout virtual environment and disposable data. Python Tkinter 1.2.0 and Python Web 1.0.0 package generation passed. See [TASK.md](TASK.md#blueprint-package-metadata-import) for commands and [the Windows screenshot](artifacts/evidence/metadata-import-comparison-windows.png). Native Linux was outside the feature verification scope.

## Blueprint metadata feature (2026-12-26)

- Implementation adds `blueprints.db` schema v2 for editable descriptive fields, category, stack technologies, keywords, and supported platforms. Migration uses the existing numbered migration runner and makes a pre-upgrade SQLite backup. Metadata is separate from immutable imported package content.
- Existing imported metadata is backfilled for Python Tkinter Desktop 1.2.0 and Python Web Application 1.0.0 based on each blueprint's manifest, README, and requirements. Both target Windows and Linux; Tkinter requires Python 3.12+, Tcl/Tk and SQLite 3.38+; web requires Python 3.12+ and SQLite 3.38+ and its generated environment installs pinned Flask, Waitress and Jinja2 requirements.
- GUI and CLI implementation is complete. `PYTHONPATH=src;tests;.tools/python-windows py -3.13 -m unittest discover -s tests -v` passed all 30 tests; `py -3.13 db/verify_databases.py` passed; and `PYTHONPATH=src;tests;.tools/python-windows py -3.13 tests/native_gui.py` passed including metadata edit, catalog maintenance, and search. Migrated checkout `db/blueprints.db` with `py -3.13 -m application_blueprint_studio --data-dir db --json database migrate --database blueprints --confirm`; resulting schema v2 passed `database check`. `blueprint metadata search --query python` returned the populated Tkinter and web records. Verified backup: `db/blueprints.before-v2-.abs-database-vnemcpfe.db`.
- Linux GUI remains unavailable on this Windows host. No LLM integration or automated blueprint selection was introduced.

## Normalized metadata lookup follow-up (2026-12-26)

- Existing category, technology, and platform lookups/ID relationships were retained. Migration v3 normalizes keywords in `metadata_keywords` and `blueprint_metadata_keywords(blueprint_key, keyword_id)`. The current live checkout is schema v3; compare it with `db/blueprints.before-v3-.abs-database-deidcr3q.db` to verify preserved fields, lookup IDs, associations, version digests, and package entry bytes.
- GUI now uses the category dropdown plus searchable available/assigned selectors for technology, platform, and keyword values; search filters use catalog dropdowns. GUI catalog maintenance covers categories, technologies, platforms and keywords. CLI supports all four catalogs and per-blueprint add/remove association commands.
- Migration/CLI focused tests and the full Windows Python 3.13 regression suite (31 tests) pass. Native Windows GUI smoke passes these controls. `db/verify_databases.py` and live schema v3 `database check` pass. Existing live data was compared against the pre-v3 backup: two metadata records, nine keyword assignments, existing category/technology/platform lookup records and associations, two package version digests, and 111 exact package entries are unchanged. Linux verification was explicitly out of scope for this feature.

Python Web Application 1.0.0 is installed in `db/blueprints.db`. Its portable package is `artifacts/blueprints/python-web-1.0.0.zip`. Use **New Project** to generate it and follow the generated README. The usual generation check runs when a project is created. Browser and native launcher checks were deferred with the separate verification project.

The checkout's source launchers use `db/` for the application and blueprint databases. The local library contains verified blueprint 1.2.0. For CLI use, pass `--data-dir` with the full path to `db` before the subcommand.

The Python Tkinter blueprint enhancement is in `artifacts/blueprints/python-tkinter-1.2.0.zip`. Import that ZIP into Studio and choose version 1.2.0. Enable `include_relational_example` to add the Relationships page. Generated projects include a SQLite migration guide, and the blueprint's verification guide documents the approved retry when a host denies native hard links. See the 1.2.0 entry in `TASK.md` for the exact digest, Windows results and open verification items.

The Python Tkinter Desktop launcher correction ships in `artifacts/blueprints/python-tkinter-1.0.1.zip`. Import and select version `1.0.1` for both launchers. The existing generated project has the same launchers in its local commit `939e5d3`. See `TASK.md` for the Windows verification and the outstanding native Linux check.

## Current state
Release 1 work is on local branch `release-1-implementation` from clean `main` at `a0ebd02`. The SQLite checkpoint is `da1441f`, the package/library checkpoint is `9eb5263`, and generation, verification and CLI are in `85f81f2`. The desktop, independent starter and native distribution scripts extend those checkpoints. Both seed checks and 22 runtime tests pass on Windows. The desktop integration script exercised real Tk controls and the GUI and CLI produced the same pinned plan.

The importable `python-tkinter` version `1.0.0` is in `artifacts/blueprints/python-tkinter-1.0.0.zip`, with digest `2b95f8d6a73b0a3fa0f144b8a78df485a4fdffcf1ea27f4b5cbb8c856505e101`. Both generated samples passed native Windows source and standalone checks. The exact evidence is `artifacts/evidence/python-tkinter-1.0.0-windows.json`. ABS also passed packaged Windows startup with absent and corrupt libraries. The tested ABS archive and wheel are under `dist/windows/abs-studio-1.0.0-verified`. Runtime databases, virtual environments and native binary outputs remain outside Git history.

## Next session
See `TASK.md` for the Windows evidence and `docs/RELEASE-VERIFICATION.md` for the native Linux commands. Linux remains mandatory and needs an available Linux desktop with Tcl/Tk and a separate native build environment. The production blueprint has no certificate or active pointer. After all platform evidence is accepted, the owner reviews the release and authorizes certification and activation separately.

The source launchers use the documented project `.venv` and the existing GUI command. This Windows checkout has an ignored `.venv` provisioned from the pinned offline wheelhouse. The exact project-root batch launcher opened and closed successfully with disposable data. T12 is partial. The Linux executable mode is recorded in the Git index, and the native Linux launcher checklist in `TASK.md` remains pending. The launcher changes are uncommitted on `release-1-implementation`.

The UI/UX enhancement code is committed at `ce1cd82` (`Implement desktop UI and startup redesign`). First launch initializes both independent SQLite databases through the application startup lifecycle and records whether that setup is incomplete or established. Missing data from an established installation opens recovery rather than silently initializing a replacement. Main navigation now includes Home and Projects; New Project remains the existing wizard action. Administration is under Settings and the primary Home view contains no database operations. The existing generated-job model backs project listings; no project table or new persistence contract was added. See the UI/UX evidence section in `TASK.md`. Windows startup and native GUI were visually reviewed with a disposable data directory. Linux desktop verification, durable screenshot files, and owner visual approval remain open.

On `main`, product workflow correction is implemented in the current worktree: docs/examples/license files and certification samples are optional, imported versions can generate without certification or activation, package import commits immediately after validation, and governance buttons are removed from the ordinary library view. The main sidebar now has five destinations. Full Windows suite (26), native GUI integration, and seed database checks pass. Linux remains unverified; changes are not yet committed.

Selecting `blueprints/python-tkinter` in the desktop folder picker asks whether to add Python Tkinter Desktop to the library. The library shows it is available for New Project after import. The builder can produce a portable folder with `--format directory`, and the importer reports the specific missing package entry. See `docs/DEVELOPMENT.md` for the build command and `TASK.md` for Windows verification.

## Decision boundaries
Owner selected two databases, complete independent snapshot storage without deduplication, import/export, initial Tkinter-only scope, optional local Git init/commit, source and standalone Windows/Linux distribution. Internal contract shapes, dependency candidates, migration mechanics and documented security limits are design proposals to implement/verify without material divergence. If an interface cannot deliver the required result, stop dependent work; report evidence and alternatives.

## Update after each milestone
Record branch/commit, scope, completed requirements, concrete tests and failures, remaining risks, database migration status and next steps. Never record credentials, secrets or unsupported claims.


## Discovery Metadata read-only and edit modes (2026-12-26)

The Discovery Metadata tab now opens read-only with all eight values shown in text boxes and comma-delimited lookup values. Edit reveals the existing database-backed category and searchable association controls. All edits remain staged until Save; Cancel and navigation away discard them. Full Windows regression passed (31 tests), and the native Tk workflow passed read-only, Save, Cancel, navigation discard and database reopen checks. A follow-up layout check confirmed the Edit button stays within the tab at 1130?740 and 860?585, with all eight fields fitting at 1130?740. The top Navigate/Exit menu was removed and Exit added to the sidebar; native GUI verification confirmed both changes. Implementation is in `src/application_blueprint_studio/gui_library.py`; native evidence is the successful run of `tests/native_gui.py`. Linux GUI verification remains unavailable on this Windows host.
