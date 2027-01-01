# Mobile PWA 1.0.0 verification

The checkout’s normal Windows launcher selects `db/`. Both packages were imported there via the ABS CLI on `main` from `acbc8b7`. No branch, commit, or remote operation was performed.

| Installed blueprint | Entries | ABS package digest |
|---|---:|---|
| [PWA – Basic Mobile 1.0.0](../../blueprints/pwa-mobile-basic-1.0.0.zip) | 42 | `20a581932c12b7e85649118710b2d306970d61f95cb81bac99ff4f8492b221ed` |
| [PWA – Interactive Mobile 1.0.0](../../blueprints/pwa-mobile-interactive-1.0.0.zip) | 44 | `2a60fdd86aabae88a9494e165d7ebb72d87f9bc269d1f00571eeb86536f9b3a4` |

## Completed checks

| Area | Evidence |
|---|---|
| Package and library | Separate source builds matched byte for byte. The live imports, stored metadata, default plans and exports matched the packaged snapshots. Both live databases passed integrity checks. All preexisting library rows and 11 installed versions matched the pre-import backup. The application database remained byte-identical. [Live library output](live-library.json) |
| Native ABS discovery | New Project presented each blueprint and selected 1.0.0. It planned each project against the exact sealed digest. [Wizard output](native-wizard.json) |
| Generation | ABS generated both starters with zero, one, and multiple palettes from the final live library snapshot. Node.js 24.20.0 ran each generated project's tests successfully. The unchanged Interactive Workspace also generated and its 1.1.0 archive rebuilt byte for byte. [Generation output](generation.json) |
| Windows launchers | Both batch launchers served HTML, manifest, and service-worker bytes at a nested URL while invoked from outside the project directory. The shell launchers passed equivalent checks in Git Bash on Windows with MSYS path conversion disabled for the URL mount argument. [Launcher output](launch-results.json) |
| Basic functionality | Created, read, edited, searched, filtered, deleted, reloaded, exported and restored a record. The UI rejected a blank title and a malformed backup. Settings and the changed preference persisted. |
| Interactive functionality | Switched both tools, used a slider from the keyboard, changed selectors and toggles, verified text output and SVG cell counts, saved and restored snapshots, reloaded, and rejected an invalid session import before restoring a valid one. |
| Responsive layout and visual comparison | Inspected rendered phone, tablet, and desktop screenshots. At 320 × 640, 390 × 844, 844 × 390, 768 × 1024, and 1440 × 900, the browser detected no horizontal overflow or horizontally clipped buttons. The record editor was exercised at 320 px. The Basic starter used its bottom utility navigation and centered page stack. The Interactive starter showed grouped mobile tool navigation and a stage with direct tool buttons and a side panel on desktop. Interactive Workspace displayed separate workspace and inspector panels. [Basic phone](mobile-basic-390.png), [Basic desktop](mobile-basic-1440.png), [Interactive phone](mobile-interactive-390.png), [Interactive desktop](mobile-interactive-1440.png), [Workspace desktop](mobile-workspace-1440.png) |
| Reference review | Rendered Say-It-Here, Take-My-Meds, and Chord Room at 390 × 844 and 1440 × 900, and compared their source layouts and interaction models separately. All three reference repositories remained at the initial Git revisions and status. Chord Room already had a modified `HANDOFF.md`. [Design notes](../../../docs/blueprint-development/MOBILE-PWA-DESIGN.md) |
| Palettes | Actual rendered text, backgrounds, cards, buttons, active navigation, dialog surface, input surface, status surface, and chart markings were checked. The picker appeared only for multiple palettes. The designated default, saved dark choice, and recovery from an unavailable choice were checked with the unrelated preference preserved. |
| Browser PWA | Windows Brave and Chrome checked manifest names, processed IDs, installability, relative resources, worker scopes, root/repository/nested paths and the absence of unexpected app errors. A complete changed release waited in Basic Mobile until confirmation, retained its effective manifest ID, and removed its obsolete cache while Interactive Mobile retained its cache. Both reopened with the server stopped, using their saved data and palettes. [Brave checks](brave-browser.json), [Chrome checks](chrome-browser.json) |
| ABS regression | All 40 unittest checks passed. The database seed checks, native ABS GUI and native palette workflow passed. The existing nine-project Tkinter, Web and Workspace palette matrix passed on rerun. [Regression matrix](existing-palette-regression.json) |
| Windows file access | Repeated project generation produced identical source files. The normal Windows account verified file read/write access and staged the change set in a disposable Git index and object store. [Access report](windows-access.json) |

