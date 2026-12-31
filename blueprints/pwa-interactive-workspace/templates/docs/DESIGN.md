# Developing the workspace

| File | Responsibility |
| --- | --- |
| `app/index.html` | Semantic app shell, pages, navigation and dialogs |
| `app/workspace.mjs` | Hash navigation, disclosure state, inspector, appearance and module wiring |
| `app/records.mjs` | Record validation, rendering, selection and form actions |
| `app/controls.mjs` | Native form, range feedback, tab keyboard behavior and preview |
| `app/storage.mjs`, `app/scope.mjs` | Validated JSON persistence and deployment-scoped keys |
| `app/palettes.mjs`, `app/theme.mjs`, `app/workspace.css` | Source color values, CSS role mapping and responsive components |
| `app/project.mjs`, `app/pwa.mjs` | Project metadata, installation prompt, offline state and update consent |
| `build/build.mjs`, `build/worker.mjs` | Static build, release inventory, service worker and cache cleanup |

Add a `section.page` with a unique ID inside `main`, an `h1` with `tabindex="-1"`, a hash link in the navigation and an entry in the workspace module’s context map. Wire page behavior in a small module with ordinary DOM events. Use the existing page header, toolbar, actions, card and dialog classes. Preserve native labels, focus indicators and dialog focus behavior. Tabs use arrow keys and Home/End. Let CSS wrap toolbars and grids and test at wide and narrow widths with pointer and keyboard input.

In the record form, browser constraints handle required fields and lengths. The submit handler trims the input and uses custom validity for a blank name. Render values with `textContent`. Read-only and deletion confirmation dialogs use `method="dialog"`; destructive actions require the matching return value. The form preview in Controls demonstrates reading inputs with `FormData`.

The `records` value is a JSON array of objects with string `id`, `name`, `state` and `notes`. `preferences` stores a theme ID and compact-spacing boolean. Each module gets its validated store from `openValue`. Read the current value with `read()`, create or update a list with `write(next)`, delete a record by filtering its ID and write the resulting list. Remove a whole setting with `remove()`. Persist empty record lists so first-launch data does not return after deleting the last record. Missing storage uses defaults, invalid values display a recovery message, and failed writes allow in-memory use. The examples use one page’s in-memory state and browser storage. If a future feature needs concurrent editing across tabs, add explicit conflict handling before writing.

Create new keys with the same application storage prefix, a unique suffix, a validator and a default. Preserve existing shapes or add a deliberate migration. Use CSS role variables for new components, including their hover, selected and disabled states. Add palette definitions to `palettes.mjs` and adjust role mappings in `theme.mjs` as needed. Verify foreground/background pairs after adapting a color.

Every portable file inside `app/` becomes public and is added to the offline inventory automatically. Reference those files with relative paths. Place nonpublic tooling outside `app/`. Add tests for new paths and browser behaviors using the current examples.
