"""Desktop library browser with lazy file previews and explicit approvals."""

from __future__ import annotations

from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from .contracts import POLICY
from .domain import StudioError
from .filesystem import SOURCE_ROOT
from .metadata import METADATA_FIELDS
from .verification import validate_passing


class LibraryView:
    """Maintain one view of the authoritative library with detached operations."""

    def __init__(self, app) -> None:
        self.app = app
        self.studio = app.studio
        self.repository = self.studio.library
        self.rows = {}
        self.meta_rows = {}
        self.search_keys = None
        self.current = None
        self.current_metadata_key = None
        self.version_key = None
        self.selection_retry = None
        body = app.body
        top = ttk.Frame(body)
        top.pack(fill="x", pady=(0, 7))
        buttons = (("Import Blueprint…", lambda: self.import_package(False)), ("Import folder…", lambda: self.import_package(True)),
                   ("Export…", self.export), ("Compare…", self.compare), ("Refresh", self.refresh))
        for label, action in buttons:
            ttk.Button(top, text=label, command=action).pack(side="left", padx=(0, 5))
        search = ttk.Frame(body)
        search.pack(fill="x", pady=(0, 7))
        ttk.Label(search, text="Filter blueprints").pack(side="left", padx=(0, 6))
        self.filter = tk.StringVar(search)
        ttk.Entry(search, textvariable=self.filter, width=24).pack(side="left")
        self.filter.trace_add("write", lambda *_: self.display_versions())
        ttk.Button(search, text="Metadata search…", command=self.metadata_search).pack(side="left", padx=6)
        self.notice = ttk.Label(search, text="", wraplength=390)
        self.notice.pack(side="left", padx=(9, 0))
        self.empty_import_button = ttk.Button(search, text="Import Blueprint…", command=lambda: self.import_package(False))
        split = ttk.Panedwindow(body, orient="vertical")
        split.pack(fill="both", expand=True)
        listing = ttk.Frame(split)
        details = ttk.Frame(split)
        split.add(listing, weight=1)
        split.add(details, weight=2)
        self.table = app.table(listing, ("Blueprint", "Category", "Summary", "Version", "Lifecycle"), (180, 110, 250, 75, 90), height=5)
        self.table.bind("<<TreeviewSelect>>", self.load_selected)
        actions = ttk.Frame(details)
        actions.pack(fill="x", pady=(7, 4))
        ttk.Label(actions, text="Version").pack(side="left", padx=(0, 6))
        self.version = ttk.Combobox(actions, state="disabled", width=16)
        self.version.pack(side="left", padx=(0, 10))
        self.version.bind("<<ComboboxSelected>>", self.load_selected)
        ttk.Button(actions, text="Verify on this computer…", command=self.verify).pack(side="left")
        self.tabs = ttk.Notebook(details)
        self.tabs.pack(fill="both", expand=True)
        description = ttk.Frame(self.tabs, padding=6)
        files = ttk.Frame(self.tabs, padding=6)
        metadata = ttk.Frame(self.tabs, padding=6)
        self.tabs.add(description, text="Overview and evidence")
        self.tabs.add(files, text="File inventory")
        self.tabs.add(metadata, text="Discovery metadata")
        self.description = app.text(description, "Select a version to view its metadata and evidence.", height=9)
        self._build_metadata(metadata)
        file_grid = ttk.Panedwindow(files, orient="horizontal")
        file_grid.pack(fill="both", expand=True)
        file_list = ttk.Frame(file_grid)
        preview = ttk.Frame(file_grid)
        file_grid.add(file_list, weight=1)
        file_grid.add(preview, weight=1)
        self.files = ttk.Treeview(file_list, columns=("kind", "size"), selectmode="browse", height=9)
        self.files.heading("#0", text="Path")
        self.files.heading("kind", text="Kind")
        self.files.heading("size", text="Bytes")
        self.files.column("#0", width=190)
        self.files.column("kind", width=75)
        self.files.column("size", width=65)
        scrollbar = ttk.Scrollbar(file_list, orient="vertical", command=self.files.yview)
        self.files.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.files.pack(side="left", fill="both", expand=True)
        self.preview = app.text(preview, "Select a file to inspect its metadata and bounded text preview.", height=9)
        self.files.bind("<<TreeviewSelect>>", self.inspect)
        self.refresh()

    def _build_metadata(self, parent) -> None:
        """Build separate read-only and editable presentations for metadata."""
        self.metadata_readonly = ttk.Frame(parent)
        self.metadata_editor = ttk.Frame(parent)
        self.metadata_readonly.pack(fill="both", expand=True)
        self.readonly_fields = {}
        read_actions = ttk.Frame(self.metadata_readonly)
        read_actions.grid(row=0, column=0, columnspan=2, sticky="e", pady=(0, 2))
        self.edit_button = ttk.Button(read_actions, text="Edit", command=self.edit_metadata)
        self.edit_button.pack(side="right")
        fields = ("name", "category", "technologies", "platforms", "keywords", "description",
                  "generation_instructions", "prerequisites")
        for row, key in enumerate(fields, 1):
            label = {"keywords": "Keywords / Tags", "prerequisites": "Prerequisites / Requirements"}.get(
                key, key.replace("_", " ").title())
            ttk.Label(self.metadata_readonly, text=label).grid(row=row, column=0, sticky="nw", padx=4, pady=1)
            height = 2 if key in {"description", "generation_instructions", "prerequisites"} else 1
            widget = tk.Text(self.metadata_readonly, height=height, wrap="word", padx=6, pady=3,
                             relief="solid", borderwidth=1, state="disabled",
                             background=self.app.palette["field"], foreground=self.app.palette["text"])
            widget.grid(row=row, column=1, sticky="ew", padx=4, pady=1)
            self.readonly_fields[key] = widget
        self.metadata_readonly.columnconfigure(1, weight=1)

        form = self.metadata_editor
        self.meta_vars = {key: tk.StringVar(parent) for key in ("name", "category")}
        for row, key in enumerate(("name", "category")):
            ttk.Label(form, text=key.replace("_", " ").title()).grid(row=row, column=0, sticky="w", padx=4, pady=3)
            if key == "category":
                self.category_box = ttk.Combobox(form, textvariable=self.meta_vars[key], state="readonly")
                self.category_box.grid(row=row, column=1, sticky="ew", padx=4, pady=3)
            else:
                ttk.Entry(form, textvariable=self.meta_vars[key]).grid(row=row, column=1, sticky="ew", padx=4, pady=3)
        form.columnconfigure(1, weight=1)
        self.lookup_catalogs = {}
        self.lookup_widgets = {}
        self.current_metadata = {}
        lookup_tabs = ttk.Notebook(form)
        lookup_tabs.grid(row=2, column=0, columnspan=2, sticky="nsew", padx=4, pady=3)
        for kind in ("technology", "platform", "keyword"):
            page = ttk.Frame(lookup_tabs, padding=4)
            lookup_tabs.add(page, text={"technology": "Technologies", "platform": "Platforms", "keyword": "Keywords / Tags"}[kind])
            filter_var = tk.StringVar(page)
            ttk.Label(page, text="Find").grid(row=0, column=0, sticky="w")
            ttk.Entry(page, textvariable=filter_var, width=18).grid(row=0, column=1, sticky="ew", padx=4)
            available = tk.Listbox(page, selectmode="extended", exportselection=False, height=4)
            assigned = tk.Listbox(page, selectmode="extended", exportselection=False, height=4)
            available.grid(row=1, column=0, columnspan=2, sticky="nsew", padx=(0, 4), pady=3)
            assigned.grid(row=1, column=3, columnspan=2, sticky="nsew", padx=(4, 0), pady=3)
            ttk.Label(page, text="Available").grid(row=2, column=0, sticky="w")
            ttk.Label(page, text="Assigned").grid(row=2, column=3, sticky="w")
            ttk.Button(page, text="Assign", command=lambda k=kind: self.change_associations(k, True)).grid(row=1, column=2, padx=2)
            ttk.Button(page, text="Remove", command=lambda k=kind: self.change_associations(k, False)).grid(row=2, column=2, padx=2)
            for column in (0, 1, 3, 4):
                page.columnconfigure(column, weight=1)
            page.rowconfigure(1, weight=1)
            filter_var.trace_add("write", lambda *_args, k=kind: self.populate_lookup(k))
            self.lookup_widgets[kind] = {"available": available, "assigned": assigned, "filter": filter_var}
        self.meta_text = {}
        for row, key in enumerate(("description", "generation_instructions", "prerequisites"), 3):
            label = {"prerequisites": "Prerequisites / Requirements"}.get(key, key.replace("_", " ").title())
            ttk.Label(form, text=label).grid(row=row, column=0, sticky="nw", padx=4, pady=3)
            widget = tk.Text(form, height=2, wrap="word", undo=True)
            widget.grid(row=row, column=1, sticky="nsew", padx=4, pady=3)
            self.meta_text[key] = widget
        form.rowconfigure(2, weight=1)
        actions = ttk.Frame(form)
        actions.grid(row=6, column=0, columnspan=2, sticky="e", pady=(4, 0))
        ttk.Button(actions, text="Save", command=self.save_metadata).pack(side="right", padx=(5, 0))
        ttk.Button(actions, text="Cancel", command=self.cancel_metadata).pack(side="right")

    def _display_saved_metadata(self, item: dict) -> None:
        """Render all eight persisted fields as disabled text boxes."""
        values = dict(item)
        for key in ("technologies", "platforms", "keywords"):
            values[key] = ", ".join(item.get(key, []))
        for key, widget in self.readonly_fields.items():
            widget.configure(state="normal")
            widget.delete("1.0", "end")
            widget.insert("1.0", values.get(key) or "")
            widget.configure(state="disabled")

    def _set_metadata_mode(self, editing: bool) -> None:
        """Show only the read-only presentation or the existing editor controls."""
        if editing:
            self.metadata_readonly.pack_forget()
            self.metadata_editor.pack(fill="both", expand=True)
        else:
            self.metadata_editor.pack_forget()
            self.metadata_readonly.pack(fill="both", expand=True)

    def edit_metadata(self) -> None:
        """Load the saved snapshot into the editor for a new edit session."""
        if not self.current_metadata:
            return
        item = self.current_metadata
        for name in self.meta_vars:
            self.meta_vars[name].set(item.get(name) or "")
        for name, widget in self.meta_text.items():
            widget.delete("1.0", "end")
            widget.insert("1.0", item.get(name) or "")
        self.edit_associations = {field: list(item.get(field, []))
                                  for field in ("technologies", "platforms", "keywords")}
        for kind in self.lookup_widgets:
            self.populate_lookup(kind)
        self._set_metadata_mode(True)

    def cancel_metadata(self) -> None:
        """Discard staged edits and return to the last saved snapshot."""
        self.edit_associations = {}
        self._display_saved_metadata(self.current_metadata)
        self._set_metadata_mode(False)

    def _show_metadata(self, key: str) -> None:
        """Load one blueprint and all current lookup values off the Tk thread."""
        def load():
            return {"item": self.studio.metadata.get(key),
                    "catalogs": {kind: self.studio.metadata.catalog(kind)
                                 for kind in ("category", "technology", "platform", "keyword")}}
        def ready(bundle):
            if self.version_key != key:
                return
            item = bundle["item"]
            self._set_metadata_mode(False)
            self.current_metadata_key = key
            self.current_metadata = item
            self.lookup_catalogs = bundle["catalogs"]
            self.category_box.configure(values=("", *self.lookup_catalogs["category"]))
            self._display_saved_metadata(item)
            for kind in self.lookup_widgets:
                self.populate_lookup(kind)
        self.app.work("Loading blueprint discovery metadata", load, ready)

    def populate_lookup(self, kind: str) -> None:
        """Render searchable catalog values beside this blueprint's staged assignments."""
        widgets = self.lookup_widgets[kind]
        query = widgets["filter"].get().casefold().strip()
        catalog = self.lookup_catalogs.get(kind, [])
        field = {"technology": "technologies", "platform": "platforms", "keyword": "keywords"}[kind]
        source = self.edit_associations if self.metadata_editor.winfo_manager() else self.current_metadata
        assigned = set(source.get(field, []))
        available = [value for value in catalog if value not in assigned and query in value.casefold()]
        widgets["available"].delete(0, "end")
        widgets["assigned"].delete(0, "end")
        for value in available:
            widgets["available"].insert("end", value)
        for value in sorted(assigned, key=str.casefold):
            widgets["assigned"].insert("end", value)

    def change_associations(self, kind: str, add: bool) -> None:
        """Stage selected lookup assignments until Save is clicked."""
        if not getattr(self, "current_metadata_key", None) or not self.metadata_editor.winfo_manager():
            return
        widget = self.lookup_widgets[kind]["available" if add else "assigned"]
        values = [widget.get(index) for index in widget.curselection()]
        if not values:
            self.app.status.set("Select one or more lookup values first.")
            return
        field = {"technology": "technologies", "platform": "platforms", "keyword": "keywords"}[kind]
        assigned = set(self.edit_associations.get(field, []))
        assigned.update(values) if add else assigned.difference_update(values)
        self.edit_associations[field] = sorted(assigned, key=str.casefold)
        self.populate_lookup(kind)

    def _metadata_saved(self, item: dict) -> None:
        """Refresh the saved snapshot and return the screen to read-only mode."""
        self.meta_rows[item["blueprint_id"]] = item
        if self.current_metadata_key == item["blueprint_id"]:
            self.current_metadata = item
            self.edit_associations = {}
            self._display_saved_metadata(item)
            self._set_metadata_mode(False)
            for kind in self.lookup_widgets:
                self.populate_lookup(kind)
        self.display_versions()
        self.app.status.set(f"Saved metadata for {item['name']}")

    def save_metadata(self) -> None:
        """Persist every staged field through the existing metadata repository."""
        blueprint_key = getattr(self, "current_metadata_key", None)
        if not blueprint_key or not self.metadata_editor.winfo_manager():
            return
        values = {"name": self.meta_vars["name"].get(),
                  "category": self.meta_vars["category"].get() or None}
        for field in ("technologies", "platforms", "keywords"):
            values[field] = list(self.edit_associations.get(field, []))
        for key, widget in self.meta_text.items():
            values[key] = widget.get("1.0", "end-1c")
        self.app.work("Saving blueprint discovery metadata",
                      lambda: self.studio.metadata.update(blueprint_key, values), self._metadata_saved)

    def manage_catalog(self) -> None:
        """Add, rename, or remove one shared category, technology, or platform value."""
        kind = simpledialog.askstring("Metadata catalog", "Catalog: category, technology, platform, or keyword", parent=self.app.root)
        if kind not in {"category", "technology", "platform", "keyword"}:
            return
        action = simpledialog.askstring("Metadata catalog", "Operation: list, add, rename, or remove", parent=self.app.root)
        if action not in {"list", "add", "rename", "remove"}:
            return
        if action == "list":
            self.app.work("Listing metadata catalog", lambda: self.studio.metadata.catalog(kind),
                          lambda values: self.app.detail(f"{kind.title()} catalog", values))
            return
        name = simpledialog.askstring("Metadata catalog", "Existing or new value", parent=self.app.root)
        if not name:
            return
        new_name = simpledialog.askstring("Rename catalog value", "New value", parent=self.app.root) if action == "rename" else None
        def completed(values):
            self._show_metadata(getattr(self, "current_metadata_key", "")) if getattr(self, "current_metadata_key", None) else None
            self.app.status.set(f"Updated {kind} catalog")
        self.app.work("Maintaining metadata catalog", lambda: self.studio.metadata.maintain_catalog(kind, action, name, new_name), completed)

    def metadata_search(self) -> None:
        """Open a free-text query with lookup-backed structured search filters."""
        def ready(catalogs):
            window = tk.Toplevel(self.app.root)
            window.title("Search blueprint metadata")
            window.transient(self.app.root)
            window.resizable(False, False)
            body = ttk.Frame(window, padding=10)
            body.pack(fill="both", expand=True)
            query = tk.StringVar(window)
            ttk.Label(body, text="Text search").grid(row=0, column=0, sticky="w", padx=4, pady=3)
            ttk.Entry(body, textvariable=query, width=30).grid(row=0, column=1, sticky="ew", padx=4, pady=3)
            selectors = {}
            for row, kind in enumerate(("category", "technology", "platform", "keyword"), 1):
                ttk.Label(body, text=kind.title()).grid(row=row, column=0, sticky="w", padx=4, pady=3)
                value = tk.StringVar(window)
                selectors[kind] = value
                ttk.Combobox(body, textvariable=value, state="readonly", values=("", *catalogs[kind]), width=28).grid(
                    row=row, column=1, sticky="ew", padx=4, pady=3)
            actions = ttk.Frame(body)
            actions.grid(row=5, column=0, columnspan=2, sticky="e", pady=(7, 0))
            def run_search():
                text = query.get()
                params = {"category": selectors["category"].get() or None,
                          "technology": selectors["technology"].get() or None,
                          "platform": selectors["platform"].get() or None,
                          "keyword": selectors["keyword"].get() or None}
                window.destroy()
                def complete(results):
                    self.search_keys = {item["blueprint_id"] for item in results}
                    self.display_versions()
                    self.notice.configure(text=f"{len(self.search_keys)} blueprint(s) match metadata filters")
                self.app.work("Searching blueprint metadata", lambda: self.studio.metadata.search(text, **params), complete)
            ttk.Button(actions, text="Cancel", command=window.destroy).pack(side="right", padx=(5, 0))
            ttk.Button(actions, text="Search", command=run_search).pack(side="right")
            window.bind("<Return>", lambda _event: run_search())
        self.app.work("Loading metadata search catalogs", lambda: {kind: self.studio.metadata.catalog(kind)
            for kind in ("category", "technology", "platform", "keyword")}, ready)

    def refresh(self, *, imported: str | None = None) -> None:
        """Refresh version metadata without fetching blueprint contents."""
        def ready(items):
            self.rows = items["versions"]
            self.meta_rows = {item["blueprint_id"]: item for item in items["metadata"]}
            self.search_keys = None
            self.version_key = None
            self.version.set("")
            self.version.configure(state="disabled", values=())
            self.current = None
            self.current_metadata_key = None
            self.notice.configure(text="Versions installed" if self.rows else "Library is empty. Import a package to get started.")
            if imported:
                self.notice.configure(text=f"Imported {imported}. You can now choose it in New Project.")
            if not self.rows:
                self.empty_import_button.pack(side="right")
            else:
                self.empty_import_button.pack_forget()
            self.display_versions()

        def unavailable(error):
            self.notice.configure(text=str(error))
            self.app.set_text(self.description, "Open Settings → Administration → Data Management to check or restore the library database.")

        self.app.work("Reading blueprint inventory", lambda: {
            "versions": self.repository.versions_by_blueprint(), "metadata": self.studio.metadata.list()}, ready, unavailable)

    def display_versions(self) -> None:
        """Show one row per matching blueprint and retain the selection when visible."""
        selected = self.table.selection()
        query = self.filter.get().casefold().strip()
        self.table.delete(*self.table.get_children())
        for key, versions in self.rows.items():
            if self.search_keys is not None and key not in self.search_keys:
                continue
            meta = self.meta_rows.get(key, {})
            if query and query not in meta.get("name", "").casefold() and not any(
                    query in f"{key} {row['version']}".casefold() for row in versions):
                continue
            self.table.insert("", "end", iid=key, values=(meta.get("name") or key,
                meta.get("category") or "Uncategorized", meta.get("description", "")[:90]))
            self.show_row_version(key, versions[0])
        if selected and self.table.exists(selected[0]):
            self.table.selection_set(selected[0])
        elif self.table.get_children():
            self.table.selection_set(self.table.get_children()[0])
        self.load_selected()

    def show_row_version(self, key: str, row: dict) -> None:
        """Display the version and lifecycle represented by a blueprint row."""
        lifecycle = "Active" if row["active"] else "Certified" if row["policy_version"] == POLICY else "Imported"
        self.table.set(key, "Version", row["version"])
        self.table.set(key, "Lifecycle", lifecycle)

    def selected(self, *, prompt: bool = True) -> dict | None:
        """Return the selected installed identity or prompt the user to select one."""
        selection = self.table.selection()
        index = self.version.current()
        if selection and selection[0] == self.version_key and index >= 0:
            return self.rows[self.version_key][index]
        if prompt:
            self.app.status.set("Select one installed blueprint version.")
        return None

    def load_selected(self, _=None) -> None:
        """Populate metadata and the file hierarchy without prefetching file blobs."""
        selection = self.table.selection()
        key = selection[0] if selection else None
        if key != self.version_key:
            if self.version_key and self.table.exists(self.version_key):
                self.show_row_version(self.version_key, self.rows[self.version_key][0])
            self.version_key = key
            self.version.set("")
            self.version.configure(state="readonly" if key else "disabled",
                                   values=[row["version"] for row in self.rows.get(key, [])])
            if key:
                self.version.current(0)
        item = self.selected(prompt=False)
        if not item or key != self.current_metadata_key:
            self.current_metadata_key = None
            self.current_metadata = {}
            self._display_saved_metadata({})
            self._set_metadata_mode(False)
        if item:
            self.show_row_version(key, item)
        if item and self.current and self.current["version_id"] == item["version_id"]:
            return
        self.current = None
        self.files.delete(*self.files.get_children())
        self.app.set_text(self.preview, "Select one file for a bounded preview.")
        if not item:
            self.app.set_text(self.description, "Select a blueprint to view its metadata and evidence.")
            return
        if self.app.busy:
            if self.selection_retry is None:
                def retry():
                    self.selection_retry = None
                    if self.app.library_view is self and self.table.winfo_exists():
                        self.load_selected()
                self.selection_retry = self.app.root.after(50, retry)
            return

        def ready(value):
            if self.selected(prompt=False) != item:
                return
            self.current = value
            for path in value["files"]:
                parent, _, name = path["path"].rpartition("/")
                self.files.insert(parent, "end", iid=path["path"], text=name, values=(path["kind"], path["size"]))
            self.app.set_text(self.description, {key: entry for key, entry in value.items() if key != "files"})
            if self.current_metadata_key != key:
                self._show_metadata(key)

        self.app.work("Reading version metadata", lambda: self.repository.describe(item["blueprint_id"], item["version"], files=True), ready)

    def inspect(self, _=None) -> None:
        """Read only the selected entry, pairing the preview with its metadata."""
        selection = self.files.selection()
        if not selection or not self.current or self.app.busy:
            return
        path = selection[0]
        key, version = self.current["blueprint_id"], self.current["version"]

        def ready(info):
            if not self.current or (self.current["blueprint_id"], self.current["version"]) != (key, version):
                return
            text = info.pop("text")
            self.app.set_text(self.preview, "\n".join(f"{key}: {value}" for key, value in info.items()) + (f"\n\n{text}" if text else ""))

        self.app.work("Reading selected entry", lambda: self.repository.inspect(key, version, path), ready)

    def import_package(self, directory: bool) -> None:
        """Validate and install the selected portable package in the worker."""
        source = (filedialog.askdirectory(parent=self.app.root, title="Select a blueprint package folder", mustexist=True) if directory else
                  filedialog.askopenfilename(parent=self.app.root, filetypes=[("Blueprint ZIP", "*.zip")]))
        if not source:
            return
        path = Path(source).absolute()
        if (directory and SOURCE_ROOT and path == SOURCE_ROOT / "blueprints" / "python-tkinter"
                and not (path / "templates").exists()):
            archive = SOURCE_ROOT / "artifacts" / "blueprints" / "python-tkinter-1.0.1.zip"
            if not archive.is_file():
                messagebox.showerror("Blueprint unavailable", "The bundled Python Tkinter Desktop blueprint is missing. "
                                     "Choose another blueprint ZIP or folder.", parent=self.app.root)
                return
            if not messagebox.askyesno(
                "Import blueprint",
                f"Would you like to import the selected folder into the database?\n\n{path.name}",
                parent=self.app.root,
            ):
                return
            path = archive

        def imported(result):
            manifest = result["manifest"]
            self.refresh(imported=f"{manifest['display_name']} {result['version']}")

        def failed(error):
            if isinstance(error, StudioError) and error.reason == "metadata-conflict":
                comparison = error.data["metadata_comparison"]

                def resolve(choice):
                    if choice is None:
                        self.app.status.set("Blueprint import canceled")
                    else:
                        self.app.work("Importing reviewed blueprint", lambda: self.studio.install(
                            path, metadata_resolution=choice, expected_review=comparison["review"]), imported, failed)

                self.compare_import_metadata(comparison, resolve)
                return
            message = str(error) if isinstance(error, StudioError) else "Check that the selected package is readable and try again."
            self.app.status.set("Blueprint import failed")
            messagebox.showerror("Unable to import blueprint", message, parent=self.app.root)

        self.app.work("Validating and importing blueprint", lambda: self.studio.install(path), imported, failed)

    def compare_import_metadata(self, comparison: dict, resolve) -> None:
        """Show a resizable modal comparison and deliver the decision on the Tk thread."""
        root = self.app.root
        colors = self.app.palette
        window = tk.Toplevel(root)
        window.title("Compare Blueprint Metadata")
        window.transient(root)
        window.geometry(f"{min(1010, root.winfo_width())}x{min(680, root.winfo_height())}")
        window.minsize(640, 420)
        frame = ttk.Frame(window, padding=16)
        frame.pack(fill="both", expand=True)

        name = " ".join(comparison["blueprint_name"].split())
        heading = ttk.Label(frame, text=name if len(name) <= 150 else name[:149] + "…",
                            style="Heading.TLabel", justify="left")
        heading.pack(anchor="w")
        count = len(comparison["changed_fields"])
        noun = "field" if count == 1 else "fields"
        ttk.Label(frame, text=f"Incoming version {comparison['version']}  ·  {count} changed {noun}",
                  style="Muted.TLabel").pack(anchor="w", pady=(3, 12))

        actions = ttk.Frame(frame)
        actions.pack(side="bottom", anchor="e", pady=(12, 0))

        def finish(choice=None):
            window.destroy()
            resolve(choice)

        for label, choice in (("Cancel Import", None), ("Keep Existing", "keep-existing"), ("Overwrite", "overwrite")):
            button = ttk.Button(actions, text=label, command=lambda item=choice: finish(item))
            button.pack(side="left", padx=(8, 0))
            if choice is None:
                cancel = button

        body = ttk.Frame(frame)
        body.pack(fill="both", expand=True)
        canvas = tk.Canvas(body, highlightthickness=0, background=colors["background"], yscrollincrement=24)
        scroll = ttk.Scrollbar(body, orient="vertical", command=canvas.yview)
        scroll.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        canvas.configure(yscrollcommand=scroll.set)
        table = ttk.Frame(canvas)
        table_id = canvas.create_window(0, 0, window=table, anchor="nw")
        field_width = 156
        table.columnconfigure(0, minsize=field_width)
        for column in (1, 2):
            table.columnconfigure(column, weight=1, uniform="values")
        for column, title in enumerate(("Field", "Existing", "Incoming")):
            ttk.Label(table, text=title, style="Heading.TLabel", background=colors["sidebar"],
                      padding=(10, 8)).grid(row=0, column=column, sticky="nsew", padx=(0, 1), pady=(0, 1))

        def scroll_value(event):
            direction = -1 if event.num == 4 or event.delta > 0 else 1
            event.widget.yview_scroll(direction, "units")
            return "break"

        cells = []
        for index, (field, label) in enumerate(METADATA_FIELDS.items(), start=1):
            item = comparison["fields"][field]
            changed = item["status"] == "changed"
            status = {"changed": "\nChanged", "omitted": "\nOmitted · unchanged"}.get(item["status"], "")
            ttk.Label(table, text=label + status, background=colors["sidebar"], anchor="nw",
                      padding=(10, 8), wraplength=field_width - 20).grid(
                          row=index, column=0, sticky="nsew", padx=(0, 1), pady=(0, 1))
            for column, side, tint, marker in ((1, "existing", "removed", "Removed"),
                                              (2, "incoming", "added", "Added")):
                value = item[side]
                marked = set(item.get(tint, ()))
                if isinstance(value, list) or marked:
                    names = value if isinstance(value, list) else [value]
                    value = "\n".join(f"{marker}: {name}" if name in marked else name for name in names)
                background = colors[tint if changed else "field"]
                if value and (len(value) > 2048 or value.count("\n") > 20):
                    # Bound the row height while keeping the entire value readable and selectable.
                    cell = ttk.Frame(table)
                    area = tk.Text(cell, width=1, height=8, wrap="word", padx=10, pady=8, relief="flat",
                                   background=background, foreground=colors["text"])
                    self.app.set_text(area, value)
                    bar = ttk.Scrollbar(cell, orient="vertical", command=area.yview)
                    area.configure(yscrollcommand=bar.set)
                    bar.pack(side="right", fill="y")
                    area.pack(side="left", fill="both", expand=True)
                    for gesture in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
                        area.bind(gesture, scroll_value)
                else:
                    cell = ttk.Label(table, text=value or "(empty)", background=background,
                                     anchor="nw", justify="left", padding=(10, 8), wraplength=210)
                    cells.append(cell)
                cell.grid(row=index, column=column, sticky="nsew", padx=(0, 1), pady=(0, 1))

        def resize(event):
            canvas.itemconfigure(table_id, width=event.width)
            for cell in cells:
                cell.configure(wraplength=max(1, (event.width - field_width) // 2 - 22))

        canvas.bind("<Configure>", resize)
        table.bind("<Configure>", lambda _event: canvas.configure(scrollregion=canvas.bbox("all")))
        window.bind("<MouseWheel>", lambda event: canvas.yview_scroll(-1 if event.delta > 0 else 1, "units"))
        window.bind("<Button-4>", lambda _event: canvas.yview_scroll(-1, "units"))
        window.bind("<Button-5>", lambda _event: canvas.yview_scroll(1, "units"))
        window.bind("<Prior>", lambda _event: canvas.yview_scroll(-1, "pages"))
        window.bind("<Next>", lambda _event: canvas.yview_scroll(1, "pages"))
        window.bind("<Escape>", lambda _event: finish())
        window.protocol("WM_DELETE_WINDOW", finish)
        frame.bind("<Configure>", lambda event: heading.configure(wraplength=event.width - 32))
        window.grab_set()
        cancel.focus_set()

    def export(self) -> None:
        """Export a ZIP or detached directory to a new destination."""
        row = self.selected()
        if not row:
            return
        select = simpledialog.askstring("Export format", "Enter zip or directory", initialvalue="zip", parent=self.app.root)
        if select == "zip":
            target = filedialog.asksaveasfilename(parent=self.app.root, defaultextension=".zip",
                                                  initialfile=f"{row['blueprint_id']}-{row['version']}.zip")
        elif select == "directory":
            parent = filedialog.askdirectory(parent=self.app.root)
            name = simpledialog.askstring("New export folder", "Folder name", initialvalue=row["blueprint_id"], parent=self.app.root) if parent else None
            if name and Path(name).name != name:
                raise StudioError(2, "export-folder", "Enter one new folder name.")
            target = str(Path(parent) / name) if name else None
        else:
            return
        if target:
            self.app.work("Exporting detached package", lambda: self.studio.export(row["blueprint_id"], row["version"], Path(target), select),
                          lambda report: self.app.detail("Package exported", report))

    def compare(self) -> None:
        """Compare versions by inventory and optionally the selected file's text."""
        row = self.selected()
        if not row:
            return
        older = simpledialog.askstring("Compare versions", f"Compare {row['version']} to earlier version", parent=self.app.root)
        if older:
            path = self.files.selection()[0] if self.files.selection() else None
            self.app.work("Comparing versions", lambda: self.repository.compare(row["blueprint_id"], older, row["version"], path),
                          lambda value: self.app.detail("Blueprint differences", value))

    def verify(self) -> None:
        """Preview the exact native checks and start them only after affirmative approval."""
        row = self.selected()
        if not row:
            return
        key, version = row["blueprint_id"], row["version"]

        def approved():
            self.app.start("Verifying blueprint", lambda cancel, notify: self.studio.verification.verify(
                key, version, allow_execute=True, cancel=cancel, notify=notify), result)

        def result(value):
            self.app.detail("Native verification result", value)
            self.load_selected()

        self.app.work("Resolving native verification plan", lambda: self.studio.verification.preview(key, version),
                      lambda value: self.app.detail("Review exact native verification commands", value, approval=("Run these checks", approved)))

    def certify(self) -> None:
        """Show actual required coverage and offer approval only when it is complete."""
        row = self.selected()
        if not row:
            return
        key, version = row["blueprint_id"], row["version"]

        def coverage():
            info = self.repository.describe(key, version)
            _, package = self.repository.snapshot(key, version)
            passed = {}
            for entry in info["evidence"]:
                if entry["status"] != "passed" or entry["target_platform"] in passed:
                    continue
                try:
                    validate_passing(self.repository.evidence(entry["verification_id"]), package)
                except StudioError:
                    continue
                passed[entry["target_platform"]] = entry["verification_id"]
            required = set(info["manifest"]["target_platforms"])
            return {"digest": info["digest"], "required_platforms": sorted(required), "evidence": passed,
                    "missing_platforms": sorted(required - passed.keys())}

        def approve():
            owner = self.app.operator("Certify blueprint")
            if owner:
                self.app.work("Certifying blueprint", lambda: self.studio.verification.certify(key, version, confirm=True, operator=owner),
                              lambda result: (self.app.detail("Certificate issued", result), self.refresh()))

        self.app.work("Checking certification coverage", coverage, lambda value: self.app.detail(
            "Certification evidence", value, approval=None if value["missing_platforms"] else ("Approve certification", approve)))

    def lifecycle(self, action: str) -> None:
        """Require separate confirmation and operator identity for lifecycle changes."""
        row = self.selected()
        if not row:
            return
        summary = {"action": action, "blueprint": row["blueprint_id"], "version": row["version"], "digest": row["digest"]}
        if action == "delete":
            summary["effect"] = "Export a backup before deleting the version. Historical jobs retain metadata but cannot regenerate from this snapshot."
        if action == "deactivate" and not row["active"]:
            raise StudioError(4, "active-selection", "Select the current active version to deactivate it.")

        def approved():
            owner = self.app.operator(f"{action.capitalize()} version")
            if owner:
                version = None if action == "deactivate" else row["version"]
                self.app.work(f"Applying {action}", lambda: self.studio.lifecycle(action, row["blueprint_id"], version,
                              confirm=True, operator=owner), lambda _: self.refresh())

        self.app.detail("Confirm library change", summary, approval=(action.capitalize(), approved))

    def _evidence_id(self) -> int | None:
        current = self.current or {}
        records = current.get("evidence", [])
        return simpledialog.askinteger("Verification evidence", "Verification ID from the selected version's evidence list",
                                       initialvalue=records[0]["verification_id"] if records else None, minvalue=1, parent=self.app.root)

    def show_evidence(self) -> None:
        """Display full bounded diagnostics from a selected verification run."""
        if identifier := self._evidence_id():
            self.app.work("Reading verification report", lambda: self.repository.evidence(identifier),
                          lambda value: self.app.detail("Verification report", value))

    def export_evidence(self) -> None:
        """Export one recorded verification to a portable evidence envelope."""
        if identifier := self._evidence_id():
            path = filedialog.asksaveasfilename(parent=self.app.root, defaultextension=".json", initialfile="evidence.json")
            if path:
                self.app.work("Exporting evidence", lambda: self.studio.verification.export(identifier, Path(path)),
                              lambda value: self.app.detail("Evidence exported", value))

    def import_evidence(self) -> None:
        """Import an owner-attested report only after review and explicit authorization."""
        path = filedialog.askopenfilename(parent=self.app.root, filetypes=[("Evidence JSON", "*.json")])
        if not path:
            return
        from .domain import read_json
        from .filesystem import checked_path
        from .verification import MAX_REPORT

        def approved():
            owner = self.app.operator("Attest external verification evidence")
            if owner:
                self.app.work("Importing external evidence", lambda: self.studio.verification.import_report(
                    Path(path), confirm=True, operator=owner), lambda value: (self.app.detail("Evidence imported", value), self.load_selected()))

        self.app.work("Reading external evidence", lambda: read_json(checked_path(Path(path).absolute()), maximum=MAX_REPORT + 4096),
                      lambda value: self.app.detail("Review external evidence attestation", value, approval=("Approve evidence import", approved)))
