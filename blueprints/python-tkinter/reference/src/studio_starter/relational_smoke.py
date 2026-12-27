"""Drive the optional page through real Tk controls on a disposable profile."""

from __future__ import annotations

import csv
from tkinter import ttk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .app import Desktop


def smoke_relationships(app: Desktop) -> None:
    """Exercise the picker, both tables, archive controls and the CSV export action."""
    root = app.root
    app.shell.buttons["Relationships"].invoke()
    page = app.relationship_page
    root.update()
    collections = page.collections
    for name in ("Zulu", "Alpha"):
        dialog = collections.open_form()
        dialog.save_button.invoke()
        assert dialog.errors["name"].get()
        dialog.controls["name"].insert(0, name)
        dialog.save_button.invoke()
        assert not dialog.winfo_exists()
    zulu, alpha = page.store.entries("collections")
    collections.table.tree.tk.call(collections.table.tree.heading("name", "command"))
    assert collections.table.visible_keys == (str(alpha.id), str(zulu.id))

    page.tabs.select(page.items)
    root.update()
    items = page.items
    for name, parent in (("Example C", 1), ("Example A", 0), ("Exclude B", 0)):
        dialog = items.open_form()
        picker = dialog.controls["collection"]
        assert isinstance(picker, ttk.Combobox) and picker.instate(["readonly"])
        dialog.controls["name"].insert(0, name)
        dialog.save_button.invoke()
        assert dialog.errors["collection"].get() and picker.instate(["invalid"])
        picker.current(parent)
        dialog.save_button.invoke()
        assert not dialog.winfo_exists()
    first, second, third = page.store.entries("items")
    assert (first.collection_id, second.collection_id, third.collection_id) == (zulu.id, alpha.id, alpha.id)

    editor = items.edit_selected()
    assert editor.controls["collection"].current() == 0
    editor.controls["collection"].current(1)
    editor.save_button.invoke()
    assert page.store.entries("items")[-1].collection_id == zulu.id

    items.table.query.set("example")
    tree = items.table.tree
    sort_name = tree.heading("name", "command")
    tree.tk.call(sort_name)
    assert items.table.visible_keys == (str(second.id), str(first.id))
    tree.tk.call(sort_name)
    assert items.table.visible_keys == (str(first.id), str(second.id))
    output = page.store.file.parent / "visible-items.csv"
    assert items.export_visible(output) == 2
    with output.open(encoding="utf-8", newline="") as stream:
        assert list(csv.reader(stream)) == [["Name", "Collection"], ["Example C", "Zulu"], ["Example A", "Alpha"]]

    tree.selection_set(str(first.id))
    root.update()
    items.archive.invoke()
    root.grab_current().confirm_button.invoke()
    assert items.table.visible_keys == (str(second.id),)
    items.archived.set(True)
    items.reload()
    assert items.table.visible_keys == (str(first.id),)
    tree.selection_set(str(first.id))
    root.update()
    assert items.edit.instate(["disabled"]) and items.archive.cget("text") == "Restore"
    items.archive.invoke()
    root.grab_current().confirm_button.invoke()
    assert not items.table.visible_keys
    assert len(page.store.entries("items")) == 3
