# GUI design — Tkinter / ttk

## Principles
Practical desktop workspace, native controls and responsive/resizable layouts. No browser dependency, no decorative controls without behavior. Reuse common component styles, menus, keyboard shortcuts, accessible labels, status text, visible focus, scrollable content and sensible DPI support. English interface. Support light/dark/system preference; system detection is best effort with explicit fallback. GUI never runs SQL, long build work or blocking process waits on Tk main thread.

## Navigation
- Home: prominent New Project and Blueprint Library actions, plus recent real generation records and actionable empty states.
- Projects: generated project records backed by existing generation history; open the available output or inspect its exact result.
- New Project: prominent action that opens the multi-step wizard (below), not a duplicate sidebar destination.
- Color Palette Library imports an individual palette folder, searches metadata and colors, and previews swatches, stored images and documentation. Update replaces the selected package under its existing ID. Remove deletes it after confirmation. New Project shows compatible palettes and swatch previews in Options, with a default chooser when multiple are selected.
- Blueprint Library: show one row per installed blueprint ID with its discovery metadata and latest version by default. Use the Version selector for older installed versions and their file inventory, export, comparison, and verification. Technical evidence stays in secondary details/CLI. Local use does not require certification or activation.
- Setup Profiles: reusable non-secret setup metadata, open/save/export/delete with confirmation.
- Generation History: filters, job details, result, diagnostic output, project location, copy exact command/provenance; show unavailable path rather than recreate.
- Settings: General preferences and a separate Administration area for database status, integrity, backup, restore, explicit initialization, migrations and runtime diagnostics.
- Help: concise workflow and recovery guidance, version, licenses and developer documentation.

In **Settings → General**, **Studio color palette** lists compatible palettes from the Color Palette Library. Selecting a palette applies it immediately and saves its library ID in Studio's application preferences. **Built-in theme** restores the System, Light or Dark preference. Studio restores the selection on startup, uses the built-in theme if the palette is unavailable, and can apply the same ID again when its package becomes available. The Studio selection and the palettes selected in New Project are independent.

Studio palettes use sRGB and require readable `background`, `surface` and `text` colors. The desktop uses optional roles such as `primary`, `onPrimary`, `primaryHover`, `selection`, `textMuted` and `border` where applicable, with readable fallbacks. The Color Palette Library continues to manage packages for generated projects regardless of their eligibility for Studio.

At first launch, the application lifecycle initializes both databases only after establishing a fresh data directory. A durable initialization marker permits safe continuation after an interrupted setup. Established data directories with a missing database open recovery and never receive a silent replacement. Startup work runs asynchronously while the window displays a short progress state.

## Wizard
| Step | Data/actions |
|---|---|
| 1 Blueprint | Select a blueprint and one of its installed versions. Choosing a blueprint defaults to the highest numeric version. |
| 2 Project | Name, slug, compatible language identifier, author, description, version, SPDX license choice, existing approved repository parent; validate as typed. |
| 3 Platform / features | Target platforms from manifest, schema-driven controls for options; show dependency and constraints; mandatory features displayed as fixed. |
| 4 Review | Destination with **Copy path**, project and blueprint summaries, resolved options and palettes, and readable check preflight. **Technical details** contains the pinned digest, planned files, check commands, exact plan JSON and **Copy CLI command**. |
| 5 Generate | Explicit authorization; async progress and cancel until publication; show current operation and stable error, optional redacted log. |
| 6 Result | Summarize publication and show the project actions. When a generation check needs attention, show each result, its reason and captured output. Offer **Publish with warnings**, **Cancel generation** or **Decide later**. |

Both GUI and CLI use the same schema/default rules, plan and services. No per-blueprint hardcoded controls: generic supported JSON Schema subset maps string/text, enum/select, boolean/checkbox, integer/number numeric input, arrays of enum/multi-select, nested object/group (specification). Unsupported forms may use validated JSON editor only if documented; never quietly ignore constraints.

In a fresh New Project draft, the project name suggests a folder slug and Python identifier. For example, `My Recipe App` suggests `my-recipe-app` and `my_recipe_app`. Each field follows the name until you edit that field. A new draft also starts with the saved repository parent and author, which you can edit. Successful generation from the wizard saves both values for the next draft, including after a restart. A loaded setup or profile supplies its own values. Use **New Project** on the successful result screen to start another draft.

The result shows the reviewed project name, author and description, the destination, the verification outcome and elapsed generation time. Timing covers the generator call, including checks and publication. **Blueprint used** displays the pinned version's sealed category, technologies and prerequisites. When a package omits discovery fields, the sealed manifest supplies its display name, category and declared tool requirements where available. Editable library discovery data can change independently of the version used.

Use **Open project folder** or **Copy path** to locate the published files. **Open README** appears when the project includes a root Markdown or text README. **Done** returns to Projects. The collapsed **Technical details** section provides the exact result JSON, the command for the reviewed setup and the blueprint metadata. If publication requires recovery, the screen shows the planned path and any retained work folder for inspection.

**Review plan** shows the final folder, project identity, pinned blueprint version, target platforms and Git choice. The content scrolls independently of the footer. Use **Back** to change settings, **Load setup** to open another setup, or **Save setup** and **Save profile** to keep the reviewed configuration.

The check rows describe what ABS knows before generation. **Pending** means the check is planned to run after **Generate**. **Blocked** identifies an unavailable prerequisite, and **Skipped** identifies a check for another host. When checks finish, the result screen shows their outcomes and offers **View output** for captured diagnostics. A staged project awaiting a decision also appears in Projects and Generation History. Open its job to publish or cancel after leaving the wizard or restarting ABS. Published projects with accepted checks display **Generated with warnings** and keep the original outcomes in history.

## Library workflows

Blueprint Library opens with **Discovery metadata** selected and shows the selected blueprint's metadata in read-only mode. **Overview and evidence** and **File inventory** follow it in that order.

Import opens directory/archive picker, shows preflight errors and summary before commit. Preview new identity/version/digest and file count; import does not execute code, certify or activate. Export chooses new path, no overwrite; optional archive. Compare shows added/deleted/modified kind/hash/mode, text diff on selected file. Verify shows exact blueprint, trusted commands and host, authorization, timeouts, platform coverage. Certification shows unmet requirements and blocks approval until all passed. Activate is distinct explicit action. Delete only inactive version; display consequence (history retains identity but cannot regenerate removed content), require backup recommendation and confirmation.

The Blueprint Library's **Discovery metadata** tab edits name and descriptive text and assigns category, technologies, platforms, and keywords using catalog-backed controls. Category is a read-only single-select dropdown. Each multi-value catalog has searchable available and assigned lists with individual assign/remove actions. **Manage catalogs** supports list/add/rename/remove for categories, technologies, platforms, and keywords; **Add keyword** creates or reuses a shared keyword and assigns it. Metadata search keeps free-text search and uses catalog-backed dropdown filters.

## Threading and recovery
One Tk main thread; worker per active task (or bounded worker queue), separate DB connections; deliver structured messages through queue and root.after; disable conflicting actions while writing, let reads operate when safe. Cancellation token, bounded child-process shutdown and no destructive cleanup of unowned directories. Main window close with active work requests orderly cancel or keeps running. On restart reconcile jobs and offer stage diagnostics. If library DB is missing/invalid, normal navigation and recovery work; no generation. Settings/history unavailable when operational store fails, but provide read-only degraded help/recovery without modifying original.
