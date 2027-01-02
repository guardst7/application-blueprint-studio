# Implementation plan and tracker

## Python Interactive Analytics Studio Web 1.0.2 first launch

- Reproduced the failure in `C:\Repos\web-anlalytics-test-1` from sealed 1.0.1. Its launcher expected a prebuilt `.venv` and exited before starting Waitress. Created the missing environment with the original pins and verified the existing app's overview and filtered CSV at port 8050.
- Version 1.0.2 makes both generated launchers create their own `.venv`, install pinned wheels and repair incomplete dependency setup. The clean-launch verifier starts the public launcher from a different directory, checks the running app, repeats startup offline and exercises a missing-wheel failure and recovery.
- Updated the blueprint developer guide with the clean first-launch workflow. Windows passed fresh CLI and native wizard generation, the launcher recovery workflow, the Brave browser suite, six generated tests, all 44 ABS regressions and both database seed checks.
- Imported sealed 1.0.2 into the checkout library. Export matched the ZIP and the preexisting library and application data passed preservation checks. Verification is PARTIAL because native Linux and CPython 3.12 execution are pending. [Verification report](artifacts/evidence/python-interactive-analytics-studio-web/1.0.2/VERIFICATION.md)

## Python Interactive Analytics Studio Web 1.0.1

- Created a separate Flask, Waitress and SQLite blueprint on `main` from `fa08d8b`. It adapts the desktop operations dataset, nine workspaces and 24 chart and table components for the browser. Shared filters, chart selection, drill-through, CSV interchange, data quality, and imported palettes work through the generated app.
- Added the manifest, strict setup options, examples, generated source, launchers, license inventory and verification scripts under `blueprints/python-interactive-analytics-studio-web/`. The first visual review caught indistinguishable chart colors on Forest Mint Dark. Version 1.0.1 fixes the fallback and retains the sealed 1.0.0 in library history.
- Windows verification covered deterministic packaging and exact export, CLI and native wizard generation, an independent offline wheel install and batch launch, six generated Flask and SQLite tests, all 44 ABS regression tests, native ABS GUI and palette workflows, and both database seed checks.
- Imported 1.0.1 into the checkout library and verified the sealed export and library integrity. The browser run verified all 24 examples, chart selection, CSV import/export, narrow layout, and palette isolation. Verification is PARTIAL. Native Linux and CPython 3.12 runtime evidence are pending. [Verification report](artifacts/evidence/python-interactive-analytics-studio-web/VERIFICATION.md)

## Blueprint Library default tab

- Reordered the Blueprint Library tabs to **Discovery metadata**, **Overview and evidence**, then **File inventory**. Opening the Library selects the first tab and displays the selected blueprint's read-only metadata.
- Updated the native GUI test to check tab order and initial selection during recovery, then verify that reopening the Library from **File inventory** returns to **Discovery metadata**. The native workflow passed with `PYTHONPATH=src;tests` and `python tests/native_gui.py` on Windows 11, Python 3.13.3 and Tk 8.6.
- All 44 regressions passed with `python -m unittest discover -s tests -v`. The native palette workflow also passed with `python tests/native_palettes.py`.
- Captured the updated Library using PWA – Basic Mobile 1.0.0 from a disposable copy of the checkout databases. The PNG SHA-256 is `5aab891a568436570334d29c4b92241d65cbb4969f387dea2e6970cbdfd6666a`. Native Linux verification remains unavailable. [Windows preview](artifacts/evidence/blueprint-library-discovery-metadata-windows.png)

## Studio color palette preference

- Implemented on `main` from `17fceeb`. Settings → General uses the Color Palette Library's compatible palette IDs for a live Studio appearance preference. The picker saves immediately in the existing application preferences table. Home restores the selection after startup, and the built-in theme remains available when a saved palette is missing or incompatible.
- Applied the installed tokens to the desktop's shared styles, text and list controls, with contrast checks on the base colors and fallbacks for optional roles. Updating or removing the active palette refreshes Studio. Generation continues to resolve palettes from each project's own setup.
- Extended the native palette integration test for selection, library updates, removal fallback, built-in reset, persistence in a new Tk instance, and independent project palette generation. [Desktop design](docs/GUI-DESIGN.md)
- Captured Studio with Forest Mint Dark selected from a disposable copy of the installed palette library. The palette applied immediately, and the preference stored the expected library ID. A fresh Windows process reopened the same workspace and restored the palette on Home. [Windows capture](artifacts/evidence/studio-color-palette-windows.png)
- Windows passed all 44 regressions with `python -m unittest discover -s tests -v`, `python tests/native_palettes.py` and `python tests/native_gui.py` with `PYTHONPATH=src;tests`, and both seed checks with `python db/verify_databases.py`. Verification is PARTIAL across platforms because native Linux was unavailable.

## Human-readable New Project review plan

