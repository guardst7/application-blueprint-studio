# Evaluate the Tkinter desktop UI

Use this review alongside the blueprint acceptance checklist. Generate fresh projects for the default, demo and relational setups and record the exact package digest, OS, Python, and Tcl/Tk version. Run the generated headless, native GUI and standalone smoke commands from each README on every available host.

| Review | What to exercise |
|---|---|
| Shell and layout | Open Home, Data, Settings, Diagnostics and About. Verify that each heading matches the active navigation item and that related actions stay grouped. Compare layouts at startup and minimum window size. Check for clipped labels and overlapped controls, including with longer app-supplied text. |
| Themes and status | In Settings apply Light, Dark and System, and restart to check persistence. Inspect sidebar selection, focus outlines, headings, table selection, fields, disabled actions and feedback for readability. Record the System palette actually selected and the host's Tk capabilities. |
| Empty data and search | In the default project, create a record from the empty state. With multiple records, search by title and notes, then enter a query with no results. Clear it via the button and via Escape in the search field. At minimum size, exercise both scrollbars when content overflows. Select a row using the keyboard and confirm the notes follow selection. |
| Forms and confirmation | Save a blank form, then correct the indicated field. Check the required cue, instructions, inline error, and focus. Edit a record, cancel a second edit, cancel deletion and then confirm it. Verify the status and resulting rows on each action. |
| Relationships | Create two collections with the same name and check that the picker distinguishes them by ID. Create and move items, search by collection name, sort headings in both directions, archive and restore records, and compare the CSV with the visible result order. |
| Keyboard and assistive technology | Traverse the app with Tab and Shift+Tab, use F6 and the navigation shortcuts, and use Space or Enter where supported. Check focus restoration after dialogs. If a screen reader is available, record the actual spoken labels and control roles. |
| Reuse | In a disposable generated sample, rename a navigation section, replace one table heading and change one form label or help text in `app.py`. Verify the shared presentation still applies. See `docs/UI-DESIGN.md` in the generated project for the component inputs. |

The native smoke checks live Tk behavior. Record visual observations separately from automated results, and mark any unavailable host, screen reader or display configuration as unverified.
