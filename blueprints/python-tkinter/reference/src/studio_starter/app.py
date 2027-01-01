"""Independent desktop entry point and Tk-owned controller for local records."""

from __future__ import annotations

import argparse
from contextlib import contextmanager
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import platform
import sqlite3
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from collections.abc import Iterator, Mapping

from . import config
from .desktop import (
    LG, MD, SM, XS, Column, ConfirmationDialog, DataTable, Field,
    FormDialog, Row, Shell, Theme, Toolbar, card, heading, labeled_input,
)
from .native_check import smoke
from .store import DataError, Record, Store, record_field_errors, timestamp


def data_root() -> Path:
    """Select a writable generated-app directory outside its source or executable tree."""
    if os.name == "nt":
        return Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / config.IDENTIFIER
    configured = Path(os.environ.get("XDG_DATA_HOME", ""))
    return (configured if configured.is_absolute() else Path.home() / ".local" / "share") / config.IDENTIFIER


class _Formatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return json.dumps({"at": timestamp(), "level": record.levelname, "event": record.getMessage()}, ensure_ascii=False)


@contextmanager
def diagnostics(directory: Path) -> Iterator[logging.Logger]:
    """Write structured events with a 256 KiB limit and two archived generations."""
    logger = logging.Logger(config.IDENTIFIER, logging.INFO)
    handler = RotatingFileHandler(directory / "events.log", maxBytes=262_144, backupCount=2, encoding="utf-8")
    handler.setFormatter(_Formatter())
    logger.addHandler(handler)
    try:
        yield logger
    finally:
        handler.close()


