"""Native navigation shell, theme styles and record-entry dialogs."""

from __future__ import annotations

from collections.abc import Callable
import tkinter as tk
from tkinter import ttk

from .store import DataError, Record

PREFERENCES = {"System": "system", "Light": "light", "Dark": "dark"}


def theme(root: tk.Tk, preference: str) -> dict[str, str]:
    """Apply a readable ttk palette. System mode uses the standard native theme when available."""
    style = ttk.Style(root)
    palette = {"surface": "#fcfcfd", "text": "#172532", "selection": "#1d527f", "field": "#ffffff"}
    if preference == "dark":
        palette = {"surface": "#20262e", "text": "#edf3fa", "selection": "#315e87", "field": "#2a333e"}
    if preference == "system":
        native = next((name for name in ("vista", "xpnative", "default") if name in style.theme_names()), "clam")
        style.theme_use(native)
    else:
        style.theme_use("clam")
    style.configure("TFrame", background=palette["surface"])
    style.configure("TLabel", background=palette["surface"], foreground=palette["text"])
    style.configure("Title.TLabel", font=("TkDefaultFont", 17, "bold"))
    style.configure("TButton", padding=(10, 5), foreground=palette["text"], background=palette["field"])
    style.configure("Treeview", background=palette["field"], fieldbackground=palette["field"], foreground=palette["text"])
    style.map("TButton", background=[("active", palette["selection"])], foreground=[("active", "white")])
    style.map("Treeview", background=[("selected", palette["selection"])], foreground=[("selected", "white")])
    style.configure("Treeview.Heading", background=palette["surface"], foreground=palette["text"])
    root.configure(background=palette["surface"])
    return palette


def scroll_text(parent: ttk.Frame, palette: dict, *, height: int = 10) -> tuple[ttk.Frame, tk.Text]:
    """Create a text widget with a shared theme and vertical scroll bar."""
    frame = ttk.Frame(parent)
    area = tk.Text(frame, wrap="word", height=height, background=palette["field"], foreground=palette["text"],
                   insertbackground=palette["text"], relief="solid", borderwidth=1, padx=8, pady=6)
    bar = ttk.Scrollbar(frame, orient="vertical", command=area.yview)
    area.configure(yscrollcommand=bar.set)
    frame.columnconfigure(0, weight=1)
    frame.rowconfigure(0, weight=1)
    area.grid(row=0, column=0, sticky="nsew")
    bar.grid(row=0, column=1, sticky="ns")
    return frame, area


class RecordDialog(tk.Toplevel):
    """Edit a record with inline validation and a cancelable modal dialog."""

    def __init__(self, parent: tk.Tk, palette: dict, submit: Callable[[str, str], None],
                 record: Record | None = None) -> None:
        super().__init__(parent)
        self.title("Edit record" if record else "New record")
        self.transient(parent)
        self.minsize(420, 280)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        self.bind("<Escape>", lambda _: self.destroy())
        self.bind("<Control-Return>", lambda _: self._save())
        self.submit = submit
        form = ttk.Frame(self, padding=16)
        form.grid(sticky="nsew")
        form.columnconfigure(0, weight=1)
        form.rowconfigure(3, weight=1)
        ttk.Label(form, text="Title").grid(row=0, column=0, sticky="w")
        self.name = ttk.Entry(form)
        self.name.grid(row=1, column=0, sticky="ew", pady=(4, 10))
        ttk.Label(form, text="Notes").grid(row=2, column=0, sticky="w")
        frame, self.notes = scroll_text(form, palette, height=5)
        frame.grid(row=3, column=0, sticky="nsew", pady=(4, 8))
        self.error = tk.StringVar(self)
        ttk.Label(form, textvariable=self.error, wraplength=370).grid(row=4, column=0, sticky="w")
        buttons = ttk.Frame(form)
        buttons.grid(row=5, column=0, sticky="e", pady=(8, 0))
        ttk.Button(buttons, text="Cancel", command=self.destroy).pack(side="left", padx=(0, 6))
        ttk.Button(buttons, text="Save", command=self._save).pack(side="left")
        if record:
            self.name.insert(0, record.title)
            self.notes.insert("1.0", record.notes)
        self.grab_set()
        self.name.focus_set()

    def _save(self) -> None:
        try:
            self.submit(self.name.get(), self.notes.get("1.0", "end-1c"))
        except DataError as exc:
            self.error.set(str(exc))
            self.name.focus_set()
        else:
            self.destroy()
