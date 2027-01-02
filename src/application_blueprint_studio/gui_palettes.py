"""Native palette library and reusable Tk swatch preview."""

from __future__ import annotations

import base64
import json
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .palettes import PREVIEW_IMAGES, PREVIEW_TEXT


def swatches(parent, colors: dict, *, labels: bool = True) -> None:
    """Draw token colors and optionally display their exact names and values."""
    for i, (role, color) in enumerate(colors.items()):
        x, y = (i % 2, i // 2) if labels else (i, 0)
        cell = ttk.Frame(parent)
        cell.grid(row=y, column=x, sticky="w", padx=(0, 12), pady=2)
        tk.Label(cell, width=3, background=color).pack(side="left")
        if labels:
            ttk.Label(cell, text=f"{role}  {color}").pack(side="left", padx=(5, 0))


class PaletteView:
    """Browse the stored inventory and preview individual assets on demand."""

    def __init__(self, app) -> None:
        self.app = app
        self.library = app.studio.palettes
        self.selected = None
        self.image = None
        controls = ttk.Frame(app.body)
        controls.pack(fill="x", pady=(0, 8))
        self.query = tk.StringVar()
        search = ttk.Entry(controls, textvariable=self.query)
        search.pack(side="left", fill="x", expand=True)
        search.bind("<Return>", lambda _: self.refresh())
        ttk.Button(controls, text="Search", command=self.refresh).pack(side="left", padx=4)
        ttk.Button(controls, text="Import…", command=self.import_package).pack(side="left")
        panes = ttk.Panedwindow(app.body, orient="horizontal")
        panes.pack(fill="both", expand=True)
        catalog = ttk.Frame(panes)
        panes.add(catalog, weight=1)
        self.tree = ttk.Treeview(catalog, show="tree", selectmode="browse")
        self.tree.column("#0", width=185, minwidth=115)
        bar = ttk.Scrollbar(catalog, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=bar.set)
        self.tree.pack(side="left", fill="both", expand=True)
        bar.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", self.inspect)
        self.detail = ttk.Frame(panes, padding=(8, 0))
        panes.add(self.detail, weight=3)
        self.refresh()

    def refresh(self, select: str | None = None) -> None:
        """Load matches in a worker and restore the selected row when available."""
        wanted = select or self.selected
        query = self.query.get()

        def ready(rows):
            self.tree.delete(*self.tree.get_children())
            for row in rows:
                self.tree.insert("", "end", iid=row["palette_id"], text=row["tokens"]["name"])
            if self.tree.exists(wanted or "") and wanted:
                self.tree.selection_set(wanted)
            else:
                self.selected = None
                self.clear_details()
                ttk.Label(self.detail, text="Select a palette." if rows else "No palettes found.").pack(anchor="w")

        self.app.work("Reading palettes", lambda: self.library.list(query), ready)

    def clear_details(self) -> None:
        for child in self.detail.winfo_children():
            child.destroy()
        self.image = None

    def inspect(self, _event=None) -> None:
        """Load the selected palette's metadata and file inventory."""
        selected = self.tree.selection()
        if selected:
            self.selected = selected[0]
            self.app.work("Reading palette details", lambda: self.library.show(selected[0]), self.render)

    def render(self, record: dict) -> None:
        self.clear_details()
        tokens = record["tokens"]
        ttk.Label(self.detail, text=tokens["name"], style="Heading.TLabel").pack(anchor="w")
        ttk.Label(self.detail, text=record["palette_id"]).pack(anchor="w")
        buttons = ttk.Frame(self.detail)
        buttons.pack(anchor="w", pady=6)
        ttk.Button(buttons, text="Update…", command=lambda: self.import_package(record["palette_id"])).pack(side="left")
        ttk.Button(buttons, text="Remove…", command=self.remove).pack(side="left", padx=5)
        tabs = ttk.Notebook(self.detail)
        tabs.pack(fill="both", expand=True)
        colors = ttk.Frame(tabs, padding=6)
        metadata = ttk.Frame(tabs, padding=6)
        tabs.add(colors, text="Swatches")
        tabs.add(metadata, text="Metadata")
        swatches(self.app.scroll_form(colors), tokens["colors"])
        self.app.text(metadata, json.dumps({k: v for k, v in tokens.items() if k != "colors"},
                                           ensure_ascii=False, indent=2), height=8)
        for title, suffixes in (("Images", PREVIEW_IMAGES), ("Documentation", PREVIEW_TEXT)):
            paths = [item["path"] for item in record["entries"]
                     if not item["directory"] and Path(item["path"]).suffix.lower() in suffixes]
            if paths:
                tab = ttk.Frame(tabs, padding=6)
                tabs.add(tab, text=title)
                chooser = ttk.Combobox(tab, state="readonly", values=paths)
                chooser.pack(fill="x")
                chooser.current(0)
                preview = ttk.Frame(tab)
                preview.pack(fill="both", expand=True, pady=(6, 0))
                chooser.bind("<<ComboboxSelected>>", lambda _, c=chooser, p=preview, kind=title:
                             self.preview(record["palette_id"], c.get(), p, kind))
                # Loading is explicit so the metadata/swatch view never fetches large BLOBs.
                ttk.Button(tab, text="Open preview", command=lambda c=chooser, p=preview, kind=title:
                           self.preview(record["palette_id"], c.get(), p, kind)).pack(anchor="e")

    def preview(self, palette_id: str, path: str, frame, kind: str) -> None:
        """Display stored Markdown as text and supported native images at a fitted size."""
        def ready(raw):
            for child in frame.winfo_children():
                child.destroy()
            if kind == "Documentation":
                self.app.text(frame, raw.decode("utf-8-sig", errors="replace"), height=8)
                return
            try:
                image = tk.PhotoImage(master=frame, data=base64.b64encode(raw))
            except tk.TclError:
                ttk.Label(frame, text="This image cannot be previewed by Tk.").pack(anchor="w")
                return
            scale = max(1, (image.width() + max(300, frame.winfo_width()) - 1) // max(300, frame.winfo_width()),
                        (image.height() + 319) // 320)
            self.image = image.subsample(scale)
            ttk.Label(frame, image=self.image).pack(anchor="center")

        self.app.work("Reading palette asset", lambda: self.library.asset(palette_id, path), ready)

    def import_package(self, palette_id: str | None = None) -> None:
        source = filedialog.askdirectory(parent=self.app.root, mustexist=True, title="Select palette package")
        if source:
            active = self.app.saved_settings.get("studio_palette")

            def save():
                row = self.library.save(Path(source), palette_id)
                return row, self.app.studio.appearance() if row["palette_id"] == active else None

            def ready(result):
                row, appearance = result
                if appearance:
                    self.app.apply_appearance(appearance)
                self.query.set("")
                self.refresh(row["palette_id"])
            self.app.work("Updating palette" if palette_id else "Importing palette", save, ready)

    def remove(self) -> None:
        palette_id = self.selected
        if palette_id and messagebox.askyesno("Remove palette", f"Remove {palette_id} from the library?", parent=self.app.root):
            active = palette_id == self.app.saved_settings.get("studio_palette")

            def remove():
                self.library.remove(palette_id)
                return self.app.studio.appearance() if active else None

            def removed(appearance):
                if appearance:
                    self.app.apply_appearance(appearance)
                self.refresh()

            self.app.work("Removing palette", remove, removed)
