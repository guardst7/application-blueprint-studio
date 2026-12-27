# Collections and Items

Open **Relationships** or press Alt+6. Create a collection in **Collections**, then open **Items** and choose **New item**. Both names are required and limited to 200 characters. The item form uses a read-only collection picker. Collection IDs distinguish duplicate names, and the item stores the selected ID as a foreign key. Edit an active item to rename it or move it to another collection.

Both tables filter live as you type. Item search matches the item or collection name. Click a column heading to sort and click it again to reverse the order. **Export shown CSV** saves the current tab's filtered rows in their displayed order at a new path. The file is UTF-8 with a header. Cells starting with a spreadsheet formula marker or a leading tab or newline receive an apostrophe prefix. The export uses the same atomic no-overwrite publication as JSON.

Archive an item to hide it from the active list. Select **Show archived only** to find and restore it. A collection can be archived after its active items are moved or archived. Restore a collection before restoring one of its items. An archived record keeps its identity and links.

The example starts empty. It creates `relationships.sqlite3` alongside the main database when you first open Relationships. Keep this file in closed-app backups if you use the example. `relational_store.py` owns the separate schema, transactions and CSV encoding. `relational.py` supplies data and actions to the shared shell, tables, forms and confirmations. The baseline Data page continues to manage its own records and JSON format.

Run `python scripts/headless_check.py` for storage, validation, foreign keys, archive rules and CSV tests. Run `python scripts/smoke_gui.py` on a desktop for the actual picker, sorting, editing, archiving and export behavior. Both use disposable data.