- Implemented on `main` from `cda0977`. Replaced the wizard's raw review JSON with a destination card, project and blueprint summaries, preflight check rows and selected options and palettes. Kept the wizard actions in a fixed footer, with **Generate** as the primary action.
- Planning presents Pending, Blocked and Skipped statuses. Check results are available after generation through the existing review and publication workflow. The collapsed technical view provides the planned files, exact check commands, pinned digest, exact plan JSON and copyable CLI command.
- Code is in `wizard_review.py`, `wizard.py` and the desktop theme palette. Extended both native Tk integration workflows with plan assertions. [Wizard design](docs/GUI-DESIGN.md#wizard)
- Native Windows verification covered exact plan and CLI parity, clipboard actions, pending, blocked and skipped statuses, selected palette names and defaults, and generation from the new view. A released PWA plan with Node absent from Studio's PATH was inspected at 1130 × 740 in the light theme and 860 × 585 in the dark theme. The preflight warned about Node.js and **Generate** was available in both cases. [Windows capture](artifacts/evidence/new-project-review-plan-windows.png)
- All 44 regressions passed with `python -m unittest discover -s tests -v`. Both `python tests/native_gui.py` and `python tests/native_palettes.py` passed with `PYTHONPATH=src;tests`. Both seed databases passed `python db/verify_databases.py`. Verification is PARTIAL across platforms. Native Linux was unavailable.

## Review generation checks before publication

- Implemented on `main` from `67b49a8`. Studio collects the outcome, reason and bounded output of each generation check. A failed, blocked or skipped check retains the rendered stage for an explicit publication or cancellation decision.
- New Project shows check warnings in the plan and check results before publication. Decisions remain available in Projects and Generation History. The CLI returns `review-required` with a job ID and review digest and supports confirmed `project publish` and `project cancel` actions.
- The review applies to the original stage and evidence. ABS revalidates the file inventory, preserves no-overwrite publication, and records accepted checks in the result and history. Certification still requires passing evidence. The database schema and installed blueprint packages are unchanged.
- Windows verification passed all 44 tests in `python -m unittest discover -s tests -v`, the native `python tests/native_gui.py` and `python tests/native_palettes.py` workflows with `PYTHONPATH=src;tests`, and both seed checks in `python db/verify_databases.py`. The new cases checked incompatible Python, cross-platform staging, stale and modified reviews, and the GUI and CLI publication decisions.
- A separate CLI run imported the released PWA Interactive Workspace 1.1.0 ZIP into disposable databases and used a PATH without Node. Create returned `review-required` with a blocked `build-and-test` check and no destination directory. The confirmed publish command created the source tree and recorded that check as accepted. Verification is PARTIAL because no native Linux runtime was available.
- [Design](DESIGN.md#generate) · [Desktop workflow](docs/GUI-DESIGN.md#wizard) · [CLI contract and commands](docs/CLI-SPECIFICATION.md#review-generation-checks)

## Python Interactive Analytics Studio 1.0.1 launcher correction

- Worked on `main` from `1c3df72`. The reported 1.0.0 project required a pre-existing interpreter and dependencies. Its launch scripts provided no way to create the environment or finish setup after an interruption. The previous launcher verification supplied a prepared interpreter through `ANALYTICS_PYTHON`.
- Updated both generated launchers, shared dependency setup, launch documentation, and the Windows verifier. Both launchers use the project-local `.venv`, existing pinned wheel list and `scripts/run.py` entry point. The launchers retain the prepared-interpreter override and app arguments. The analytics source, SQLite model, palette adapter and project options are unchanged.
- Installed [1.0.1](artifacts/blueprints/python-interactive-analytics-studio-1.0.1.zip) in the checkout library. The sealed export matches the import archive byte for byte. All 14 previous versions, 749 package entries and five palette packages matched the pre-import backup. Only the two analytics discovery instructions and their update timestamp changed among existing library rows. Both databases passed integrity and foreign-key checks. The pre-existing modification to `db/application.db` remains byte-identical.
- Windows first launch from a fresh ABS project passed with 15 pinned packages installed by the generated batch launcher and both SQLite migrations applied. The dashboard rendered 8,709 rows. Offline relaunch, interrupted installation recovery and repair of an incomplete Matplotlib installation passed. The generated suite passed 13 tests and native chart, filter, navigation and palette checks across the three palette configurations. The 40 ABS regressions, native ABS GUI and palette workflows, and both seed checks passed.
- The normal Windows account read and staged the deliverables and library database into a temporary Git index. The real index and the existing application database were preserved during the check.
- Native Linux is unverified on this host. See the [1.0.1 verification report](artifacts/evidence/python-interactive-analytics-studio/1.0.1/VERIFICATION.md) for commands, recovery evidence and file access results.

## New Project result screen

- Replaced the raw result panel with an outcome banner, a reviewed Project summary and a Blueprint used card. The Blueprint card reads from the sealed package used to produce the reviewed plan. The wizard measures elapsed seconds around the generation call and reveals exact JSON and the existing CLI command under Technical details.
- Updated `src/application_blueprint_studio/wizard.py`, added `src/application_blueprint_studio/wizard_result.py`, and extended `tests/native_gui.py`. Documented use in [GUI design](docs/GUI-DESIGN.md#wizard).
- Windows Python 3.13.3 and Tk 8.6.15 passed all 40 tests in `python -m unittest discover -s tests -v`, plus `python tests/native_gui.py` and `python tests/native_palettes.py`, with `PYTHONPATH=src;tests`. The native run generated an older pinned version while a newer version and separately edited library metadata existed. It checked the displayed sealed metadata, elapsed time, published paths, exact JSON clipboard content and the occupied-destination recovery screen. `python db/verify_databases.py` passed both seed checks.
- Imported the released PWA Interactive Workspace 1.1.0 archive into a disposable library and generated it through the wizard using Node.js 24.20.0. Verified visible project and blueprint fields, compact dark layout scrolling, JSON copy and Done navigation. [Windows result screenshot](artifacts/evidence/new-project-result-windows.png)
- Verification is PARTIAL across supported platforms. Native Linux desktop verification is pending.

## New Project autofill

- Updated `wizard.py` and `gui.py` to suggest a folder slug and Python identifier, preserve manual edits and loaded setups, and start a fresh draft from the generation result. `repositories.py` saves the repository parent and author in one transaction after successful wizard generation. Documented the workflow in `docs/GUI-DESIGN.md`.
- Set `C:\Repos` and `Sean T.` in the checkout's live `db/application.db`. Verified both values appear in the native New Project form before generation. Keep this local database change out of source control.
- Windows Python 3.13.3 passed `python -m unittest discover -s tests -v` (40 tests), `python tests/native_gui.py`, `python tests/native_palettes.py`, and `python db/verify_databases.py` with the project's virtual environment and `PYTHONPATH=src;tests` for the test suite. The live application database passed the CLI `database check --database application` using `--data-dir db`.
- Verification is PARTIAL across the supported desktop platforms. Native Linux remains to be tested on a Linux desktop.

## Python Interactive Analytics Studio 1.0.0

- Built the independent analytics source under `blueprints/python-interactive-analytics-studio/` and the [versioned import ZIP](artifacts/blueprints/python-interactive-analytics-studio-1.0.0.zip). The design's catalog lists 24 visual components across nine workspaces. The generated application includes coordinated filters, background SQLite reads, CSV and database lifecycle examples, native screenshots and a customization guide.
- Verified the sealed artifact with ordinary CLI import and generation in a disposable ABS library and native New Project generation. Published a separate [generated reference ZIP](artifacts/examples/operations-analytics-reference-1.0.0.zip).
- After owner authorization, imported the verified ZIP into the checkout launcher library at `db/blueprints.db`. Installed row 14 matches the published package digest, the discovery metadata is present, and the schema 4 database check passed.
- Windows Python 3.13.3 passed 13 analytics tests, zero/single/multi-palette native checks, both independent Windows source launches, 40 ABS regressions, ABS native Tk and palette tests, and both seed checks. The full-scope warm median was 227.0 ms at 8,709 observations and 947.3 ms at 34,837 observations.
- Status is PARTIAL. Native Linux and CPython 3.12 execution remain pending. The enlarged full-scope benchmark is above the proposed 500 ms target. See the [verification report](artifacts/evidence/python-interactive-analytics-studio/VERIFICATION.md) for commands, evidence and the Windows folder-loader result.
- The normal Windows account `seant` read and staged all 101 deliverable paths using temporary Git storage. The live index was preserved.

## Mobile PWA blueprints 1.0.0

- Implemented PWA – Basic Mobile and PWA – Interactive Mobile on `main` from `acbc8b7`. Basic Mobile uses the compact utility patterns of Say-It-Here and Take-My-Meds for a records starter. Interactive Mobile uses Chord Room’s grouped tool navigation and display-first layout for a curve plot and area grid. [Reference and design notes](docs/blueprint-development/MOBILE-PWA-DESIGN.md)
- Built the two deterministic ZIPs and imported them into the checkout launchers’ active `db/blueprints.db`. Basic Mobile has 42 package entries and digest `20a581932c12b7e85649118710b2d306970d61f95cb81bac99ff4f8492b221ed`. Interactive Mobile has 44 entries and digest `2a60fdd86aabae88a9494e165d7ebb72d87f9bc269d1f00571eeb86536f9b3a4`. Both sealed exports matched their published ZIPs. All 11 previous versions and all preexisting library rows matched the backup. The application database matched byte for byte. Both live database checks passed.
- Generated six zero, single, and multi-palette projects through ABS. Native Tk selected and planned both sealed versions from New Project. Both Windows batch launchers started and served the generated apps from another working directory. Both shell launchers passed under Git Bash on Windows. Native Linux was unavailable.
- Ran 40 ABS regression tests, both seed database checks, the native GUI workflow, and the native palette workflow. Rendered the new starters, the three reference apps, and Interactive Workspace in Brave on Windows. Verified functional workflows, the five requested viewport sizes, palette rendering and recovery, a controlled release update, cache cleanup, and server-off reopening of both apps. See the [verification report](artifacts/evidence/pwa-mobile/VERIFICATION.md) for installation status, exact commands, limitations, and evidence.
- Completed the follow-up native Windows PWA checks in Brave 159.1.101.68. Installed both generated multi-palette starters in the same dedicated profile, relaunched each from its own Windows Start Menu shortcut online and with the loopback server stopped, and verified data, palette, title, icon, standalone mode, and worker scope. A Basic-only controlled update preserved its installation and left the Interactive document and cache intact. [Native Windows results](artifacts/evidence/pwa-mobile/VERIFICATION.md#native-windows-installation-and-relaunch)

## Windows repository file access

- The normal Windows account `seant` received access denied on three untracked archives in `artifacts/blueprints`: `python-tkinter-1.1.0.zip`, `python-tkinter-1.2.0.zip` and `python-web-1.0.0.zip`. All three were owned by `CodexSandboxOffline`, had protected ACLs granting access to Owner Rights, SYSTEM and Administrators, and could be opened exclusively by the sandbox account. The previous 81-path check did not establish access to the full working tree. The current inventory has 84 paths, including those three older archives and one tracked deletion.
- Reset the three file ACLs to inherit from their existing parent. Each file kept its owner and SHA-256. The Windows package exporter now stages ZIP and folder exports in a uniquely named directory that inherits from the destination parent. Python 3.13's private temporary-directory ACL was retained by the same-volume rename. The exporter still publishes via the existing atomic no-replace operation.
- Verified as `seant` by hashing all 83 present files and running `git add -A` from Command Prompt with temporary Git storage. The stage contained all 84 paths and the live index was preserved. The nine package tests passed. A sandbox-built Tkinter 1.3.2 ZIP inherited access and matched the distributed ZIP byte for byte when hashed by `seant`. The account also read all 47 files in a sandbox-exported folder. The Tkinter folder importer's separate “Package changed during validation” error reproduced with both staging methods.

## Unified color palette integration

- Working on `main` from `fb046e5` with the existing owner changes in place. The reference palette repository is read-only. The installed blueprint inventory before this change was Python Tkinter Desktop 1.2.0, Python Web Application 1.0.0, and PWA Interactive Workspace 1.0.0 through 1.0.2.
- Implemented palette import and search, GUI and CLI management, project selection, declarative compatibility, portable palette bundles and runtime selection in all three blueprints. The installed defaults are Tkinter 1.3.2, Web 1.1.1 and PWA 1.1.0. Normal CLI planning selected these versions without a pin. Each distributed ZIP rebuilt byte for byte and matched the export of its installed sealed version. Intermediate sealed versions remain in SQLite. The 1.3.0 Tkinter smoke check used a destroyed widget, and Web 1.1.0 could not render the untrusted-host response without a URL adapter. Both are corrected in the defaults.
- Migrated checkout `blueprints.db` to schema 4 with `database migrate --database blueprints --confirm`. The protected recovery copy is `db/blueprints.before-v4-.abs-database-n6t05vfk.db`. Compared all preexisting tables immediately after migration. Existing sealed versions and their entry bytes also matched after imports. The bytes of `application.db` matched before and after. Both full database checks passed. Discovered and imported all five source packages with `palette import`.
- All bytes in the five stored packages matched their individual source files, including documentation, swatches and screenshots. The imported IDs are `forest-mint-dark`, `slate-blue-dark`, `slate-blue-light`, `warm-coral-dark`, and `warm-coral-light`. The CLI lifecycle regression also checked detached source directories, duplicate and invalid imports, incompatible and missing IDs, updates, removals, JSON output and preservation of existing generated snapshots.
- Windows Python 3.13.3 with Tk 8.6.15 and SQLite 3.49.1 passed 40 regression tests via `python -m unittest discover -s tests -v`, `python tests/native_gui.py`, `python tests/native_palettes.py`, and both seed checks via `python db/verify_databases.py`. The palette GUI run drove actual widgets for import, search, swatches, screenshots, documentation, update, removal, single- and multi-palette generation and default designation. GUI and CLI plans matched.
- `tests/verify_palette_projects.py` runs in the reviewed Flask and Waitress environment with `--abs-python .venv/Scripts/python.exe`, `--browser PATH_TO_CHROME`, `--evidence artifacts/evidence`, and the reviewed native PyInstaller interpreter via `--standalone-python`. The Windows run passed all nine combinations, source Tk smoke checks and restart, 8 Web tests per combination, PWA static builds and tests (Node 24.20.0), and the multi-palette Windows PyInstaller 6.16.0 smoke. Chrome 160 checked actual canvas, text and primary-button colors, zero/single chooser absence, default and switched colors, saved choices, unavailable-choice fallback, same-origin mount isolation, and cached PWA palette reload while offline. [Runtime results](artifacts/evidence/color-palettes-windows.json), [palette library](artifacts/evidence/color-palette-library-windows.png), [Tkinter screenshot](artifacts/evidence/color-palettes-tkinter-windows.png), [Web screenshot](artifacts/evidence/color-palettes-web-windows.png), [PWA screenshot](artifacts/evidence/color-palettes-pwa-windows.png).
- Each matrix application used its own files and storage with source lookups restricted to the generated project. Generated test projects, browser profiles and intermediate distribution ZIPs were removed. Native Linux remains unverified. WSL is unavailable on this Windows host.
- The earlier check reported 81 paths and covered the three final ZIPs. See [Windows repository file access](#windows-repository-file-access) for the subsequent full-tree check and archive ACL repairs. The normal account also passed both live database checks. The Color Palettes repository was clean. No commits or pushes were performed.

## PWA blueprint authoring standard

The [Blueprint Developer Guide](docs/blueprint-development/BLUEPRINT-DEVELOPER-GUIDE.md#pwa-blueprint-authoring-standard) defines the mandatory PWA configuration and verification checklist. `AGENTS.md` directs authors to it. Documentation verification passed for all ten requirements, navigation links, the 1.0.2 ZIP digest and eight packaged source files. The documented manifest example resolved as expected at the origin root, a repository path and a custom mount using Node 24.20.0. Git diff whitespace checks passed. Runtime and deployment evidence remains in the release records below.

## PWA manifest identity 1.0.2

- Built `artifacts/blueprints/pwa-interactive-workspace-1.0.2.zip` with `scripts/build_pwa_blueprint.py` and installed it with `blueprint import --source` in the checkout library. The live `db/blueprints.db` contains sealed row 5 with 43 entries and digest `0509d33568ac4b0998225423d166a9441aff75266f4b291f58034f397473b8c1`. Its exported ZIP matches the distribution byte for byte. ZIP SHA-256 is `c365e70521ae9c8a65372256e9e91d1e7a1571ebcc85df461435cab3808bf887`. The prior library rows, including both PWA snapshots, were preserved. SQLite integrity and foreign-key checks passed.
- The build derives an origin-relative ID from the project slug and deployment directory. A default build uses `/<slug>/`. An explicit build path, including `/`, preserves the legacy resolved start URL identity at that deployment. Local preview uses its existing mount argument. `start_url` and `scope` retain their existing values.
- On Windows with Node v24.20.0, two default CLI generations selected 1.0.2 and passed six generated tests each. On `https://example.test`, North Harbor Notes resolved to `/north-harbor-notes/?app=north-harbor-notes` and South Ridge Records resolved to `/labs/south-records/?app=south-ridge-records`. Both IDs matched their prior fallback identity and survived a rebuild changing only `start_url` to `./index.html?mode=resume#settings`. Native Tk verified the same default version and digest in New Project against a disposable copy of the library. The live CLI plan also resolved 1.0.2.
- With Python 3.13.3 and `PYTHONPATH=src;tests`, `python -m unittest discover -s tests -v` passed 39 tests and `python tests/native_gui.py` passed. `python db/verify_databases.py` passed both seed checks. Browser installation, offline and deployment checks from the previous release were outside this verification scope.
- The normal Windows account read and staged all 12 changed files in an isolated Git index. The existing file owners and access-control descriptors were preserved. The pre-existing `application.db` working-tree bytes match the baseline. Local commit `fb046e5` on `main` contains the blueprint sources and release ZIP.

## Generated PWA isolation in Brave

- Verified on `main` at `5f320e1`. The SQLite inventory contains one PWA blueprint, `pwa-interactive-workspace`, with sealed rows 3 (1.0.0, digest `fc1ce65fed9d99ab29058a3dbb2fcb81150146eab82bf16ca40a5c55d4e364b8`) and 4 (1.0.1, digest `965a5d9790b71232857ce7951d5fbd4a50d2ba125bfc00cf61a6a14915fe2f48`). Every file BLOB matched its distributed ZIP. Rebuilding the 1.0.1 authoring inventory differed only in the previously refreshed discovery-metadata file. The original 1.0.0 has the cold offline fragment defect already corrected in 1.0.1.
- ABS `project create --config PATH --allow-execute` generated North Harbor Notes and South Ridge Records, then generated North again with app version 1.0.1 using the same blueprint, slug and name. Explicit 1.0.0 blueprint generation also passed its built-in checks. Each generation passed five Node tests. The fixture server used the generated build and serve modules and served both apps under sibling repository paths on one loopback origin.
- In Brave 159.1.101.68 on Windows, both apps loaded with browser-resolved identities ending in `/north-harbor-notes/?app=north-harbor-notes` and `/south-ridge-records/?app=south-ridge-records`. Brave reported no installability errors. Names, short names, both decoded PNG sizes, relative resources, startup URLs and worker scopes matched each generated app. Both apps installed in one isolated profile and launched in separate standalone windows. The owner installed North during the run. South was installed with the desktop shortcut unchecked. North's temporary desktop shortcut was removed before the final verification.
- Declining the North update retained the old release. Accepting it in the foreground reloaded North at app version 1.0.1, retained its identity and saved record, and removed only its previous cache. South's window, cache and storage survived. Initial update attempts in a background window timed out while the dialog close event was pending. Both installed apps relaunched with the server stopped. Fresh tabs also opened North's Data and South's Settings offline. The test apps and profiles were disposable. No generated fixture was edited after publication.
- Windows regression passed all 39 tests via `.venv/Scripts/python.exe -m unittest discover -s tests -v` with `PYTHONPATH=src;tests`. `tests/native_gui.py` passed and `db/verify_databases.py` passed both seed checks. The run found no new defect in the current PWA package or generator. No package, database or generated application in the owner's workspace needed changes.

## Blueprint version visibility and metadata correction

- The Blueprint Library displays one row per blueprint ID. The Version control defaults to the highest installed version and selects the snapshot used for file browsing, export, comparison, and verification. New Project uses separate Blueprint and Version controls. CLI project planning and creation use numeric version order when the setup omits a version. Explicit versions and expected digests are checked as supplied, and the CLI inventory continues to list each installed version.
- Reviewed the three installed blueprint metadata records. Updated only the PWA generation instructions through `blueprint metadata update` and applied the same wording in `blueprint-metadata.json` authoring source. Python Tkinter and Python Web already use version-independent instructions. The checkout library comparison covered 55 schema objects and 16 tables, including normalized lookup data, four installed version rows, and 197 package entries. Only the PWA instructions differed. The live database passed integrity, foreign-key, and package checks. The application database and all seven existing ZIP file hashes matched before and after.
- On Windows with Python 3.13.3, SQLite 3.49.1, and Tk 8.6.15, set `PYTHONPATH=src;tests` and run `.venv/Scripts/python.exe -m unittest discover -s tests -v` and `.venv/Scripts/python.exe tests/native_gui.py`. The 39-test suite and native GUI checks passed. Coverage includes late older imports, numeric ordering, exact older-version export and generation, provenance, GUI and CLI default parity, and metadata import with omitted values, Keep Existing, and Overwrite. Both pristine database checks passed via `.venv/Scripts/python.exe db/verify_databases.py`.
- A disposable library imported the original PWA 1.0.1 and then 1.0.0 ZIPs, including their fixed-version metadata. Both exports matched the original ZIPs byte for byte. The omitted setup planned 1.0.1 and the explicitly pinned setup planned 1.0.0, each with its installed digest.
- GitHub `main` contained the metadata importer at `c9754cc`. The prior PWA checkpoint was committed and fast-forward pushed as `51b39b3` before implementation. The normal Windows account read and hashed both PWA archives, the live library, and the authoring metadata. The checkpoint archives were staged under that account. The live database is local runtime data.

## PWA – Interactive Workspace 1.0.1

- Built and imported `artifacts/blueprints/pwa-interactive-workspace-1.0.1.zip` into checkout-local `db/blueprints.db`. ZIP SHA-256 is `77140eeb55db4cfec87f6fca88af5949851803529882572ba11e206150ac5853`. Studio package digest is `965a5d9790b71232857ce7951d5fbd4a50d2ba125bfc00cf61a6a14915fe2f48`. Studio exported both installed versions as byte-identical copies of their ZIPs. The original 1.0.0 digest is `fc1ce65fed9d99ab29058a3dbb2fcb81150146eab82bf16ca40a5c55d4e364b8`. The live library passed `database check --database blueprints`.
- Applied the existing correction and its regression assertions to `C:\Repos\workspace-field-notes` in `app/scope.mjs` and `tests/workspace.test.mjs`. `.abs-provenance.json`, `.abs-setup.json`, and `app/project.mjs` retained their exact bytes. The project still records 1.0.0 as its generating blueprint. On Windows with Node v24.20.0, `node --test tests/workspace.test.mjs` passed all five tests and `node build/build.mjs` produced all 16 static resources in `dist/c6a9ab84066291cd2a5b0edcaa47d3106ff40babb6c46e57a5b0d3426e33d0e9/`.
- Verified Windows Brave 159.1.101.68 with the existing browser runner and Brave's native UI in an isolated profile. The app installed and opened standalone. With the original build running, declining the update kept it active and approving the update loaded the corrected release. The record, theme and compact spacing preference survived. With the server stopped and the loopback connection refused, the installed app reopened from its Windows shortcut. Fresh tabs opened `#data` and `#settings` directly and displayed their saved values. [Brave verification evidence](artifacts/evidence/pwa-workspace-brave-windows.json).
- The runner's initial connection-refused assertion compared the whole nested error and stopped after the update. The assertion now checks the error code, and the offline checks were completed in the same profile through Brave's UI. No hosted release was published.

Run the focused Windows verification from the Studio checkout. The runner serves the original generated build first and waits for installation through Brave's own prompt. It then switches to the corrected build at the same URL.

```powershell
node tests/pwa_workspace_browser.mjs C:/Repos/workspace-field-notes 'C:/Program Files/BraveSoftware/Brave-Browser/Application/brave.exe' artifacts/evidence .tools 6b7c04d83e050f82fad0331a7729aaa425be107703aa247d1821f1c281c6cd9b
```

## Blueprint package metadata import

- Implemented on `main` from `9a243a3`. Package validation, the library import transaction, the metadata repository, the CLI, and the desktop import flow now handle optional `blueprint-metadata.json`. Updated the package specification, developer guide, discovery metadata guide, and CLI specification. The migration schema and versioned blueprint packages retain their existing contents.
- Baseline on Windows with Python 3.13.3, SQLite 3.49.1 and Tcl/Tk 8.6.15. With `PYTHONPATH=src;tests`, `.venv\Scripts\python.exe -m unittest discover -s tests -v` passed 31 tests before the change and 39 after it, exit 0. The new cases exercise both package sources, omission and explicit clears, strict validation, catalog normalization and reuse, immutable export, comparison and stale review rejection, and rollback with a real SQLite failure after package insertion and catalog updates.
- With the same environment, `.venv\Scripts\python.exe tests/native_gui.py` exited 0. Native Tk verified the comparison in light, system, and dark themes, all fields, wrapped and scrollable values, Cancel Import, Keep Existing, Overwrite, and the existing edit and discovery flow. Captured [the comparison dialog](artifacts/evidence/metadata-import-comparison-windows.png) on Windows with a disposable fixture.
- `.venv\Scripts\python.exe db/verify_databases.py` exited 0 for both seed copies. Disposable installed libraries passed schema equality, `PRAGMA integrity_check`, and `PRAGMA foreign_key_check`. The full suite imported the existing Tkinter 1.2.0 and Python Web 1.0.0 ZIPs and passed their generated project checks. It also verified a package with bundled metadata generates without copying that file into the project.
- No tests were skipped in the recorded Windows runs. Native Linux was outside this task's verification scope. The owner library and generated projects were not used as test fixtures.

## Python Web Application blueprint 1.0.0

- Added the Flask 3.1.3, Waitress 3.0.2, Jinja2 3.1.6 and SQLite blueprint in `blueprints/python-web/`. It includes source templates, two setup examples, Windows/Linux launchers, documentation and generated application tests.
- Built `artifacts/blueprints/python-web-1.0.0.zip` with `scripts/build_web_blueprint.py`. Studio imported the 57-entry package into `db/blueprints.db` with digest `db64bfe186c97c659600b280dfbb7fd62de585ee50d6da7ed1531e517c9ede63`. ZIP SHA-256 is `06c6a1e037295b21075f9774d4c03debf5b54b640b9bf8c96c7aaabd70252ff3`.
- The owner directed that the separate verification project be dropped. Import passed, the isolated dependency installation passed `pip check), and Git Bash accepted the Linux launcher syntax. Studio will run the generation check when a user creates a project. End-to-end generated launch, browser, CRUD and native launcher verification remain unexecuted.

## Checkout-local Studio data

- Both source launchers select `db/` in the checkout. Studio validated the existing database pair, imported Python Tkinter Desktop 1.2.0 into `db/blueprints.db` and verified the installed digest. The application database hash matched before and after the import.
- The owner confirmed that the pristine initialization copies live in `db/backup/init/`. `db/verify_databases.py` now verifies copies from that location and passed both checks. Windows native GUI smoke passed against the live `db/` databases. Native Linux launch remains unverified.

## Python Tkinter blueprint 1.2.0

- Continued the existing 1.1.0 design-system work on `main` at `92d8885`. Added the numbered migration sequence and rollback test in the reference store, the default-off Collections and Items example and its conditional files, and the native hard-link failure diagnostic. Changes are in `blueprints/python-tkinter`, `scripts/build_blueprint.py`, and `tests/test_tkinter_blueprint.py`. The existing 1.1.0 ZIP was preserved.
- `py -3.13 scripts/build_blueprint.py --output artifacts/blueprints/python-tkinter-1.2.0.zip` validated all 54 entries. A second build produced identical ZIP bytes. Studio installed, exported and reimported the package through disposable SQLite libraries with identical entries. Package digest `68ecc5ceac4432ddd93a7294e3167f7c46fd361460eb9a6447b166d64a524f3b`, ZIP SHA-256 `1e6d0857693daf4c42c4deaee4b0da501f153d8a7e927199897bc54db38ea9b6`.
- Studio published all three samples in a disposable Windows workspace. The generation check passed with 7 tests each for default and demo and 10 for relational. `python scripts/smoke_gui.py` opened a real Windows Tk window for each sample and all three exited 0. The enabled run exercised the picker, editing, filtering, sorting, archive, restore and filtered CSV. Python 3.13.3, Tcl/Tk 8.6.15, SQLite 3.49.1.
- `py -3.13 -m unittest discover -s tests -v` passed all 28 ABS tests, including actual generation with the option absent and enabled. `py -3.13 tests/native_gui.py` and `py -3.13 db/verify_databases.py` exited 0. An injected `EACCES` in the generated test produced exit 1 and the expected host-block message with Errno 13. The unmodified native hard-link test passed in all three published samples.
- [Windows source evidence](artifacts/evidence/python-tkinter-1.2.0-windows-source.json) includes the initial sandboxed standalone failure. The windowed executable returned 1. A diagnostic console build reported that Tcl could not load `init.tcl`, and the native Tcl interpreter could not read the sandboxed copy despite Python reading bytes identical to the installed Tcl file.
- The approved native Windows retry rebuilt the identical ZIP and ran Studio's `blueprint verify --id python-tkinter --version 1.2.0 --allow-execute` workflow. All three samples rendered deterministically, and each passed `compile-and-test`, `native-smoke`, and `standalone-smoke` with exit 0 using PyInstaller 6.16.0. The exported [Studio verification report](artifacts/evidence/python-tkinter-1.2.0-windows.json) records all nine checks against policy 1 and the exact package digest.
- Linux source and standalone verification remain open because WSL is unavailable on this Windows host. Run the published sample matrix on a native Linux desktop with Tcl/Tk and the reviewed build tooling. The blueprint still needs owner review, certification and activation.

## Python Tkinter Desktop launcher correction

- Version `1.0.1` adds `launch-windows.bat` and `launch-linux.sh` at the generated project root. Both call the existing `scripts/run.py`. The builder records Linux mode `0755` and writes Windows batch files with CRLF. The existing `1.0.0` ZIP retained SHA-256 `7bed0249341d4b29bb0cdee385de0711643fa7e662047d7ed6659ca2c78031cb`.
- `artifacts/blueprints/python-tkinter-1.0.1.zip` has package digest `f49b7a17179b72825afa58e8f9a720f00da144ab7b28e351cf94bd6ac94adec0`. On Windows, `.tools/check-tkinter-launchers.py` verified ZIP export and reimport, launcher bytes and Linux mode, and actual generation with five passing starter tests. Native Windows batch launches from another directory passed using system Python and `.venv`. Missing Python, missing Tcl/Tk, and an application startup error each displayed diagnostics and paused. Python 3.13.3, Tcl/Tk 8.6.15, and SQLite 3.49.1 were used.
- `C:\Repos\my-test-bp-project-1` received the two launchers and README instructions in local commit `939e5d3`. Its Windows batch launcher passed the native smoke check using a disposable data directory.
- Full ABS suite, 27 tests, and `tests/native_gui.py` passed on Windows. Linux mode is stored in Git and the ZIP. Git Bash passed syntax and missing-Python checks. Native Linux startup remains unverified because WSL and a Linux desktop are unavailable here.

## Release 1 work tracker

Initial baseline: design ready for implementation; application and real blueprint not implemented. Complete tasks in dependency order. One coherent pass with testing and checkpoints; stop only on material blockers or decisions. Do not spend compute on backlog.

| ID | Work package | Exit evidence | Status |
|---|---|---|---|
| T00 | Inspect repo, preserve status, confirm project and branch; inventory Python/Tk/SQLite and local prerequisites | baseline, environment, Git plan | COMPLETE |
| T01 | Review delivered schemas/DBs, ADRs, contracts; run db verifier; validate JSON schemas; establish app packaging/config | no unresolved contract inconsistencies, tests reproducible | COMPLETE |
| T02 | Core domain, errors, services, SQLite repositories, migrations, app-data resolution, backup/recovery | unit + real SQLite negative/integrity tests | COMPLETE |
| T03 | Package parsing, validation, import, inventory, compare/export, certification/activation | fixture round-trip, invalid package, atomic import, immutable snapshot and lifecycle tests | COMPLETE |
| T04 | Setup schemas/defaults, declarative planning, template rendering and no-clobber staged publication, recovery/Git | deterministic outputs, failure/cancel and path tests | COMPLETE |
| T05 | Verification coordinator/authorization, platform evidence and certification gates | trusted fixture checks, blocked/fail/pass cases; bounded process runner | COMPLETE |
| T06 | Headless CLI and JSON response contract | CLI end-to-end tests, no-display run, exit codes | PARTIAL |
| T07 | Functional independent Python Tkinter reference project, then parameterized package | baseline features tested, executable starter; reviewed contract | COMPLETE |
| T08 | Tkinter GUI screens/wizard using services, cancellation and recovery | real UI smoke tests, GUI/CLI plan equivalence | PARTIAL |
| T09 | Build importable blueprint artifact, test generated projects on Windows/Linux, certify/activate on approved evidence | platform report, exact version/digest, license inventory, no false certification | BLOCKED |
| T10 | Developer kit and independent contract fixture showing discovery without changing core | extension walkthrough and tests, complete documents | COMPLETE |
| T11 | Build standalone ABS Windows/Linux artifacts; run full release gates and report remaining gaps | packaging, native runtime, full traceability, handoff | BLOCKED |
| T12 | Add source GUI launchers for Windows and Linux | native launches, startup diagnostics, preserved data, executable Linux script, regression suite | PARTIAL |

## Rules for updating
Record commands, tool versions, exit codes and evidence paths. Status values: NOT STARTED, IN PROGRESS, BLOCKED, PARTIAL, COMPLETE; mark COMPLETE only with exit evidence. If Windows/Linux verification cannot run in current environment, retain BLOCKED/ PARTIAL and give exact native commands and consequence. No unapproved commits/pushes to remote. Treat the pristine databases as deliverable starting files, not operational fixtures to mutate.

## Implementation evidence

- Baseline was clean `main` at `a0ebd02` in `C:\Repos\application-blueprint-studio`. Local work is on `release-1-implementation`.
- Windows host uses Python 3.13.3, SQLite 3.49.1 and Tcl/Tk 8.6.15. A real Tk root opened and closed. WSL is unavailable on this host.
- `py -3.13 db/verify_databases.py` exited 0 and verified both delivered seeds on copies.
- With `$env:PYTHONPATH='src'`, `py -3.13 -m unittest discover -s tests -v` exited 0 with five repository tests, covering real SQLite lifecycle, maintenance exclusion, migration backup and rollback, corrupt recovery and transaction rollback.
- Windows testing tools are isolated in `.tools/python-windows` and were installed offline from `.tools/wheels-windows`. Neither directory is tracked.
- With `$env:PYTHONPATH='src;.tools/python-windows'`, `py -3.13 -m unittest discover -s tests -v` exited 0 with 12 tests. The additional cases directly exercise ZIP and directory fidelity, binary previews, version compare and delete, transactional rollback, immutable entries, strict schemas and rejection of unsafe names and archive entry types.
- The same command exited 0 with 19 tests after adding planning, authorization, verification, publication and CLI. Tests exercised real scoped Windows subprocesses, timeout and environment redaction, concurrent no-replace, deterministic tracked bytes, cancellation, a simulated journal failure after actual rename, evidence transfer and missing-platform blocking, and a headless entry point with no `tkinter` import. Synthetic fixture certification in disposable databases gives no production blueprint credit.
- Final Windows regression run used `$env:PYTHONPATH=(Resolve-Path src).Path` and the isolated Python 3.13.3 build environment. `python db/verify_databases.py` and `python -m unittest discover -s tests -v` exited 0. All 22 tests passed, including two concurrent generators, a real local Git initial commit with user hooks disabled, and process-tree timeout cleanup.
- `python tests/native_gui.py` exited 0 on Windows. In a native Tk window it exercised seven screens, recovery, a lazy file preview, a synthetic blueprint's schema-derived options, setup save/load through profiles, identical GUI/CLI plans, generation, history and resizing. Platform-wide usability and manual visual acceptance remain open.
- From the independent reference directory, `python scripts/headless_check.py` passed five SQLite and record tests, and `python scripts/smoke_gui.py` passed. The exact default and demo blueprint samples then each passed their compile/test, native GUI and standalone checks on Windows. The evidence envelope is `artifacts/evidence/python-tkinter-1.0.0-windows.json`.
- `scripts/build_blueprint.py` reproduced the same portable package digest and ZIP bytes. The artifact is `artifacts/blueprints/python-tkinter-1.0.0.zip`. Its package digest is `2b95f8d6a73b0a3fa0f144b8a78df485a4fdffcf1ea27f4b5cbb8c856505e101`.
- `python scripts/build_abs.py --output dist/windows/abs-studio-1.0.0-verified` produced the Windows archive and Python wheel with native notices and preserved wheel-license paths. The packaged ABS recovery smoke passed with missing and corrupt libraries. A disposable installation of the built wheel initialized `application.db` using bundled SQL and validated the blueprint using its bundled schema. Build evidence and hashes are in `artifacts/evidence/abs-1.0.0-windows-build.json`.
- Linux CLI without a display, desktop and packaging tests, exact Linux blueprint evidence, and owner review remain required. See `docs/RELEASE-VERIFICATION.md` for commands. The production blueprint is imported only into disposable validation libraries and remains uncertified and inactive.

## T12 launcher evidence

- Added `launch-windows.bat` and `launch-linux.sh`. Updated `README.md`, `TASK.md`, and `HANDOFF.md`. Both wrappers use the documented project `.venv`, run the existing `python -m application_blueprint_studio gui` entry point, and leave data resolution with ABS.
- Windows native test `$absNative = (Get-Content .tools/native-python-windows.txt).Trim(); & $absNative .tools/check-launcher-windows.py` exited 0. A real ABS window opened and closed with exit 0 both from a disposable project path containing spaces and from a different working directory. Both existing runtime database hashes matched before and after each launch. Missing Python and missing packages displayed help and paused before exit 1. An intentional application startup error paused and preserved exit 2. Evidence is `.tools/launcher-checks-windows.json`. Runtime was Python 3.13.3, SQLite 3.49.1, and Tcl/Tk 8.6.15.
- This checkout's formerly missing `.venv` was set up once from the pinned local Windows wheels with `pip install --no-index --find-links .tools/wheels-windows -r requirements-runtime.txt`. `pip check` passed. Launching the exact project-root `launch-windows.bat` then opened a visible ABS window and returned 0 on normal close. The test used a disposable application-data path. Evidence is `.tools/launcher-checkout-windows.json`.
- With `PYTHONPATH` set to `src` and the same Python environment, `python -m unittest discover -s tests -v` passed all 22 tests and `python db/verify_databases.py` passed both seeds, with exit 0 for each. Logs are `.tools/launcher-regression-windows.log` and `.tools/launcher-seeds-windows.log`.
- `git ls-files --stage -- launch-linux.sh` records mode `100755` (Git 2.55.0.windows.5). The file has LF line endings. With Git for Windows Bash 5.3.15, `sh -n launch-linux.sh` returned 0 and `sh launch-linux.sh` reported the missing Linux `.venv` and returned 1. Native Linux startup, errors, signals, and data preservation remain unverified because the current host has no Linux runtime.

## UI/UX enhancement implementation (2026-12-26)

- Focused implementation commit: `ce1cd82` (`Implement desktop UI and startup redesign`). Pre-existing launcher changes and overlapping README/TASK/HANDOFF work remain outside that commit.
- Startup lifecycle now uses `.abs-install-state.json` in the runtime data directory. A genuinely fresh directory initializes both independent stores; an `initializing` marker safely resumes only that known interrupted first setup. A `ready` marker plus a missing database fails into recovery and never recreates it. Existing stores are migrated through the existing backed-up migration service and validated. No database schema, ownership, package, or generation contracts changed.
- The desktop startup runs in its worker queue with visible progress. Startup failures open a recovery screen whose Data Management area remains available. Home and Projects use actual generation-job records because the existing application has no separate saved-project table. New Project remains the existing explicit generation wizard. Blueprint import, profiles, history, settings and help remain reachable. Database functions are under Settings → Administration.
- Shared ttk styling now provides light/dark palettes and visible primary actions. Empty Home and Library states have direct next steps. Help and the GUI/operations guides describe the actual startup and recovery flow.
- With `PYTHONPATH=src;.tools/python-windows`, `py -3.13 -m unittest discover -s tests -v` exited 0; all 25 tests passed in 57.938 seconds. The three new startup tests cover fresh initialization and second-launch database-byte preservation, safe resumption from the explicit interrupted marker, and refusal to recreate an established missing database. `py -3.13 db/verify_databases.py` exited 0 for both seed stores. `py -3.13 tests/native_gui.py` exited 0 and exercised all seven destinations, recovery access, import/library inspection, wizard/profile, GUI/CLI plan parity, generation/history, and resize.
- A real desktop launch with the repository `.venv` and isolated `%TEMP%\abs-ui-review-20261226` data initialized both databases and opened Home. Home and Settings → Administration were visually reviewed; the primary action contrast issue was corrected and rechecked. Screenshots were shown during the session; durable screenshot files have not been archived. Linux desktop verification and owner visual approval remain outstanding.

## Product workflow correction (2026-12-26)

- Audit found import rejected packages without docs/examples/README/LICENSE/CHANGELOG and required certification samples; generation resolved only active certified versions; wizard listed only certified versions; library import added an extra approval dialog.
- Package contract now requires controls, templates, and generation checks for each target. Documentation/examples/license files and certification samples/checks are optional. Digest, safe path, schema, size, and template validation remain mandatory.
- Imported versions can be selected and generated directly. Existing active versions remain preferred; otherwise the most recently imported version is the default. Import validation is followed by immediate atomic library install. The primary sidebar is Home, Projects, Blueprint Library, Settings, Help. Governance actions were removed from ordinary library controls; verification remains available.
- Windows results: full suite 26 passed (`py -3.13 -m unittest discover -s tests -v`); native Tk workflow passed (`py -3.13 tests/native_gui.py`); both DB seed checks passed (`py -3.13 db/verify_databases.py`). Linux visual/runtime checks remain unverified.

## Tkinter blueprint folder import fix

- The owner-selected `blueprints/python-tkinter` folder holds the reference app and build inputs. The build script creates `templates/`. When that folder is selected, the desktop asks in plain language whether to add Python Tkinter Desktop to the library. The library shows the imported version and points to New Project. Other imports report the missing package entry in plain language.
- `scripts/build_blueprint.py --format directory --output PATH_TO_NEW_FOLDER` builds a folder and checks its paths and bytes with the importer. A folder built under `.tools/blueprint-packages/python-tkinter-1.0.0` imported and reloaded from disposable SQLite with all 41 entries. The ZIP build reproduced the bundled ZIP byte for byte.
- Windows Python 3.13.3 verified all 27 automated tests and both database seed checks. After revising the dialog text, `tests/native_gui.py` passed a Windows rerun that confirmed cancel and import behavior, the installed digest, and the New Project message. Linux desktop behavior remains unverified. The worktree retains this fix alongside the prior workflow edits.

## Blueprint metadata feature (2026-12-26)

- Added blueprints database migration v2 with normalized category, technology and platform catalogs; one metadata record per stable blueprint key; many-to-many stack/platform associations; and individual keywords. Existing versions and package entries remain untouched. Migration backfills `python-tkinter` 1.2.0 and `python-web` 1.0.0 from their checked-in manifests, READMEs and requirements, including Python 3.12+, SQLite 3.38+, and Windows/Linux support.
- Added shared database-backed metadata CRUD, clear, catalog maintenance and combined case-insensitive search. CLI commands are `blueprint metadata show|update|clear|search|catalog`; JSON search returns full metadata for each candidate. Blueprint Library now edits all fields, maintains catalogs, filters metadata, and shows name/category/summary in results.
- Added repository migration/CRUD and CLI integration tests. Windows Python 3.13 `unittest discover -s tests -v` passed all 30 tests; `tests/native_gui.py` passed with direct metadata edit, catalog maintenance and search coverage; `db/verify_databases.py` passed. Migrated checkout `db/blueprints.db` to schema v2 using the CLI; pre-migration backup is `db/blueprints.before-v2-.abs-database-vnemcpfe.db`. `database check` returned schema v2 and JSON search returned both fully populated blueprint records.
- Changed files include the v2 migration, `metadata.py`, repository/application wiring, CLI, Library GUI, metadata-focused tests, and CLI/database/README documentation.

## Normalized blueprint metadata lookup (2026-12-26)

- Schema inspection confirmed category, technology, and platform already had shared case-insensitive lookup tables and ID-based associations. Added only missing keyword normalization in migration v3: a shared `metadata_keywords` catalog and ID-based many-to-many associations. Existing v2 free-text keyword assignments are converted by trimmed, case-insensitive label reuse; category/technology/platform IDs and associations are unchanged.
- Replaced comma-separated GUI technology/platform/keyword inputs with searchable available/assigned lists and individual assignment removal. Category remains a read-only catalog dropdown. Metadata search uses four lookup-backed selectors. Catalog maintenance and reusable keyword addition are available in the GUI. CLI adds keyword catalog operations and individual `metadata associate` add/remove while retaining `metadata update --keyword` behavior and full JSON results.
- Populated v2-to-v3 migration test passed with two shared-keyword blueprints and non-default free-text edits. It verified associations, catalog rename/delete, FK integrity, and exact package bytes. Checkout comparison against the matching pre-v3 backup passed: 2 metadata rows, 9 keyword assignments, all existing catalog IDs/other associations, 2 version digests, and 111 exact package entries preserved. Live database check and normalized JSON search passed.
- Native Windows GUI check now exercises readonly category control, selection/assignment/removal, keyword catalog creation, lookup-backed filters, and metadata save. Full Windows Python 3.13 regression suite passed all 31 tests. The database seed verifier and live schema v3 check passed; normalized JSON discovery returns full metadata.
- Windows visual review found and fixed the primary action contrast issue. Home and Administration were visually inspected on the actual Tk window. Screenshots were shown during the session; durable screenshot files have not yet been archived.

### Remaining native Linux launcher checks

Run in Bash from the project root on a Linux desktop with the documented `.venv` set up. Record each result with the Linux Python, Tk, SQLite and shell versions.

```bash
repo="$PWD"
test -x "$repo/launch-linux.sh" && sh -n "$repo/launch-linux.sh"
"$repo/.venv/bin/python" -c 'import sys, sqlite3, tkinter; print(sys.version.split()[0], sqlite3.sqlite_version, tkinter.Tcl().call("info", "patchlevel"))'
scratch=$(mktemp -d)
project="$scratch/ABS project with spaces"
mkdir -p "$project/db" "$scratch/Other folder" "$scratch/no-python" "$scratch/no-packages"
cp -p "$repo/launch-linux.sh" "$project/"
cp -R "$repo/src" "$repo/docs" "$project/"
cp -R "$repo/db/migrations" "$project/db/"
ln -s "$repo/.venv" "$project/.venv"

for database in application blueprints; do
  PYTHONPATH="$project/src" "$project/.venv/bin/python" -P -m application_blueprint_studio \
    --data-dir "$scratch/profile/application-blueprint-studio" database initialize --database "$database" --confirm
done
sha256sum "$scratch/profile/application-blueprint-studio/"*.db > "$scratch/before.sha256"
(cd "$project" && XDG_DATA_HOME="$scratch/profile" ./launch-linux.sh); echo "project exit=$?"
(cd "$scratch/Other folder" && XDG_DATA_HOME="$scratch/profile" "$project/launch-linux.sh"); echo "outside exit=$?"
sha256sum -c "$scratch/before.sha256"

env -u DISPLAY -u WAYLAND_DISPLAY XDG_DATA_HOME="$scratch/profile" "$project/launch-linux.sh"; echo "display exit=$?"
cp -p "$repo/launch-linux.sh" "$scratch/no-python/"
"$scratch/no-python/launch-linux.sh"; echo "missing Python exit=$?"
cp -p "$repo/launch-linux.sh" "$scratch/no-packages/"
"$repo/.venv/bin/python" -m venv --without-pip "$scratch/no-packages/.venv"
"$scratch/no-packages/launch-linux.sh"; echo "missing packages exit=$?"

XDG_DATA_HOME="$scratch/profile" "$project/launch-linux.sh" &
launcher_pid=$!
read -r -p 'After the GUI opens, press Enter to test SIGTERM. '
ps -p "$launcher_pid" -o args=
kill -TERM "$launcher_pid"
wait "$launcher_pid"; echo "signal exit=$?"
sha256sum -c "$scratch/before.sha256"

PYTHONPATH="$repo/src" "$repo/.venv/bin/python" -m unittest discover -s tests -v
"$repo/.venv/bin/python" db/verify_databases.py
```

For each normal launch, observe the actual GUI before closing it and confirm exit 0. Expect exit 3 and a display message without a graphical session, exit 1 and a useful message for each missing prerequisite, and exit 143 from Bash after SIGTERM. The PID before SIGTERM should be running Python. Both database hashes and both regression commands should pass.


## Discovery Metadata read-only and edit modes (2026-12-26)

- Implemented the design in the existing Blueprint Library metadata tab. Eight fields render in disabled text boxes by default; technology, platform, and keyword values are comma-delimited. Edit exposes the existing category and lookup controls plus the free-text fields.
- Category, text, and lookup association edits stay in GUI state until Save calls the existing metadata repository update. Save refreshes the saved presentation; Cancel discards changes. Navigating away destroys the edit session without a prompt or database write. No schema, CLI, or blueprint package changes were made for this feature.
- Verification on Windows with the checkout `.venv` and `PYTHONPATH=src`: `.\.venv\Scripts\python.exe -m unittest discover -s tests -v` passed all 31 tests (exit 0). `.\.venv\Scripts\python.exe tests/native_gui.py` passed (exit 0), exercising read-only values, lookup lists hidden in read-only mode, staged changes, Save, Cancel, navigation discard and reopen. The follow-up layout check also verified the Edit button stays within the metadata tab at 1130?740 and 860?585, with all eight fields fitting at 1130?740. Removed the top Navigate/Exit menu and added Exit to the sidebar; the native check confirms there is no attached menu and the Exit button is present. Native Tk/Tcl/SQLite versions are those in the local checkout environment; Linux GUI verification remains unavailable on this Windows host.
