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
from collections.abc import Iterator

from . import config
from .desktop import PREFERENCES, RecordDialog, scroll_text, theme
from .store import DataError, Store, timestamp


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
    """Render functional home, record, settings, diagnostics and About screens."""

    def __init__(self, root: tk.Tk, store: Store, logger: logging.Logger) -> None:
        self.root = root
        self.store = store
        self.logger = logger
        self.root.title(config.NAME)
        self.root.geometry("900x560")
        self.root.minsize(650, 410)
        self.root.report_callback_exception = self._exception
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(1, weight=1)
        self.preference = self.store.theme()
        self.palette = theme(root, self.preference)
        self.status = tk.StringVar(root, value="Ready")
        nav = ttk.Frame(root, padding=(12, 10))
        nav.grid(row=0, column=0, sticky="ew")
        self.buttons = {}
        self.pages = {"Home": self.home, "Data": self.data, "Settings": self.settings, "Diagnostics": self.logs, "About": self.about}
        menu = tk.Menu(root)
        navigate = tk.Menu(menu, tearoff=False)
        for index, (label, _) in enumerate(self.pages.items(), 1):
            action = lambda page=label: self.open(page)
            button = ttk.Button(nav, text=label, command=action)
            button.pack(side="left", padx=(0, 6))
            self.buttons[label] = button
            self.root.bind(f"<Alt-Key-{index}>", lambda _, page=label: self.open(page))
            navigate.add_command(label=label, command=action, accelerator=f"Alt+{index}")
        menu.add_cascade(label="Navigate", menu=navigate)
        menu.add_command(label="Exit", command=root.destroy)
        root.configure(menu=menu)
        self.root.bind("<Control-q>", lambda _: root.destroy())
        self.content = ttk.Frame(root, padding=(18, 8))
        self.content.grid(row=1, column=0, sticky="nsew")
        ttk.Label(root, textvariable=self.status, padding=(18, 8)).grid(row=2, column=0, sticky="ew")
        self.open("Home")

    def _exception(self, kind: type[BaseException], error: BaseException, _trace) -> None:
        self.logger.error("Desktop action failed (%s)", kind.__name__)
        summary = str(error) if isinstance(error, DataError) else "The selected action could not complete. Check local permissions and Diagnostics."
        self.status.set(summary)
        messagebox.showerror(config.NAME, summary, parent=self.root)

    def open(self, label: str) -> None:
        """Replace the active page on the Tk main thread."""
        for child in self.content.winfo_children():
            child.destroy()
        self.page = label
        ttk.Label(self.content, text=label, style="Title.TLabel").pack(anchor="w", pady=(0, 12))
        self.pages[label]()

    def home(self) -> None:
        """Show first-run guidance and the actual number of stored records."""
        ttk.Label(self.content, text=config.DESCRIPTION, wraplength=560).pack(anchor="w")
        count = len(self.store.entries())
        ttk.Label(self.content, text=f"Records in this library: {count}").pack(anchor="w", pady=(14, 4))
        ttk.Button(self.content, text="Open data library", command=lambda: self.open("Data")).pack(anchor="w")

    def data(self) -> None:
        """Present records, details and create/edit/delete/import/export actions."""
        toolbar = ttk.Frame(self.content)
        toolbar.pack(fill="x", pady=(0, 8))
        for label, callback in (("New record", self.new_record), ("Edit", self.edit_record), ("Delete", self.delete_record),
                                ("Import JSON…", self.import_file), ("Export JSON…", self.export_file)):
            ttk.Button(toolbar, text=label, command=callback).pack(side="left", padx=(0, 5))
        body = ttk.Panedwindow(self.content, orient="horizontal")
        body.pack(expand=True, fill="both")
        listing = ttk.Frame(body)
        listing.columnconfigure(0, weight=1)
        listing.rowconfigure(0, weight=1)
        self.tree = ttk.Treeview(listing, columns=("title", "modified"), show="headings", selectmode="browse", height=10)
        self.tree.heading("title", text="Title")
        self.tree.heading("modified", text="Updated (UTC)")
        self.tree.column("title", minwidth=120, width=180)
        self.tree.column("modified", minwidth=125, width=160)
        scrollbar = ttk.Scrollbar(listing, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.grid(sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")
        detail, self.detail = scroll_text(body, self.palette)
        body.add(listing, weight=1)
        body.add(detail, weight=1)
        self.tree.bind("<<TreeviewSelect>>", self._show_record)
        self.tree.bind("<Double-1>", lambda _: self.edit_record())
        self.tree.bind("<Return>", lambda _: self.edit_record())
        self.tree.bind("<Delete>", lambda _: self.delete_record())
        self.reload()

    def _show_record(self, _event=None) -> None:
        chosen = self.tree.selection()
        record = self.store.get(chosen[0]) if chosen else None
        self.detail.configure(state="normal")
        self.detail.delete("1.0", "end")
        self.detail.insert("1.0", f"{record.title}\n\n{record.notes}" if record else "Select a record to view its notes.")
        self.detail.configure(state="disabled")

    def reload(self, selected: str | None = None) -> None:
        """Refresh data rows and preserve an explicitly chosen stable ID."""
        self.tree.delete(*self.tree.get_children())
        for record in self.store.entries():
            self.tree.insert("", "end", iid=record.id, values=(record.title, record.updated_at[:19].replace("T", " ")))
        if selected and self.tree.exists(selected):
            self.tree.selection_set(selected)
            self.tree.see(selected)
        self._show_record()

    def new_record(self) -> RecordDialog:
        """Open the same validated create form for keyboard and toolbar users."""
        def save(title: str, notes: str) -> None:
            record = self.store.create(title, notes)
            self.logger.info("Created one record")
            self.status.set("Record saved")
            self.reload(record.id)

        return RecordDialog(self.root, self.palette, save)

    def edit_record(self) -> RecordDialog | None:
        """Edit the currently selected record, or request a selection."""
        selection = self.tree.selection()
        if not selection:
            self.status.set("Select a record to edit.")
            return None
        record = self.store.get(selection[0])

        def save(title: str, notes: str) -> None:
            self.store.edit(record.id, title, notes)
            self.logger.info("Edited one record")
            self.status.set("Record updated")
            self.reload(record.id)

        return RecordDialog(self.root, self.palette, save, record)

    def delete_record(self) -> None:
        """Delete one selected record after a separate confirmation."""
        selection = self.tree.selection()
        if not selection:
            self.status.set("Select a record to delete.")
        elif messagebox.askyesno("Delete record", "Permanently delete the selected record?", parent=self.root):
            self.store.remove(selection[0])
            self.logger.info("Deleted one record")
            self.status.set("Record deleted")
            self.reload()

    def import_file(self) -> None:
        """Choose and import a JSON transaction using the data layer's duplicate policy."""
        source = filedialog.askopenfilename(parent=self.root, filetypes=[("Record export", "*.json")])
        if source:
            count = self.store.import_records(Path(source))
            self.logger.info("Imported %d records", count)
            self.status.set(f"Imported {count} records")
            self.reload()

    def export_file(self) -> None:
        """Choose a new JSON export path."""
        target = filedialog.asksaveasfilename(parent=self.root, defaultextension=".json", initialfile="records.json")
        if target:
            count = self.store.export_records(Path(target))
            self.logger.info("Exported %d records", count)
            self.status.set(f"Exported {count} records")

    def settings(self) -> None:
        """Configure the display theme and save it across restarts."""
        ttk.Label(self.content, text="Display theme").pack(anchor="w")
        self.theme_value = tk.StringVar(self.root, value=self.preference.capitalize())
        selector = ttk.Combobox(self.content, textvariable=self.theme_value, values=list(PREFERENCES), state="readonly", width=14)
        selector.pack(anchor="w", pady=6)
        ttk.Button(self.content, text="Apply theme", command=self.apply_theme).pack(anchor="w", pady=(0, 12))
        ttk.Label(self.content, text=f"Data folder\n{self.store.file.parent}", wraplength=650).pack(anchor="w")

    def apply_theme(self) -> None:
        """Save a preference, update the native palette and report success."""
        selected = PREFERENCES[self.theme_value.get()]
        self.store.set_theme(selected)
        self.palette = theme(self.root, selected)
        self.preference = selected
        self.logger.info("Display preference updated")
        self.status.set("Theme saved")

    def logs(self) -> None:
        """Expose structured local events and runtime version diagnostics."""
        info = f"Python {platform.python_version()}  ·  Tcl/Tk {self.root.tk.call('info', 'patchlevel')}  ·  SQLite {sqlite3.sqlite_version}"
        ttk.Label(self.content, text=info).pack(anchor="w", pady=(0, 8))
        ttk.Button(self.content, text="Refresh events", command=lambda: self.open("Diagnostics")).pack(anchor="w", pady=(0, 8))
        frame, area = scroll_text(self.content, self.palette)
        frame.pack(fill="both", expand=True)
        log = self.store.file.parent / "events.log"
        with log.open("rb") as stream:
            stream.seek(max(0, log.stat().st_size - 32_768))
            events = stream.read(32_768).decode("utf-8", errors="replace")
        area.insert("1.0", events or "No events recorded yet.")
        area.configure(state="disabled")

    def about(self) -> None:
        """Display actual generated project metadata and operating instructions."""
        for value in (f"{config.NAME} {config.VERSION}", config.DESCRIPTION, f"Author: {config.AUTHOR}",
                      f"License: {config.LICENSE}", "See README.md for launch, testing and packaging instructions."):
            ttk.Label(self.content, text=value, wraplength=650).pack(anchor="w", pady=(0, 6))


def _smoke(app: Desktop, report: Path | None) -> None:
    app.root.update()
    assert app.root.winfo_ismapped()
    for label, button in app.buttons.items():
        button.invoke()
        app.root.update_idletasks()
        assert app.page == label and len(app.content.winfo_children()) > 1
    app.buttons["Data"].invoke()
    dialog = app.new_record()
    dialog.name.insert(0, "Native smoke record")
    dialog.notes.insert("1.0", "Saved through the desktop form.")
    dialog._save()
    chosen = app.tree.selection()[0]
    assert app.store.get(chosen).notes == "Saved through the desktop form."
    editor = app.edit_record()
    editor.name.delete(0, "end")
    editor.name.insert(0, "Native smoke updated")
    editor._save()
    assert app.store.get(chosen).title == "Native smoke updated"
    app.buttons["Settings"].invoke()
    for choice in ("Light", "Dark", "System"):
        app.theme_value.set(choice)
        app.apply_theme()
        assert Store(app.store.file.parent, theme="light", demo=False).theme() == choice.lower()
    result = {"status": "passed", "app": config.NAME, "platform": sys.platform,
              "tk": str(app.root.tk.call("info", "patchlevel")), "sqlite": sqlite3.sqlite_version,
              "pages": list(app.pages), "record_id": chosen}
    if report:
        with report.open("x", encoding="utf-8") as stream:
            json.dump(result, stream)
    if sys.stdout is not None:
        print(json.dumps(result))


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
                    _smoke(app, options.smoke_report)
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