class Desktop:
    """Supply the sample pages, fields and record actions to the shared widgets."""

    def __init__(self, root: tk.Tk, store: Store, logger: logging.Logger) -> None:
        self.root = root
        self.store = store
        self.logger = logger
        root.geometry("1024x640")
        root.minsize(820, 530)
        root.report_callback_exception = self._exception
        self.theme = Theme(root, store.theme())
        pages = {
            "Home": self.home, "Data": self.data, "Settings": self.settings,
            "Diagnostics": self.logs, "About": self.about,
        }
        self.shell = Shell(root, config.NAME, {**pages, "Relationships": self.relationships}
                           if config.INCLUDE_RELATIONAL else pages)
        self.shell.open("Home")
        root.bind("<Control-f>", self.focus_search)
        root.bind("<Control-n>", self.new_from_shortcut)

    def relationships(self) -> None:
        """Load the optional example only when its page is opened."""
        from .relational import Relationships

        self.relationship_page = Relationships(self.shell, self.theme, self.store.file.parent)
        self.relationship_page.open()

    def _exception(self, kind: type[BaseException], error: BaseException, _trace: object) -> None:
        self.logger.error("Desktop action failed (%s)", kind.__name__)
        summary = (str(error) if isinstance(error, DataError)
                   else "The selected action could not complete. Check local permissions and Diagnostics.")
        self.shell.status.set(summary)
        messagebox.showerror(config.NAME, summary, parent=self.root)

    def home(self) -> None:
        """Show a live record count and a link to the library."""
        content = self.shell.content
        heading(content, "Home", config.DESCRIPTION)
        summary = card(content, "Records in library", value=str(len(self.store.entries())))
        summary.pack(fill="x", pady=(0, MD))
        library = card(content, "Record library", detail="Create records, review notes, and exchange JSON files.")
        library.pack(fill="x")
        actions = Toolbar(library, style="Toolbar.TFrame")
        actions.pack(anchor="w", pady=(MD, 0))
        actions.add("Open data library", lambda: self.shell.open("Data"), primary=True)

    def data(self) -> None:
        """Present the searchable record table, notes and library actions."""
        content = self.shell.content
        heading(content, "Data", "Find and manage records in your local library.")
        toolbar = Toolbar(content)
        toolbar.pack(fill="x", pady=(0, MD))
        self.new_button = toolbar.add("New record", self.new_record, primary=True)
        self.edit_button = toolbar.add("Edit", self.edit_record)
        self.delete_button = toolbar.add("Delete", self.delete_record)
        toolbar.add("Import JSON…", self.import_file)
        toolbar.add("Export JSON…", self.export_file)

        body = ttk.Panedwindow(content, orient="horizontal")
        body.pack(expand=True, fill="both")
        self.table = DataTable(
            body, (Column("title", "Title", 155), Column("modified", "Updated (UTC)", 155)),
            search_label="Search", empty=("No records yet", "Create a record or import a JSON file to begin."),
            empty_action=("New record", self.new_record), on_select=self.show_record, on_open=self.edit_record,
        )
        detail = card(body, "Record notes")
        frame, self.detail = self.theme.text(detail, name="record_notes")
        frame.pack(fill="both", expand=True, pady=(SM, 0))
        body.add(self.table, weight=3)
        body.add(detail, weight=2)
        self.table.tree.bind("<Delete>", lambda _: self.delete_record())
        self.reload()

    def focus_search(self, _event: tk.Event) -> str:
        """Open the record page if needed and focus its filter."""
        if self.shell.page != "Data":
            self.shell.open("Data")
        self.table.search.focus_set()
        self.table.search.selection_range(0, "end")
        return "break"

    def new_from_shortcut(self, _event: tk.Event) -> str:
        """Open the same New record dialog from any sample page."""
        if self.shell.page != "Data":
            self.shell.open("Data")
        self.new_record()
        return "break"

    def show_record(self, selected: str | None) -> None:
        """Reflect the selection in the notes pane and availability of record actions."""
        record = self.records.get(selected) if selected is not None else None
        state = ["!disabled" if record else "disabled"]
        self.edit_button.state(state)
        self.delete_button.state(state)
        self.detail.configure(state="normal")
        self.detail.delete("1.0", "end")
        self.detail.insert("1.0", f"{record.title}\n\n{record.notes or 'No notes added.'}"
                           if record else "Select a record to view its notes.")
        self.detail.configure(state="disabled")

    def reload(self, selected: str | None = None) -> None:
        """Reload the library snapshot and update notes even if the selected ID is unchanged."""
        self.records = {record.id: record for record in self.store.entries()}
        self.table.set_rows(
            (Row(record.id, (record.title, record.updated_at[:19].replace("T", " ")), record.notes)
             for record in self.records.values()), selected,
        )
        self.show_record(self.table.selection)

    def _record_form(self, record: Record | None = None) -> FormDialog:
        def validate(values: Mapping[str, str]) -> Mapping[str, str]:
            return record_field_errors(values["title"], values["notes"])

        def save(values: Mapping[str, str]) -> str | None:
            try:
                if record is None:
                    saved = self.store.create(values["title"], values["notes"])
                else:
                    saved = self.store.edit(record.id, values["title"], values["notes"])
            except DataError as exc:
                self.logger.warning("Record save failed")
                return str(exc)
            self.logger.info("Created one record" if record is None else "Edited one record")
            self.reload(saved.id)
            feedback = "Record saved" if record is None else "Record updated"
            if self.table.selection != saved.id:
                feedback += ". Clear the search to see it."
            self.shell.status.set(feedback)
            return None

        return FormDialog(
            self.root, self.theme, "Edit record" if record else "New record",
            (Field("title", "Title", "Use up to 200 characters.", required=True),
             Field("notes", "Notes", "Optional. Use up to 10,000 characters.", multiline=True)),
            {"title": record.title, "notes": record.notes} if record else {},
            validate=validate, submit=save,
        )

    def new_record(self) -> FormDialog:
        """Open a blank record form."""
        return self._record_form()

    def edit_record(self) -> FormDialog | None:
        """Open a form for the selected record, if one is visible."""
        selected = self.table.selection
        return self._record_form(self.records[selected]) if selected else None

    def delete_record(self) -> ConfirmationDialog | None:
        """Ask for confirmation before removing the selected record."""
        selected = self.table.selection
        if selected is None:
            return None

        def remove() -> None:
            self.store.remove(selected)
            self.logger.info("Deleted one record")
            self.shell.status.set("Record deleted")
            self.reload()
            self.table.search.focus_set()

        return ConfirmationDialog(
            self.root, "Delete record", "Permanently delete the selected record?", "Delete", remove, destructive=True,
        )

    def import_file(self) -> None:
        """Choose and import a JSON transaction using the data layer's duplicate policy."""
        source = filedialog.askopenfilename(parent=self.root, filetypes=[("Record export", "*.json")])
        if source:
            count = self.store.import_records(Path(source))
            self.logger.info("Imported %d records", count)
            self.shell.status.set(f"Imported {count} records")
            self.reload()

    def export_file(self) -> None:
        """Choose a new JSON export path."""
        target = filedialog.asksaveasfilename(parent=self.root, defaultextension=".json", initialfile="records.json")
        if target:
            count = self.store.export_records(Path(target))
            self.logger.info("Exported %d records", count)
            self.shell.status.set(f"Exported {count} records")

    def settings(self) -> None:
        """Demonstrate a settings page built from titled cards and labeled controls."""
        content = self.shell.content
        heading(content, "Settings", "Choose how this app looks and see where it stores your data.")
        palettes = self.theme.palettes.tokens
        if len(palettes) > 1:
            appearance = card(content, "Appearance")
            appearance.pack(fill="x", pady=(0, MD))
            self.theme_choices = {f"{tokens['name']} ({key})": key for key, tokens in palettes.items()}
            selected = next(label for label, key in self.theme_choices.items() if key == self.theme.selected)
            self.theme_value = tk.StringVar(self.root, value=selected)
            controls = ttk.Frame(appearance, style="Toolbar.TFrame")
            controls.pack(anchor="w", pady=(SM, XS))
            selector = ttk.Combobox(controls, name="display_theme", textvariable=self.theme_value,
                                    values=list(self.theme_choices), state="readonly", width=45)
            label = labeled_input(controls, "Color palette", selector)
            label.configure(style="Panel.TLabel")
            label.pack(side="left", padx=(0, SM))
            selector.pack(side="left")
            buttons = Toolbar(controls, style="Toolbar.TFrame")
            buttons.pack(side="left", padx=(SM, 0))
            self.apply_button = buttons.add("Apply palette", self.apply_theme, primary=True)
        card(content, "Data folder", detail=str(self.store.file.parent)).pack(fill="x")

    def apply_theme(self) -> None:
        """Save the theme preference, apply it and report success."""
        selected = self.theme_choices[self.theme_value.get()]
        self.store.set_theme(selected)
        self.theme.apply(selected)
        self.logger.info("Display preference updated")
        self.shell.status.set("Palette saved")

    def logs(self) -> None:
        """Show structured local events and the versions of the runtime tools."""
        content = self.shell.content
        info = f"Python {platform.python_version()}  ·  Tcl/Tk {self.root.tk.call('info', 'patchlevel')}  ·  SQLite {sqlite3.sqlite_version}"
        heading(content, "Diagnostics", info)
        toolbar = Toolbar(content)
        toolbar.pack(fill="x", pady=(0, SM))
        toolbar.add("Refresh events", lambda: self.shell.open("Diagnostics"))
        frame, area = self.theme.text(content, name="application_events")
        frame.pack(fill="both", expand=True)
        log = self.store.file.parent / "events.log"
        with log.open("rb") as stream:
            stream.seek(max(0, log.stat().st_size - 32_768))
            events = stream.read(32_768).decode("utf-8", errors="replace")
        area.insert("1.0", events or "No events recorded yet.")
        area.configure(state="disabled")

    def about(self) -> None:
        """Display the generated project's metadata and documentation location."""
        content = self.shell.content
        heading(content, "About", config.DESCRIPTION)
        card(content, f"{config.NAME} {config.VERSION}", detail=f"Author: {config.AUTHOR}\nLicense: {config.LICENSE}").pack(fill="x")
        ttk.Label(content, text="See README.md for launch, testing and packaging instructions.",
                  style="Muted.TLabel", wraplength=540).pack(anchor="w", pady=(SM, 0))

def main(argv: list[str] | None = None) -> int:
    """Launch the independent application or a native smoke run using disposable data."""
    parser = argparse.ArgumentParser(description=config.DESCRIPTION)
    parser.add_argument("--data-dir", type=Path)
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--smoke-report", type=Path)
    options = parser.parse_args(argv)
    if options.smoke and options.data_dir is None:
        parser.error("--smoke requires an explicit disposable --data-dir")
    directory = options.data_dir or data_root()
    try:
        store = Store(directory, theme=config.INITIAL_THEME, demo=config.INCLUDE_DEMO)
        with diagnostics(directory) as logger:
            root = tk.Tk()
            logger.info("Application started")
            try:
                app = Desktop(root, store, logger)
                if options.smoke:
                    smoke(app, options.smoke_report)
                else:
                    root.mainloop()
            finally:
                try:
                    root.destroy()
                except tk.TclError:
                    pass
    except (DataError, OSError, tk.TclError) as exc:
        if sys.stderr is not None:
            print(f"Startup failed: {exc}", file=sys.stderr)
        else:
            try:
                messagebox.showerror(config.NAME, f"Startup failed: {exc}")
            except tk.TclError:
                pass
        return 1
    return 0
