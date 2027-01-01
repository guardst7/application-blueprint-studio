"""Exercise the sample through real Tk controls on a disposable desktop profile."""

from __future__ import annotations

import json
from pathlib import Path
import platform
import sqlite3
import sys
from typing import TYPE_CHECKING

from . import config
from .store import Store

if TYPE_CHECKING:
    from .app import Desktop


def smoke(app: Desktop, report: Path | None) -> None:
    """Verify navigation, focus, filters, forms, confirmation and preferences."""
    root, shell = app.root, app.shell
    callback_errors = []

    def record_callback_error(_kind: type[BaseException], error: BaseException, _trace: object) -> None:
        callback_errors.append(error)
        print(f"Tk callback failed: {error}", file=sys.stderr)

    root.report_callback_exception = record_callback_error
    root.update()
    root.focus_force()
    assert root.winfo_ismapped()
    for label, button in shell.buttons.items():
        button.invoke()
        root.update()
        assert shell.page == label and len(shell.content.winfo_children()) > 1
        assert button.cget("style") == "Current.Nav.TButton"

    root.event_generate("<Alt-Key-2>")
    root.update()
    assert shell.page == "Data"
    root.event_generate("<F6>")
    root.update()
    assert root.focus_get() == app.new_button
    root.event_generate("<Control-f>")
    root.update()
    table = app.table
    assert root.focus_get() == table.search
    assert app.edit_button.instate(["disabled"]) and app.delete_button.instate(["disabled"])
    count = len(app.store.entries())
    if not count:
        assert table.empty_panel.winfo_ismapped() and table.empty_title.cget("text") == "No records yet"
    table.search.insert(0, "no result for this query")
    root.update()
    assert table.empty_panel.winfo_ismapped() and table.empty_title.cget("text") == "No matching results"
    table.empty_clear.invoke()
    assert not table.query.get()

    dialog = app.new_record()
    root.update()
    title, notes = dialog.controls["title"], dialog.controls["notes"]
    assert dialog.grab_current() == dialog and dialog.focus_get() == title
    dialog.save_button.invoke()
    assert dialog.errors["title"].get() and title.instate(["invalid"])
    assert len(app.store.entries()) == count
    title.insert(0, "Native smoke record")
    title.event_generate("<Tab>")
    root.update()
    assert dialog.focus_get() == notes
    notes.insert("1.0", "A searchable phrase and notes.")
    notes.event_generate("<Tab>")
    root.update()
    assert dialog.focus_get() == dialog.cancel_button
    dialog.cancel_button.event_generate("<Shift-Tab>")
    root.update()
    assert dialog.focus_get() == notes
    notes.event_generate("<Control-Return>")
    root.update()
    assert not dialog.winfo_exists()

    chosen = table.selection
    assert chosen and app.store.get(chosen).notes == "A searchable phrase and notes."
    assert app.edit_button.instate(["!disabled"]) and "Record saved" in shell.status.get()
    table.query.set("SEARCHABLE PHRASE")
    root.update()
    assert table.tree.get_children() == (chosen,) and table.selection == chosen
    assert table.count.get() == f"1 of {count + 1} shown"
    table.query.set("no result for this query")
    assert table.selection is None and app.edit_button.instate(["disabled"])
    table.clear_button.invoke()

    table.tree.focus_set()
    table.tree.event_generate("<Down>")
    root.update()
    assert table.selection == chosen
    table.tree.event_generate("<Return>")
    root.update()
    editor = root.grab_current()
    editor.controls["title"].delete(0, "end")
    editor.controls["title"].insert(0, "Native smoke updated")
    editor.save_button.invoke()
    root.update()
    assert app.store.get(chosen).title == "Native smoke updated"
    assert app.detail.get("1.0", "end-1c").startswith("Native smoke updated")
    editor = app.edit_record()
    editor.controls["title"].insert(0, "Discarded ")
    editor.cancel_button.invoke()
    root.update()
    assert app.store.get(chosen).title == "Native smoke updated"

    table.tree.event_generate("<Delete>")
    root.update()
    confirmation = root.grab_current()
    root.update()
    assert confirmation.focus_get() == confirmation.cancel_button
    confirmation.cancel_button.event_generate("<Escape>")
    root.update()
    assert not confirmation.winfo_exists()
    assert root.focus_get() == table.tree
    assert app.store.get(chosen).title == "Native smoke updated"
    confirmation = app.delete_record()
    confirmation.confirm_button.invoke()
    assert len(app.store.entries()) == count and "Record deleted" in shell.status.get()

    root.geometry("820x530")
    root.update()
    assert table.winfo_width() > 250 and app.detail.winfo_width() > 100
    palettes = app.theme.palettes
    assert app.detail.cget("background") == app.theme.palette["panel"]
    assert app.theme.style.lookup("TEntry", "bordercolor", ("focus",)) == app.theme.palette["focus"]
    assert app.theme.selected == palettes.resolve(app.store.theme())
    shell.buttons["Settings"].invoke()
    assert hasattr(app, "theme_value") == (len(palettes.tokens) > 1)
    if len(palettes.tokens) > 1:
        for label, key in app.theme_choices.items():
            app.theme_value.set(label)
            app.apply_button.invoke()
            root.update()
            assert shell.status.get() == "Palette saved"
            assert Store(app.store.file.parent, theme="system", demo=False).theme() == key
            shell.buttons["Data"].invoke()
            root.update()
            assert app.detail.cget("background").casefold() == palettes.tokens[key]["colors"]["surface"].casefold()
            shell.buttons["Settings"].invoke()
    checks = ["navigation", "keyboard and focus", "search and empty states", "form validation and CRUD",
              "confirmation and cancellation", "minimum window size", "palette selection and persistence"]
    if config.INCLUDE_RELATIONAL:
        from .relational_smoke import smoke_relationships

        smoke_relationships(app)
        checks.append("relationship picker, editing, sorting, filtering, archive, restore and visible CSV")
    else:
        assert "Relationships" not in shell.pages
        assert not (app.store.file.parent / "relationships.sqlite3").exists()
        checks.append("no optional page or database")
    assert not callback_errors, callback_errors
    result = {"status": "passed", "app": config.NAME, "platform": sys.platform,
              "python": platform.python_version(), "tk": str(root.tk.call("info", "patchlevel")),
              "sqlite": sqlite3.sqlite_version, "pages": list(shell.pages), "record_id": chosen,
              "checks": checks}
    if report:
        with report.open("x", encoding="utf-8") as stream:
            json.dump(result, stream)
    if sys.stdout is not None:
        print(json.dumps(result))
