# Customize the desktop UI

The app runs on Python's standard library. In `src/<your package>/`, `app.py` composes the sample pages. `desktop.py` provides Tk widgets and styles. `store.py` owns the sample's SQLite and validation rules.

| To customize | Use |
|---|---|
| App name and initial theme | Set these at generation. The generated `config.py` holds the initial values. Settings saves later theme changes in the app database. |
| Navigation | Construct `Shell(root, name, pages)` with an ordered mapping of visible labels to page builders. Call `shell.open(label)` for the first page and build each page inside `shell.content`. The first nine labels receive Alt+1 through Alt+9 in order. |
| Page layout and actions | Add `heading(parent, title, subtitle)`. Use `Toolbar.add(label, callback, primary=True)` for a page's main action. Other actions use the default button style. Set `shell.status` after an action completes. |
| Dashboard or settings | Use `card(parent, title, detail=..., value=...)`. Compute summary values in the app. Add labeled inputs and an Apply button inside a settings card, and save through the app's own callback. |
| Data table | Supply `Column(key, title, width)` for each heading, then call `set_rows(...)` with `Row(key, values, search_text)` objects. Use a stable unique key per row and order displayed values to match the columns. Search is case-insensitive and uses the displayed values and optional additional text. Supply app-specific empty copy and an optional empty-state action. |
| Sorting and selection | Pass `sortable=True` to enable case-insensitive heading sort for text values and use `visible_keys` to read the filtered order. Use `on_select` for detail panes and action availability. It receives the visible row's key or `None`. `on_open` handles Enter or a double click. Pass a key to `set_rows` to select a saved item when it matches the current search. |
| Forms | Define `Field(key, label, help=..., required=True, multiline=False)` for each input. Pass initial values by key. The `required` flag adds a visible cue. Return a map of field keys to error messages from `validate(values)`, or use an empty-string key for a form-wide error. In `submit(values)`, return an actionable error message to keep the form open or return `None` after success. Keep business rules in app code shared with storage or services. |
| Confirmation | Pass the consequence, explicit action label and callback to `ConfirmationDialog`. Set `destructive=True` for irreversible actions. Cancel has initial focus and Escape closes the dialog without running the callback. |
| Pickers | Pass `Field(..., choices=(...))` for a read-only single-choice input. The shared form returns the selected visible string. Map that label to a stable ID in your page and validate that the underlying record is still available when saving. |
| Visual tokens | Apply `Theme(root, preference)` once. Adjust `PALETTES` and the spacing constants in `desktop.py` for app-wide changes. Use `Theme.text(...)` for scrollable multiline content that follows live theme changes. |

Light and Dark use the same ttk layout. In System mode, the app chooses a palette based on the native window color that Tk exposes on Windows. Desktop modes that Tk does not expose, including on X11, use the light fallback. The app reads the color at launch and when System is applied. Native menus and OS file pickers follow the platform.

## Keyboard and labels

Use Tab and Shift+Tab to move among controls, Space to invoke a focused button, and F6 to switch between navigation and the active page. For the sample, Ctrl+F focuses search and Ctrl+N creates a record. Within the table, use the arrow keys to select and Enter to edit. The sample binds Delete to confirmation. Escape clears the search while the search field has focus. In a form, Escape cancels, Ctrl+Enter saves, and Ctrl+Tab inserts a tab in a multiline field.

Keep visible text on navigation and action buttons, headings on tables, and labels beside inputs. `labeled_input` focuses its control on click. Form fields have descriptive Tk widget names for introspection or automation. Tk 8.6 does not expose a portable way to associate a separate label with an input in the platform accessibility tree. Screen reader behavior depends on the Tk build and platform, so check it on the intended host. Use validation messages and action labels alongside color cues.
