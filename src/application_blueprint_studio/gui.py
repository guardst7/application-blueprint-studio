"""Native ABS desktop shell. All Tk calls stay on the main thread."""

from __future__ import annotations

from collections.abc import Callable
import json
import os
from pathlib import Path
from queue import Empty, SimpleQueue
import subprocess
import sys
from threading import Event, Thread
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from . import __version__
from .application import Studio
from .domain import StudioError, canonical
from .filesystem import checked_path, write_new
from .gui_library import LibraryView
from .processes import tool_path
from .wizard import Wizard, config_command

NAVIGATION = ("Overview", "New Project", "Blueprint Library", "Setup Profiles", "Generation History", "Settings", "Help")
HEADING = "Application Blueprint Studio"


class Desktop:
    """Coordinate navigation, shared services, and a single cancellable worker."""

    def __init__(self, root: tk.Tk, studio: Studio, *, initial: bool = True) -> None:
        self.root = root
        self.studio = studio
        self.saved_settings = {}
        self.events = SimpleQueue()
        self.busy = False
        self.closing = False
        self.cancel = Event()
        self.current = "Overview"
        self.palette = {}
        self.root.title(HEADING)
        self.root.geometry("1130x740")
        self.root.minsize(860, 585)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.report_callback_exception = self.callback_exception
        self.root.columnconfigure(1, weight=1)
        self.root.rowconfigure(1, weight=1)
        self.apply_theme("system")
        ttk.Label(root, text=HEADING, style="Brand.TLabel", padding=(16, 12)).grid(row=0, column=0, columnspan=2, sticky="ew")
        nav = ttk.Frame(root, padding=(10, 10, 8, 10))
        nav.grid(row=1, column=0, sticky="nsw")
        nav.columnconfigure(0, weight=1)
        self.nav = {}
        menu = tk.Menu(root)
        go = tk.Menu(menu, tearoff=False)
        for index, label in enumerate(NAVIGATION, 1):
            action = lambda page=label: self.show(page)
            button = ttk.Button(nav, text=label, command=action, style="Navigation.TButton")
            button.grid(row=index, column=0, sticky="ew", pady=(0, 5))
            self.nav[label] = button
            go.add_command(label=label, command=action, accelerator=f"Alt+{index}")
            root.bind(f"<Alt-Key-{index}>", lambda _, page=label: self.show(page))
        menu.add_cascade(label="Navigate", menu=go)
        menu.add_command(label="Exit", command=self.close)
        root.configure(menu=menu)
        root.bind("<Control-q>", lambda _: self.close())
        self.view = ttk.Frame(root, padding=(14, 10, 18, 10))
        self.view.grid(row=1, column=1, sticky="nsew")
        footer = ttk.Frame(root, padding=(12, 6))
        footer.grid(row=2, column=0, columnspan=2, sticky="ew")
        self.status = tk.StringVar(root, value="Ready")
        ttk.Label(footer, textvariable=self.status, wraplength=760).pack(side="left", fill="x", expand=True)
        self.cancel_button = ttk.Button(footer, text="Cancel work", state="disabled", command=self.request_cancel)
        self.cancel_button.pack(side="right")
        self.wizard = Wizard(self)
        self.root.after(40, self.poll)
        if initial:
            self.show("Overview")

    def apply_theme(self, preference: str) -> None:
        """Apply an accessible light or dark palette, with a native system fallback."""
        style = ttk.Style(self.root)
        if preference == "dark":
            colors = dict(background="#222932", text="#eef4fb", field="#2c3744", accent="#376797")
        else:
            colors = dict(background="#f6f8fa", text="#192632", field="#fff", accent="#225782")
        styles = style.theme_names()
        native = next((name for name in ("vista", "xpnative", "default") if name in styles), "clam")
        style.theme_use(native if preference == "system" else "clam")
        self.palette = colors
        style.configure("TFrame", background=colors["background"])
        style.configure("TLabel", background=colors["background"], foreground=colors["text"])
        style.configure("Brand.TLabel", font=("TkDefaultFont", 18, "bold"))
        style.configure("View.TLabel", font=("TkDefaultFont", 16, "bold"))
        style.configure("Heading.TLabel", font=("TkDefaultFont", 11, "bold"))
        style.configure("TButton", padding=(9, 4), foreground=colors["text"], background=colors["field"])
        style.configure("Navigation.TButton", anchor="w", padding=(10, 7))
        style.configure("TCheckbutton", background=colors["background"], foreground=colors["text"])
        style.configure("Treeview", background=colors["field"], foreground=colors["text"], fieldbackground=colors["field"])
        style.configure("Treeview.Heading", background=colors["background"], foreground=colors["text"])
        style.map("Treeview", background=[("selected", colors["accent"])], foreground=[("selected", "white")])
        style.map("TButton", background=[("active", colors["accent"])], foreground=[("active", "white")])
        style.configure("TEntry", fieldbackground=colors["field"], foreground=colors["text"])
        style.configure("TLabelframe", background=colors["background"], foreground=colors["text"])
        style.configure("TLabelframe.Label", background=colors["background"], foreground=colors["text"])
        self.root.configure(background=colors["background"])

    def show(self, page: str) -> None:
        """Navigate without waiting for I/O on the Tk event loop."""
        if self.busy:
            return
        self.current = page
        if page == "New Project":
            self.wizard.show()
            return
        self.clear(page)
        if page == "Blueprint Library":
            self.library_view = LibraryView(self)
        else:
            {"Overview": self.overview, "Setup Profiles": self.profiles, "Generation History": self.history,
             "Settings": self.settings, "Help": self.help}[page]()

    def clear(self, title: str) -> None:
        """Replace the viewport and establish one common heading for the next screen."""
        for child in self.view.winfo_children():
            child.destroy()
        ttk.Label(self.view, text=title, style="View.TLabel").pack(anchor="w", pady=(0, 12))
        self.body = ttk.Frame(self.view)
        self.body.pack(fill="both", expand=True)

    def text(self, parent, value, *, height: int = 14) -> tk.Text:
        """Show selectable, scrollable read-only output for plans, evidence and file previews."""
        frame = ttk.Frame(parent)
        frame.pack(fill="both", expand=True)
        area = tk.Text(frame, height=height, wrap="word", padx=10, pady=8, relief="solid", borderwidth=1,
                       background=self.palette["field"], foreground=self.palette["text"], selectbackground=self.palette["accent"])
        bar = ttk.Scrollbar(frame, orient="vertical", command=area.yview)
        bar.pack(side="right", fill="y")
        area.pack(side="left", expand=True, fill="both")
        area.configure(yscrollcommand=bar.set)
        self.set_text(area, value)
        return area

    @staticmethod
    def set_text(area: tk.Text, value) -> None:
        """Replace content of a read-only text display."""
        area.configure(state="normal")
        area.delete("1.0", "end")
        area.insert("1.0", value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=2))
        area.configure(state="disabled")

    def table(self, parent, headings: tuple[str, ...], widths: tuple[int, ...], *, height: int = 8) -> ttk.Treeview:
        """Create a keyboard-focusable, scrollable table with stable item IDs."""
        frame = ttk.Frame(parent)
        frame.pack(expand=True, fill="both")
        table = ttk.Treeview(frame, columns=headings, show="headings", selectmode="browse", height=height)
        for heading, width in zip(headings, widths, strict=True):
            table.heading(heading, text=heading)
            table.column(heading, width=width, minwidth=min(75, width))
        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=table.yview)
        table.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        table.pack(side="left", expand=True, fill="both")
        return table

    def scroll_form(self, frame: ttk.Frame) -> ttk.Frame:
        """Keep arbitrary schema-driven form groups usable on smaller windows."""
        panel = ttk.Frame(frame)
        panel.pack(fill="both", expand=True)
        canvas = tk.Canvas(panel, highlightthickness=0, background=self.palette["background"], height=180)
        scrollbar = ttk.Scrollbar(panel, orient="vertical", command=canvas.yview)
        scrollbar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        body = ttk.Frame(canvas)
        inner = canvas.create_window((0, 0), anchor="nw", window=body)
        body.bind("<Configure>", lambda _: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda event: canvas.itemconfigure(inner, width=event.width))
        canvas.configure(yscrollcommand=scrollbar.set)
        return body

    def detail(self, title: str, value, *, approval: tuple[str, Callable] | None = None) -> None:
        """Open a scrollable detail window and an optional explicit approval action."""
        window = tk.Toplevel(self.root)
        window.title(title)
        window.geometry("790x545")
        window.transient(self.root)
        body = ttk.Frame(window, padding=12)
        body.pack(fill="both", expand=True)
        buttons = ttk.Frame(body)
        buttons.pack(side="bottom", fill="x", pady=(8, 0))
        ttk.Button(buttons, text="Close", command=window.destroy).pack(side="right")
        if approval:
            def accept():
                window.destroy()
                approval[1]()

            ttk.Button(buttons, text=approval[0], command=accept).pack(side="left")
        text = self.text(body, value)
        ttk.Button(buttons, text="Copy", command=lambda: self.copy(text.get("1.0", "end-1c"))).pack(side="left", padx=(7, 0))
        window.bind("<Escape>", lambda _: window.destroy())

    def copy(self, value: str) -> None:
        """Copy the explicitly selected text or command."""
        self.root.clipboard_clear()
        self.root.clipboard_append(value)
        self.status.set("Copied to clipboard")

    def open_path(self, path: Path) -> None:
        """Open an existing local folder or documentation file selected by the user."""
        try:
            path = checked_path(path.absolute())
            if os.name == "nt":
                os.startfile(path)
            else:
                opener = tool_path("xdg-open")
                subprocess.Popen([str(opener), str(path)], stdin=subprocess.DEVNULL,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except (OSError, StudioError) as error:
            self.failure(error)

    def start(self, label: str, operation: Callable, done: Callable, failed: Callable | None = None,
              *, cancellable: bool = True) -> None:
        """Schedule one operation with a fresh token and queue progress back to Tk."""
        if self.busy or self.closing:
            self.status.set("Wait for the current operation to finish.")
            return
        self.busy = True
        self.cancel = Event()
        current_cancel = self.cancel
        self.status.set(label)
        self.cancel_button.configure(state="normal" if cancellable else "disabled")
        for button in self.nav.values():
            button.configure(state="disabled")

        def execute():
            try:
                result = operation(current_cancel, lambda progress: self.events.put(("progress", progress, None)))
                self.events.put(("done", result, done))
            except (StudioError, OSError) as exc:
                self.events.put(("error", exc, failed or self.failure))
            except Exception:
                self.events.put(("error", StudioError(5, "internal-error", "The operation failed internally. Check the database and retry."), failed or self.failure))

        Thread(target=execute, name="abs-desktop-worker", daemon=True).start()

    def work(self, label: str, operation: Callable, done: Callable, failed: Callable | None = None) -> None:
        """Run a short or non-cancellable service call outside the event loop."""
        self.start(label, lambda _cancel, _notify: operation(), done, failed, cancellable=False)

    def poll(self) -> None:
        """Only this Tk callback delivers worker results and redraws the interface."""
        while True:
            try:
                kind, value, callback = self.events.get_nowait()
            except Empty:
                break
            if kind == "progress":
                self.status.set(value)
                continue
            self.busy = False
            for button in self.nav.values():
                button.configure(state="normal")
            self.cancel_button.configure(state="disabled")
            if self.closing:
                self.root.destroy()
                return
            self.status.set("Ready" if kind == "done" else "Operation needs attention")
            try:
                callback(value)
            except (OSError, StudioError) as error:
                self.failure(error)
        self.root.after(40, self.poll)

    def request_cancel(self) -> None:
        """Request cancellation without blocking the desktop."""
        self.cancel.set()
        self.status.set("Cancellation requested")
        self.cancel_button.configure(state="disabled")

    def close(self) -> None:
        """Close idle windows or keep processing until an approved cancellation finishes."""
        if not self.busy:
            self.root.destroy()
        elif messagebox.askyesno("Exit", "Request cancellation and close when the operation finishes?", parent=self.root):
            self.closing = True
            self.request_cancel()

    def callback_exception(self, _kind, error, _trace) -> None:
        """Display actionable known exceptions raised on the Tk thread."""
        if isinstance(error, (StudioError, OSError)):
            self.failure(error)
        else:
            self.failure(StudioError(5, "desktop-error", "Desktop action failed. Reload this view and retry."))

    def failure(self, error) -> None:
        """Display stable failure reasons and bounded service evidence."""
        if isinstance(error, StudioError):
            message = str(error)
            value = {"message": message, "code": error.reason, "field": error.field, **error.data}
        else:
            message = "Local I/O failed. Check the selected path and its permissions."
            value = {"message": message, "code": "local-io"}
        self.status.set(message)
        self.detail("Operation needs attention", value)

    def operator(self, title: str) -> str | None:
        """Ask for an explicit owner identity for the selected lifecycle operation."""
        name = simpledialog.askstring(title, "Approving operator", initialvalue=self.saved_settings.get("operator", ""), parent=self.root)
        return name.strip() if name and name.strip() else None

    def overview(self) -> None:
        """Show separate database availability and latest generation outcomes."""
        controls = ttk.Frame(self.body)
        controls.pack(fill="x", pady=(0, 9))
        ttk.Button(controls, text="New Project", command=lambda: self.show("New Project")).pack(side="left", padx=(0, 7))
        ttk.Button(controls, text="Blueprint Library", command=lambda: self.show("Blueprint Library")).pack(side="left", padx=(0, 7))
        ttk.Button(controls, text="Database recovery", command=lambda: self.show("Settings")).pack(side="left")
        availability = ttk.Frame(self.body)
        availability.pack(fill="x", pady=(6, 12))
        table = self.table(self.body, ("Project", "Blueprint", "Status", "Updated (UTC)"), (240, 160, 115, 175))

        def fetch():
            doctor = self.studio.doctor()
            jobs, settings = [], {}
            if doctor["databases"]["application"]["status"] == "available":
                settings = self.studio.application.settings()
                self.studio.generation.recover()
                jobs = self.studio.application.jobs()[:12]
            return doctor, jobs, settings

        def ready(result):
            doctor, jobs, self.saved_settings = result
            self.apply_theme(self.saved_settings.get("theme", "system"))
            for name, item in doctor["databases"].items():
                label = "Operational database" if name == "application" else "Blueprint library"
                status = "Available" if item["status"] == "available" else item["message"]
                ttk.Label(availability, text=f"{label}  ·  {status}", wraplength=720).pack(anchor="w", pady=2)
            for job in jobs:
                table.insert("", "end", iid=job["job_id"], values=(Path(job["destination_path"]).name,
                             job["blueprint_key"], job["status"], job["updated_at"][:19]))
            if not jobs:
                ttk.Label(availability, text="No generation history. Import a blueprint to get started.").pack(anchor="w", pady=(6, 0))

        table.bind("<Double-1>", lambda _: self.show_job(table.selection()[0]) if table.selection() else None)
        self.work("Checking workspace", fetch, ready)

    def profiles(self) -> None:
        """Open, export and explicitly delete named setups."""
        bar = ttk.Frame(self.body)
        bar.pack(fill="x", pady=(0, 8))
        records = {}
        table = self.table(self.body, ("Profile", "Blueprint", "Version"), (260, 230, 100))

        def chosen():
            return records.get(table.selection()[0]) if table.selection() else None

        def open_profile():
            if item := chosen():
                self.wizard.load(item["setup"])

        def save_profile():
            if item := chosen():
                path = filedialog.asksaveasfilename(parent=self.root, defaultextension=".json", initialfile="setup.json")
                if path:
                    self.work("Exporting profile", lambda: self.studio.export_profile(item["name"], Path(path)), lambda value: self.detail("Profile exported", value))

        def delete_profile():
            if (item := chosen()) and messagebox.askyesno("Delete profile", "Delete the selected saved setup?", parent=self.root):
                self.work("Deleting profile", lambda: self.studio.application.delete_profile(item["name"]), lambda _: self.show("Setup Profiles"))

        for text, action in (("Open in wizard", open_profile), ("Export setup…", save_profile), ("Delete…", delete_profile)):
            ttk.Button(bar, text=text, command=action).pack(side="left", padx=(0, 7))
        table.bind("<Double-1>", lambda _: open_profile())

        def loaded(profiles):
            for index, profile in enumerate(profiles):
                identity = str(index)
                records[identity] = profile
                setup = profile["setup"]
                table.insert("", "end", iid=identity, values=(profile["name"], setup["blueprint_id"], setup.get("blueprint_version", "active")))

        self.work("Reading setup profiles", self.studio.application.profiles, loaded)

    def history(self) -> None:
        """Filter persistent history and expose interrupted-job reconciliation."""
        controls = ttk.Frame(self.body)
        controls.pack(fill="x", pady=(0, 8))
        states = ("All", "planned", "generating", "verifying", "publishing", "succeeded", "failed", "cancelled", "interrupted")
        status = ttk.Combobox(controls, values=states, state="readonly", width=14)
        status.current(0)
        status.pack(side="left", padx=(0, 7))
        table = self.table(self.body, ("Project", "Blueprint", "Version", "Status", "Updated (UTC)"), (200, 150, 85, 105, 165))

        def display(result):
            table.delete(*table.get_children())
            for job in result["jobs"]:
                table.insert("", "end", iid=job["job_id"], values=(Path(job["destination_path"]).name,
                             job["blueprint_key"], job["blueprint_version"], job["status"], job["updated_at"][:19]))

        def refresh(_=None):
            state = status.get()
            self.work("Reading generation history", lambda: self.studio.history(status=None if state == "All" else state), display)

        def selected(_=None):
            if table.selection():
                self.show_job(table.selection()[0])

        def recover():
            self.work("Reconciling generation journal", self.studio.generation.recover, lambda _: refresh())

        def clean():
            if table.selection() and messagebox.askyesno("Clean up stage", "Remove the verified owned stage for this job?", parent=self.root):
                job = table.selection()[0]
                self.work("Cleaning stage", lambda: self.studio.generation.clean_interrupted(job), lambda result: self.detail("Stage removed", result))

        status.bind("<<ComboboxSelected>>", refresh)
        table.bind("<Double-1>", selected)
        table.bind("<Return>", selected)
        for label, action in (("Inspect", selected), ("Refresh", refresh), ("Recover interrupted", recover), ("Clean stage…", clean)):
            ttk.Button(controls, text=label, command=action).pack(side="left", padx=(0, 7))
        refresh()

    def show_job(self, job: str) -> None:
        """Inspect exact historical evidence, even if the original version was removed."""
        def ready(value):
            window = tk.Toplevel(self.root)
            window.title("Generation job " + job)
            window.geometry("800x590")
            window.transient(self.root)
            area = ttk.Frame(window, padding=12)
            area.pack(fill="both", expand=True)
            bar = ttk.Frame(area)
            bar.pack(side="bottom", fill="x", pady=(8, 0))
            def copy_setup():
                filename = filedialog.asksaveasfilename(parent=window, defaultextension=".json", initialfile="setup.json")
                if filename:
                    path = Path(filename)
                    write_new(path, canonical(value["setup"]) + b"\n")
                    self.copy(config_command(self.studio.data, path))

            ttk.Button(bar, text="Save setup and copy CLI command…", command=copy_setup).pack(side="left", padx=(0, 7))
            ttk.Button(bar, text="Open project folder", state="normal" if value["destination_available"] else "disabled",
                       command=lambda: self.open_path(Path(value["destination_path"]))).pack(side="left")
            ttk.Button(bar, text="Close", command=window.destroy).pack(side="right")
            self.text(area, value)

        self.work("Reading job evidence", lambda: self.studio.history(job), ready)

    def settings(self) -> None:
        """Expose verified database maintenance and persisted local preferences."""
        body = self.body
        ttk.Label(body, text=str(self.studio.data), wraplength=710).pack(anchor="w", pady=(0, 8))
        recovery = ttk.LabelFrame(body, text="Database maintenance", padding=9)
        recovery.pack(fill="x", pady=(0, 10))
        choice = ttk.Combobox(recovery, values=("application", "blueprints"), state="readonly", width=15)
        choice.current(0)
        choice.pack(side="left", padx=(0, 8))

        def database_action(action: str):
            database = self.studio.databases[choice.get()]
            target = None
            if action == "backup":
                target = filedialog.asksaveasfilename(parent=self.root, defaultextension=".db", initialfile=f"{database.name}-backup.db")
                if not target:
                    return
            if action == "restore":
                target = filedialog.askopenfilename(parent=self.root, filetypes=[("SQLite backup", "*.db"), ("All files", "*")])
                if not target:
                    return
            if action in {"initialize", "migrate", "restore"} and not messagebox.askyesno("Database maintenance", f"{action.capitalize()} the {database.name} database?", parent=self.root):
                return
            function = getattr(database, action)
            self.work(action.capitalize() + " database", lambda: function(Path(target)) if target else function(),
                      lambda value: self.detail("Database maintenance result", value))

        for action in ("check", "initialize", "backup", "restore", "migrate"):
            ttk.Button(recovery, text=action.capitalize(), command=lambda name=action: database_action(name)).pack(side="left", padx=(0, 5))
        preferences = ttk.LabelFrame(body, text="Local preferences", padding=9)
        preferences.pack(fill="x")
        preferences.columnconfigure(1, weight=1)
        fields = {}
        labels = (("theme", "Interface theme"), ("operator", "Approving operator"), ("repository_parent", "Default repository parent"),
                  ("python", "Approved Python executable"), ("git", "Approved Git executable"))
        for index, (key, label) in enumerate(labels):
            ttk.Label(preferences, text=label).grid(row=index, column=0, sticky="w", padx=(0, 10), pady=3)
            variable = tk.StringVar(preferences)
            fields[key] = variable
            if key == "theme":
                control = ttk.Combobox(preferences, textvariable=variable, values=("system", "light", "dark"), state="readonly")
            else:
                control = ttk.Entry(preferences, textvariable=variable)
            control.grid(row=index, column=1, sticky="ew", pady=3)
            if key in {"repository_parent", "python", "git"}:
                def browse(name=key):
                    value = (filedialog.askdirectory(parent=self.root) if name == "repository_parent"
                             else filedialog.askopenfilename(parent=self.root))
                    if value:
                        fields[name].set(value)

                ttk.Button(preferences, text="Browse…", command=browse).grid(row=index, column=2, padx=(6, 0))

        def save():
            values = {key: var.get() for key, var in fields.items()}
            def persist():
                for key in ("theme", "operator", "repository_parent"):
                    if values[key]:
                        self.studio.save_setting(key, values[key])
                tools = {key: values[key] for key in ("python", "git") if values[key]}
                return self.studio.save_setting("tool_paths", tools)

            self.work("Saving preferences", persist, lambda _: self.show("Settings"))

        save_button = ttk.Button(body, text="Save preferences", command=save, state="disabled")
        save_button.pack(anchor="e", pady=8)
        ttk.Label(body, text="Version 1 limits: 20,000 entries, 32 MiB per file, 256 MiB uncompressed per package.", wraplength=690).pack(anchor="w")
        ttk.Label(body, text="Generation requires approval of the reviewed native commands. Certification requires all declared platform evidence.", wraplength=690).pack(anchor="w", pady=(4, 0))

        def ready(settings):
            self.saved_settings = settings
            self.apply_theme(settings.get("theme", "system"))
            for key, item in fields.items():
                item.set(settings.get("tool_paths", {}).get(key, "") if key in {"python", "git"} else settings.get(key, "system" if key == "theme" else ""))
            save_button.configure(state="normal")

        self.work("Reading preferences", self.studio.application.settings, ready,
                  lambda error: self.status.set(str(error)))

    def help(self) -> None:
        """Provide operating help, license links and copyable runtime diagnostics."""
        ttk.Label(self.body, text=f"{HEADING} {__version__}", style="Heading.TLabel").pack(anchor="w")
        ttk.Label(self.body, text="Alt+1 through Alt+7 switch views. Use Tab to move through controls, Enter to select and Ctrl+Q to exit.", wraplength=690).pack(anchor="w", pady=(4, 9))
        ttk.Label(self.body, text="Initialize any missing databases in Settings. Import a reviewed package in the library, verify on each required host, then request certification and activation separately.", wraplength=690).pack(anchor="w", pady=(0, 8))
        docs = Path(__file__).resolve().parent / "resources" / "docs"
        if not docs.is_dir():
            docs = Path(__file__).resolve().parents[2] / "docs"
        tools = ttk.Frame(self.body)
        tools.pack(fill="x", pady=(0, 10))
        for label, filename in (("Operations guide", "OPERATIONS.md"), ("Developer guide", "DEVELOPMENT.md"), ("License notices", "LICENSE-INVENTORY.md")):
            ttk.Button(tools, text=label, command=lambda name=filename: self.open_path(docs / name)).pack(side="left", padx=(0, 7))
        diagnosis = self.text(self.body, "Reading runtime diagnostics…")
        self.work("Reading runtime diagnostics", self.studio.doctor, lambda data: self.set_text(diagnosis, data))


def launch(studio: Studio, *, smoke: bool = False, report: Path | None = None) -> int:
    """Start the native desktop or run the install/startup smoke path."""
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        raise StudioError(3, "desktop-display", "A local graphical Tcl/Tk desktop session is required.") from exc
    app = Desktop(root, studio)
    if not smoke:
        root.mainloop()
        return 0
    from time import monotonic, sleep

    def wait():
        deadline = monotonic() + 20
        while app.busy and monotonic() < deadline:
            root.update()
            sleep(0.01)
        root.update()
        if app.busy or not root.winfo_ismapped():
            raise StudioError(6, "desktop-smoke", "The native desktop worker or main window did not start.")

    try:
        wait()
        diagnostic = studio.doctor()
        for name in NAVIGATION:
            app.nav[name].invoke()
            wait()
            if app.current != name:
                raise StudioError(6, "desktop-smoke", "Desktop navigation did not reach its selected view.")
        result = {"status": "passed", "platform": sys.platform, "tk": str(root.tk.call("info", "patchlevel")),
                  "screens": NAVIGATION, "database_states": diagnostic["databases"]}
        if report is not None:
            write_new(report, canonical(result) + b"\n")
        if sys.stdout is not None:
            print(json.dumps(result))
        return 0
    finally:
        root.destroy()
