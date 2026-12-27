# Feature Design: Discovery Metadata Read-Only and Edit Modes

## 1. Objective

Change only the Discovery Metadata section of Application Blueprint Studio to use a conventional two-mode CRUD interaction. The normal presentation is read-only. The owner enters editing explicitly and must explicitly save changes.

## 2. Scope

This is a GUI presentation and interaction change to the existing Discovery Metadata section. Reuse the current metadata model, database operations, normalized lookup catalogs, and existing editing/selection controls.

Do not change the database schema, metadata fields, CLI, blueprint package format, discovery/search behavior, or unrelated screens.

## 3. Metadata fields

The screen continues to display the existing eight fields:

| Field | Read-only presentation | Edit control |
|---|---|---|
| Name | Read-only text box | Editable text input |
| Category | Read-only text box showing category name | Existing database-backed dropdown |
| Technologies | Read-only text box with comma-delimited names | Existing searchable available/assigned selection control |
| Platforms | Read-only text box with comma-delimited names | Existing searchable available/assigned selection control |
| Keywords / Tags | Read-only text box with comma-delimited names | Existing searchable available/assigned selection control |
| Description | Read-only text box | Editable text area |
| Generation Instructions | Read-only text box | Editable text area |
| Prerequisites / Requirements | Read-only text box | Editable text area |

## 4. Default mode: Read-only

When a blueprint's Discovery Metadata is displayed, show all eight fields as read-only text boxes.

For fields with multiple associated values (technologies, platforms, and keywords), render the names as a comma-delimited list in the read-only text box.

Do not show selection widgets or editable inputs in this mode. Provide one clearly labelled **Edit** button.

## 5. Edit mode

When the owner clicks **Edit**, replace the read-only presentation with the editing interface.

- Use the existing database-backed controls for category, technologies, platforms, and keywords.
- Use ordinary editable text inputs or text areas for the four free-text fields.
- Provide **Save** and **Cancel** buttons.

The editing interface should be straightforward and self-explanatory. Avoid unrelated controls or additional workflow.

## 6. Save, Cancel, and navigation behavior

- **Save:** Persist the current edits using the existing metadata persistence path. Only clicking Save commits changes. After a successful save, return to read-only mode and display the saved values.
- **Cancel:** Discard all edits made in the current editing session and return to read-only mode, displaying the previously saved values.
- **Navigate away:** If the owner leaves the Discovery Metadata screen while editing, discard the unsaved edits. Do not save automatically and do not add a confirmation dialog. Returning to the screen displays the values currently stored in the database.
- Do not autosave or persist partial edits before Save is clicked.

## 7. Data and implementation constraints

- The existing database remains the source of persisted metadata.
- Preserve the existing normalized category, technology, platform, and keyword catalogs and their blueprint associations.
- Reuse the existing metadata repository/services and current selection controls; do not duplicate persistence logic.
- Keep edits in the GUI's editing state until Save is explicitly invoked.
- Ensure Cancel and navigation away restore the persisted values rather than retaining unsaved widget contents.

## 8. Implementation plan

1. Inspect the current Discovery Metadata screen and identify its display widgets, editing controls, and persistence calls.
2. Introduce a clear read-only/edit mode state for this section.
3. Implement the read-only presentation for all eight fields, including comma-delimited multi-value display.
4. Add the Edit action to enter edit mode and reuse the existing editable controls.
5. Add Save and Cancel actions with the behavior defined above.
6. Ensure navigation away while editing discards the pending edits without saving or prompting.
7. Run the existing test suite and focused Windows GUI verification.

## 9. Acceptance criteria

- Opening Discovery Metadata shows only the read-only view and an Edit button.
- All eight metadata fields are visible in the read-only view.
- Technologies, platforms, and keywords appear as comma-delimited values in read-only text boxes.
- Clicking Edit exposes the appropriate editable controls and Save and Cancel buttons.
- Clicking Save persists all current changes and returns to read-only mode.
- Clicking Cancel persists nothing and returns to the previously saved values.
- Navigating away during editing persists nothing and shows the stored values when the screen is revisited.
- No automatic save, confirmation dialog, or unrelated workflow is introduced.
- Existing metadata, lookup catalogs, associations, CLI behavior, and blueprint functionality remain unchanged.
