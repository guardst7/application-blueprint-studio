"""Desktop library browser with lazy file previews and explicit approvals."""

from __future__ import annotations

from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from .contracts import POLICY
from .domain import StudioError
from .filesystem import SOURCE_ROOT
from .verification import validate_passing


class LibraryView:
    """Maintain one view of the authoritative library with detached operations."""

    def __init__(self, app) -> None:
        self.app = app
        self.studio = app.studio
        self.repository = self.studio.library
        self.rows = {}
        self.current = None
        body = app.body
        top = ttk.Frame(body)
        top.pack(fill="x", pady=(0, 7))
        buttons = (("Import Blueprint…", lambda: self.import_package(False)), ("Import folder…", lambda: self.import_package(True)),
                   ("Export…", self.export), ("Compare…", self.compare), ("Refresh", self.refresh))
        for label, action in buttons:
            ttk.Button(top, text=label, command=action).pack(side="left", padx=(0, 5))
        search = ttk.Frame(body)
        search.pack(fill="x", pady=(0, 7))
        ttk.Label(search, text="Filter versions").pack(side="left", padx=(0, 6))
        self.filter = tk.StringVar(search)
        ttk.Entry(search, textvariable=self.filter, width=24).pack(side="left")
        self.filter.trace_add("write", lambda *_: self.display_versions())
        self.notice = ttk.Label(search, text="", wraplength=390)
        self.notice.pack(side="left", padx=(9, 0))
        self.empty_import_button = ttk.Button(search, text="Import Blueprint…", command=lambda: self.import_package(False))
        split = ttk.Panedwindow(body, orient="vertical")
        split.pack(fill="both", expand=True)
        listing = ttk.Frame(split)
        details = ttk.Frame(split)
        split.add(listing, weight=1)
        split.add(details, weight=2)
        self.table = app.table(listing, ("Blueprint", "Version", "Lifecycle", "Digest"), (190, 80, 110, 250), height=5)
        self.table.bind("<<TreeviewSelect>>", self.load_selected)
        actions = ttk.Frame(details)
        actions.pack(fill="x", pady=(7, 4))
        ttk.Button(actions, text="Verify on this computer…", command=self.verify).pack(side="left")
        self.tabs = ttk.Notebook(details)
        self.tabs.pack(fill="both", expand=True)
        description = ttk.Frame(self.tabs, padding=6)
        files = ttk.Frame(self.tabs, padding=6)
        self.tabs.add(description, text="Overview and evidence")
        self.tabs.add(files, text="File inventory")
        self.description = app.text(description, "Select a version to view its metadata and evidence.", height=9)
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

    def refresh(self, *, imported: str | None = None) -> None:
        """Refresh version metadata without fetching blueprint contents."""
        def ready(items):
            self.rows = {str(item["version_id"]): item for item in items}
            self.notice.configure(text="Versions installed" if items else "Library is empty. Import a package to get started.")
            if imported:
                self.notice.configure(text=f"Imported {imported}. You can now choose it in New Project.")
            if not items:
                self.empty_import_button.pack(side="right")
            else:
                self.empty_import_button.pack_forget()
            self.display_versions()

        def unavailable(error):
            self.notice.configure(text=str(error))
            self.app.set_text(self.description, "Open Settings → Administration → Data Management to check or restore the library database.")

        self.app.work("Reading blueprint inventory", self.repository.versions, ready, unavailable)

    def display_versions(self) -> None:
        """Apply the local filter and retain a previously selected version if visible."""
        selected = self.table.selection()
        query = self.filter.get().casefold().strip()
        self.table.delete(*self.table.get_children())
        for identifier, item in self.rows.items():
            if query and query not in f"{item['blueprint_id']} {item['version']}".casefold():
                continue
            lifecycle = "Active" if item["active"] else "Certified" if item["policy_version"] == POLICY else "Imported"
            self.table.insert("", "end", iid=identifier, values=(item["blueprint_id"], item["version"], lifecycle, item["digest"][:24]))
        if selected and self.table.exists(selected[0]):
            self.table.selection_set(selected[0])
        elif self.table.get_children():
            self.table.selection_set(self.table.get_children()[0])
        else:
            self.current = None
            self.files.delete(*self.files.get_children())

    def selected(self) -> dict | None:
        """Return the selected installed identity or prompt the user to select one."""
        selection = self.table.selection()
        if selection:
            return self.rows.get(selection[0])
        self.app.status.set("Select one installed blueprint version.")
        return None

    def load_selected(self, _=None) -> None:
        """Populate metadata and the file hierarchy without prefetching file blobs."""
        item = self.selected()
        if not item or self.app.busy:
            return

        def ready(value):
            self.current = value
            self.files.delete(*self.files.get_children())
            for path in value["files"]:
                parent, _, name = path["path"].rpartition("/")
                self.files.insert(parent, "end", iid=path["path"], text=name, values=(path["kind"], path["size"]))
            self.app.set_text(self.preview, "Select one file for a bounded preview.")
            self.app.set_text(self.description, {key: entry for key, entry in value.items() if key != "files"})

        self.app.work("Reading version metadata", lambda: self.repository.describe(item["blueprint_id"], item["version"], files=True), ready)

    def inspect(self, _=None) -> None:
        """Read only the selected entry, pairing the preview with its metadata."""
        selection = self.files.selection()
        if not selection or not self.current or self.app.busy:
            return
        path = selection[0]
        key, version = self.current["blueprint_id"], self.current["version"]

        def ready(info):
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
            message = str(error) if isinstance(error, StudioError) else "Check that the selected package is readable and try again."
            self.app.status.set("Blueprint import failed")
            messagebox.showerror("Unable to import blueprint", message, parent=self.app.root)

        self.app.work("Validating and importing blueprint", lambda: self.studio.install(path), imported, failed)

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