## Native Windows installation and relaunch

**PASS** on Windows 26H2 build 26300 and Brave 159.1.101.68. The test used the existing multi-palette projects from the final library snapshot, with their original Basic and Interactive deployment mounts on one loopback origin. Brave’s address bar offered each app by name. Both were installed through Brave’s native confirmation dialog, with separate user confirmations, in one dedicated test browser profile. Brave removed each original app tab when opening it in its dedicated window.

| Installed app | Windows identity | Data and palette verified after online and offline shortcut launches |
|---|---|---|
| Pocket Records | `ajcalpbnepjidinokpdljpkemcajdnhi` | The saved **Native shortcut record** opened with its notes. Forest Mint Dark remained applied. [Offline standalone window](native-pocket-records-offline.jpg) |
| Shape Lab | `bijnpafiofnckigempfkfphonleefiba` | History restored the 4 × 5 area-grid snapshot and reproduced **20 square units**. Warm Coral Light remained applied. [Offline standalone window](native-shape-lab-offline.jpg) |

- **Online and cold offline launches.** Closed both installed windows and verified zero app documents before each shortcut launch. Executed the two Brave-created Start Menu links and observed new standalone documents with the expected manifest IDs, window names, and distinct icons. For the offline run, the loopback listener was closed before launch and direct HTTP returned `ECONNREFUSED`. Both fresh documents were controlled by their own cached service workers. [Online shortcuts](native-shortcuts-online.json), [online app state](native-relaunch.json), [offline shortcuts](native-shortcuts-offline.json), [offline app state](native-offline.json)
- **Update and isolation.** Published a Basic-only test release from the disposable server’s in-memory file map. The new HTML carried a verification marker. Pocket Records showed its existing review dialog, activated the waiting worker after Apply, and reloaded in the same installed window with its saved record, palette, manifest ID, and shortcut identity. Its prior cache was removed. Shape Lab retained its existing document, app ID, data, palette, and cache through the update. Its unchanged Windows shortcut and icon also launched it offline afterward. The two worker scopes remained distinct. [Pre-update state](native-relaunch.json), [post-update state](native-post-update.json)
- **Diagnostics.** On initial conversion to standalone, the already-open documents showed Ready offline with active registrations and populated caches. They became controlled on navigation at the first shortcut relaunch. The first update observer timed out while Pocket Records was in the background. Bringing its native window to the foreground let the confirmed update complete, and the updated HTML and cache were verified before the offline run. The ZIPs, installed ABS snapshots, and generated project files were outside the test release changes. [Initial standalone state](native-seed.json)

## Limits and follow-up

Native Windows verification covers Brave. Chrome was exercised in the earlier browser verification. Native Linux and physical Android/iOS device runs were unavailable. Repository-style and nested deployments ran on loopback with equivalent path and scope semantics.

The first existing palette matrix run stopped at the Tkinter starter’s native Data-page assertion. The focused smoke passed against the pre-import snapshot, and a serial rerun against the final library passed all nine cases. The rerun emitted existing server socket messages during shutdown and exited successfully. [Pre-import smoke](palette-baseline.json)

## Commands

Run from the checkout with `PYTHONPATH` set to `src` for ABS and `src;tests` for the Windows native probes. The generation record gives the isolated Windows project paths. Browser reference captures use local build copies of the named reference applications. The live-library record gives the pre-import database backup path.

```text
python scripts/build_pwa_blueprint.py --blueprint pwa-mobile-basic --output PATH_TO_NEW_BASIC_ZIP
python scripts/build_pwa_blueprint.py --blueprint pwa-mobile-interactive --output PATH_TO_NEW_INTERACTIVE_ZIP
python -m application_blueprint_studio --data-dir db --json blueprint import --source ZIP --expected-digest DIGEST
python -m application_blueprint_studio --data-dir db --json database check --database blueprints
python tests/verify_mobile_pwas.py WORK --reference-repos C:/Repos
node tests/pwa_mobile_browser.mjs WORK BROWSER EVIDENCE
node tests/pwa_mobile_browser.mjs WORK BROWSER EVIDENCE --no-references --windows-install
python -m unittest discover -s tests -v
python db/verify_databases.py
python tests/native_gui.py
python tests/native_palettes.py
```
