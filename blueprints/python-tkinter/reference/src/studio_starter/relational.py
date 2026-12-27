"""Compose the shared widgets into an optional Collections and Items page."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, ttk

from .desktop import MD, SM, Column, ConfirmationDialog, DataTable, Field, FormDialog, Row, Shell, Theme, Toolbar, heading
from .relational_store import Entry, Kind, RelationalStore, export_csv, name_error
from .store import DataError


class Relationships:
    """Register a page callback and rebuild the tab contents when the shell opens it."""

    def __init__(self, shell: Shell, theme: Theme, directory: Path) -> None:
        self.shell = shell
        self.theme = theme
        self.store = RelationalStore(directory)

    def open(self) -> None:
        """Show both related tables using the shell's current workspace."""
        content = self.shell.content
        heading(content, "Relationships", "Group items into collections. Archive entries to hide them from active lists.")
        self.tabs = ttk.Notebook(content)
        self.tabs.pack(fill="both", expand=True)
        self.collections = EntryTable(self.tabs, self, "collections")
        self.items = EntryTable(self.tabs, self, "items")
        self.tabs.add(self.collections, text="Collections")
        self.tabs.add(self.items, text="Items")
        self.tabs.enable_traversal()
        self.tabs.bind("<<NotebookTabChanged>>", self._refresh_tab)

    def _refresh_tab(self, _event: tk.Event) -> None:
        active = self.items if self.tabs.select() == str(self.items) else self.collections
        active.reload()


class EntryTable(ttk.Frame):
    """Show one record type with a shared form, table, and archive controls."""

    def __init__(self, parent: ttk.Notebook, page: Relationships, kind: Kind) -> None:
        super().__init__(parent, padding=MD)
        self.page = page
        self.kind = kind
        self.label = "item" if kind == "items" else "collection"
        self.archived = tk.BooleanVar(self, value=False)

        toolbar = Toolbar(self)
        toolbar.pack(fill="x", pady=(0, SM))
        toolbar.add(f"New {self.label}", self.open_form, primary=True)
        self.edit = toolbar.add("Edit", self.edit_selected)
        self.archive = toolbar.add("Archive", self.change_archive)
        toolbar.add("Export shown CSV…", self.choose_export)
        ttk.Checkbutton(self, text="Show archived only", variable=self.archived, command=self.reload).pack(
            anchor="w", pady=(0, SM))

        columns = [Column("name", "Name", 200)]
        if kind == "items":
            columns.append(Column("collection", "Collection", 180))
        self.headers = tuple(column.title for column in columns)
        self.table = DataTable(
            self, columns, search_label="Search", empty=(f"No {kind} to show", "Use the toolbar to add an entry."),
            on_select=self._selection_changed, on_open=self.edit_selected, sortable=True,
        )
        self.table.pack(fill="both", expand=True)
        self.reload()

    def reload(self, selected: str | None = None) -> None:
        """Refresh the active or archived list and preserve visible selection."""
        archived = self.archived.get()
        self.entries = {str(entry.id): entry for entry in self.page.store.entries(self.kind, archived=archived)}
        self.archive.configure(text="Restore" if archived else "Archive")
        self.table.set_rows((Row(key, self._cells(entry)) for key, entry in self.entries.items()), selected)
        self._selection_changed(self.table.selection)

    def _cells(self, entry: Entry) -> tuple[str, ...]:
        return (entry.name, entry.collection_name) if self.kind == "items" else (entry.name,)

    def _selection_changed(self, key: str | None) -> None:
        self.edit.state(["!disabled" if key and not self.archived.get() else "disabled"])
        self.archive.state(["!disabled" if key else "disabled"])

    def edit_selected(self) -> FormDialog | None:
        """Open the selected active entry in the shared form."""
        key = self.table.selection
        if key and not self.archived.get():
            return self.open_form(self.entries[key])
        return None

    def open_form(self, entry: Entry | None = None) -> FormDialog | None:
        """Edit a name and, for an item, select a collection by its stable database ID."""
        fields = [Field("name", "Name", "Use up to 200 characters.", required=True)]
        values = {"name": entry.name} if entry else {}
        choices: dict[str, int] = {}
        if self.kind == "items":
            collections = self.page.store.entries("collections")
            choices = {f"{parent.name} (#{parent.id})": parent.id
                       for parent in sorted(collections, key=lambda parent: (parent.name.casefold(), parent.id))}
            if not choices:
                self.page.shell.status.set("Create or restore a collection before adding items.")
                return None
            fields.append(Field("collection", "Collection", required=True, choices=tuple(choices)))
            if entry:
                values["collection"] = next((label for label, key in choices.items() if key == entry.collection_id), "")

        def validate(data: Mapping[str, str]) -> dict[str, str]:
            errors = {}
            if error := name_error(data["name"]):
                errors["name"] = error
            if self.kind == "items" and data["collection"] not in choices:
                errors["collection"] = "Choose a collection."
            return errors

        def save(data: Mapping[str, str]) -> str | None:
            try:
                key = self.page.store.save(self.kind, data["name"], identifier=entry.id if entry else None,
                                           collection_id=choices.get(data.get("collection", "")))
            except DataError as exc:
                return str(exc)
            self.archived.set(False)
            self.reload(str(key))
            self.page.shell.status.set(
                "Saved" if self.table.selection == str(key) else "Saved. Clear the search to see the entry."
            )
            return None

        action = "Edit" if entry else "New"
        return FormDialog(self.page.shell.root, self.page.theme, f"{action} {self.label}", fields, values,
                          validate=validate, submit=save)

    def change_archive(self) -> ConfirmationDialog | None:
        """Confirm archive or restore, preserving the entry and its relationships."""
        key = self.table.selection
        if key is None:
            return None
        entry = self.entries[key]
        archived = not entry.archived
        action = "Archive" if archived else "Restore"

        def apply() -> None:
            try:
                self.page.store.set_archived(self.kind, entry.id, archived)
            except DataError as exc:
                self.page.shell.status.set(str(exc))
                return
            self.reload()
            self.page.shell.status.set("Entry archived" if archived else "Entry restored")

        return ConfirmationDialog(self.page.shell.root, f"{action} {self.label}",
                                  f"{action} {entry.name}?", action, apply)

    def choose_export(self) -> None:
        """Choose a new CSV path and publish the currently displayed rows."""
        target = filedialog.asksaveasfilename(parent=self.page.shell.root, defaultextension=".csv",
                                              filetypes=[("CSV files", "*.csv")], initialfile=f"{self.kind}.csv")
        if target:
            count = self.export_visible(Path(target))
            self.page.shell.status.set(f"Exported {count} rows")

    def export_visible(self, target: Path) -> int:
        """Export the current selection of rows in table order, including a header."""
        return export_csv(target, self.headers, (self._cells(self.entries[key]) for key in self.table.visible_keys))
