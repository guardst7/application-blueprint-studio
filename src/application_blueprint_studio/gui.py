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
from .gui_palettes import PaletteView
from .processes import tool_path
from .studio_colors import studio_colors
from .wizard import Wizard, config_command
from .wizard_result import show_generation_checks

NAVIGATION = ("Home", "Projects", "Blueprint Library", "Color Palette Library", "Settings", "Help")
HEADING = "Application Blueprint Studio"


def _job_status(job: dict) -> str:
    """Display generation review and warning outcomes in project and history lists."""
    return {"review-required": "Awaiting review", "warnings": "Generated with warnings"}.get(
        job.get("verification"), job["status"])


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
        self.current = "Home"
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
        nav = ttk.Frame(root, padding=(12, 12, 10, 10), style="Sidebar.TFrame")
        nav.grid(row=1, column=0, sticky="nsw")
        nav.columnconfigure(0, weight=1)
        self.nav = {}
        for index, label in enumerate(NAVIGATION, 1):
            action = lambda page=label: self.show(page)
            button = ttk.Button(nav, text=label, command=action, style="Navigation.TButton")
            button.grid(row=index, column=0, sticky="ew", pady=(0, 5))
            self.nav[label] = button
            root.bind(f"<Alt-Key-{index}>", lambda _, page=label: self.show(page))
        ttk.Button(nav, text="Exit", command=self.close, style="Navigation.TButton").grid(
            row=len(NAVIGATION) + 1, column=0, sticky="ew", pady=(14, 5))
        root.bind("<Control-q>", lambda _: self.close())
        self.view = ttk.Frame(root, padding=(24, 18, 24, 16))
        self.view.grid(row=1, column=1, sticky="nsew")
        footer = ttk.Frame(root, padding=(12, 6))
        footer.grid(row=2, column=0, columnspan=2, sticky="ew")
        self.status = tk.StringVar(root, value="Ready")
        ttk.Label(footer, textvariable=self.status, wraplength=760).pack(side="left", fill="x", expand=True)
        self.cancel_button = ttk.Button(footer, text="Cancel work", state="disabled", command=self.request_cancel)
        # Shown only while an operation is active.
        self.wizard = Wizard(self)
        self.root.after(40, self.poll)
        if initial:
            self.show("Home")

    def apply_theme(self, preference: str, tokens: dict | None = None) -> None:
        """Apply Studio colors to existing and subsequently created desktop controls."""
        style = ttk.Style(self.root)
        colors = studio_colors(preference, tokens)
        if self.palette == colors:
            return
        previous = self.palette
        # The clam theme honors the shared foreground/background and focus tokens
        # consistently; native themes can silently discard ttk button colors.
        style.theme_use("clam")
        self.palette = colors
        style.configure("TFrame", background=colors["background"])
        style.configure("Sidebar.TFrame", background=colors["sidebar"])
        style.configure("TLabel", background=colors["background"], foreground=colors["text"])
        style.configure("Brand.TLabel", font=("TkDefaultFont", 18, "bold"))
        style.configure("View.TLabel", font=("TkDefaultFont", 16, "bold"))
        style.configure("Heading.TLabel", font=("TkDefaultFont", 11, "bold"))
        style.configure("Muted.TLabel", foreground=colors["muted"])
        style.configure("Primary.TButton", padding=(12, 8), foreground=colors["on_accent"], background=colors["accent"],
                        bordercolor=colors["border"], font=("TkDefaultFont", 10, "bold"))
        style.map("Primary.TButton", foreground=[("disabled", colors["muted"]), ("!disabled", colors["on_accent"])],
                  background=[("disabled", colors["field"]), ("active", colors["hover"]), ("!disabled", colors["accent"])])
        style.configure("TButton", padding=(9, 4), foreground=colors["text"], background=colors["field"],
                        bordercolor=colors["border"], lightcolor=colors["border"], darkcolor=colors["border"])
        style.configure("Navigation.TButton", anchor="w", padding=(10, 7))
        style.configure("TCheckbutton", background=colors["background"], foreground=colors["text"])
        style.map("TCheckbutton", indicatorbackground=[("selected", colors["accent"]), ("!selected", colors["field"])],
                  indicatorforeground=[("selected", colors["on_accent"]), ("!selected", colors["text"])])
        style.configure("Treeview", background=colors["field"], foreground=colors["text"], fieldbackground=colors["field"])
        style.configure("Treeview.Heading", background=colors["sidebar"], foreground=colors["text"], padding=(7, 6))
        style.map("Treeview", background=[("selected", colors["selection"])], foreground=[("selected", colors["on_selection"])])
        style.map("TButton", background=[("active", "!disabled", colors["hover"])],
                  foreground=[("disabled", colors["muted"]), ("active", colors["on_accent"])])
        for name in ("TEntry", "TCombobox"):
            style.configure(name, fieldbackground=colors["field"], foreground=colors["text"],
                            selectbackground=colors["selection"], selectforeground=colors["on_selection"],
                            insertcolor=colors["text"], bordercolor=colors["border"], lightcolor=colors["border"],
                            darkcolor=colors["border"])
            style.map(name, fieldbackground=[("readonly", colors["field"]), ("disabled", colors["sidebar"])],
                      foreground=[("disabled", colors["muted"]), ("readonly", colors["text"])])
        style.configure("TCombobox", background=colors["field"], arrowcolor=colors["text"])
        style.configure("TNotebook", background=colors["background"], bordercolor=colors["border"],
                        lightcolor=colors["border"], darkcolor=colors["border"])
        style.configure("TNotebook.Tab", background=colors["sidebar"], foreground=colors["text"],
                        bordercolor=colors["border"], lightcolor=colors["border"], darkcolor=colors["border"])
        style.map("TNotebook.Tab", background=[("selected", colors["field"]), ("active", colors["sidebar"])])
        for name in ("Vertical.TScrollbar", "Horizontal.TScrollbar"):
            style.configure(name, background=colors["border"], troughcolor=colors["field"], arrowcolor=colors["text"])
            style.map(name, background=[("active", colors["sidebar"])])
        style.configure("TLabelframe", background=colors["background"], foreground=colors["text"],
                        bordercolor=colors["border"], lightcolor=colors["border"], darkcolor=colors["border"])
        style.configure("TLabelframe.Label", background=colors["background"], foreground=colors["text"])
        self.root.configure(background=colors["background"])
        text_colors = dict(background=colors["field"], foreground=colors["text"],
                           selectbackground=colors["selection"], selectforeground=colors["on_selection"])
        for option, value in (("background", colors["field"]), ("foreground", colors["text"]),
                              ("selectBackground", colors["selection"]), ("selectForeground", colors["on_selection"])):
            for class_name in ("Listbox", "Text"):
                self.root.option_add(f"*{class_name}.{option}", value)
        self.root.option_add("*Text.insertBackground", colors["text"])

        def repaint(parent):
            for widget in parent.winfo_children():
                if isinstance(widget, tk.Text):
                    role = next((role for role in ("added", "removed")
                                 if widget.cget("background") == previous.get(role)), "field")
                    widget.configure(**{**text_colors, "background": colors[role]}, insertbackground=colors["text"])
                elif isinstance(widget, tk.Listbox):
                    widget.configure(**text_colors)
                elif isinstance(widget, (tk.Canvas, tk.Toplevel)):
                    widget.configure(background=colors["background"])
                repaint(widget)

        repaint(self.root)

    def apply_appearance(self, appearance: tuple[dict, dict[str, dict]]) -> None:
        """Apply the saved Studio preference, falling back to its built-in theme."""
        self.saved_settings, choices = appearance
        selected = self.saved_settings.get("studio_palette")
        tokens = choices.get(selected) if isinstance(selected, str) else None
        self.apply_theme(self.saved_settings.get("theme", "system"), tokens)
        if selected and tokens is None:
            self.status.set("The saved Studio palette is unavailable. Using the built-in theme.")

    def show(self, page: str) -> None:
        """Navigate without waiting for I/O on the Tk event loop."""
        if self.busy:
            return
        self.current = page
        if page == "New Project":
            self.wizard = Wizard(self)
            self.wizard.show()
            return
        self.clear(page)
        if page == "Blueprint Library":
            self.library_view = LibraryView(self)
        elif page == "Color Palette Library":
            self.palette_view = PaletteView(self)
        else:
            {"Home": self.overview, "Projects": self.projects, "Blueprint Library": lambda: LibraryView(self),
             "Generation History": self.history,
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
                       background=self.palette["field"], foreground=self.palette["text"],
                       selectbackground=self.palette["selection"], selectforeground=self.palette["on_selection"])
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
        self.cancel_button.pack(side="right")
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
            self.cancel_button.pack_forget()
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
        """Offer the primary project actions and show real recent generation records."""
        controls = ttk.Frame(self.body)
        controls.pack(fill="x", pady=(0, 9))
        intro = ttk.Frame(self.body)
        intro.pack(fill="x", pady=(0, 20))
        ttk.Label(intro, text="Build your next application", style="Heading.TLabel").pack(anchor="w")
        ttk.Label(intro, text="Start from a verified blueprint or continue with a project you already generated.", style="Muted.TLabel", wraplength=720).pack(anchor="w", pady=(4, 12))
        ttk.Button(controls, text="New Project", style="Primary.TButton", command=lambda: self.show("New Project")).pack(side="left", padx=(0, 8))
        ttk.Button(controls, text="Browse Blueprints", command=lambda: self.show("Blueprint Library")).pack(side="left")
        section = ttk.Frame(self.body)
        section.pack(fill="x", pady=(8, 7))
        ttk.Label(section, text="Recent projects", style="Heading.TLabel").pack(side="left")
        ttk.Button(section, text="View all", command=lambda: self.show("Projects")).pack(side="right")
        recent = ttk.Frame(self.body)
        recent.pack(fill="both", expand=True)
        table = self.table(recent, ("Project", "Blueprint", "Status", "Last activity (UTC)"), (240, 170, 120, 185))

        def fetch():
            appearance = self.studio.appearance()
            self.studio.generation.recover()
            return self.studio.application.jobs()[:8], appearance

        def ready(result):
            jobs, appearance = result
            self.apply_appearance(appearance)
            for job in jobs:
                table.insert("", "end", iid=job["job_id"], values=(Path(job["destination_path"]).name,
                             job["blueprint_key"], job["status"], job["updated_at"][:19]))
            if not jobs:
                table.master.destroy()
                empty = ttk.Frame(recent, padding=(18, 18), style="Sidebar.TFrame")
                empty.pack(fill="x", anchor="n")
                ttk.Label(empty, text="No projects yet", style="Heading.TLabel").pack(anchor="w")
                ttk.Label(empty, text="Import a blueprint, then create a project from a certified version.", style="Muted.TLabel").pack(anchor="w", pady=(4, 10))
                ttk.Button(empty, text="Browse Blueprints", command=lambda: self.show("Blueprint Library")).pack(anchor="w")

        table.bind("<Double-1>", lambda _: self.show_job(table.selection()[0]) if table.selection() else None)
        self.work("Checking workspace", fetch, ready)

    def projects(self) -> None:
        """List real generated project records and expose supported open/details actions."""
        bar = ttk.Frame(self.body)
        bar.pack(fill="x", pady=(0, 8))
        ttk.Button(bar, text="New Project", style="Primary.TButton", command=lambda: self.show("New Project")).pack(side="left", padx=(0, 8))
        ttk.Button(bar, text="Generation History", command=lambda: self.show("Generation History")).pack(side="left")
        ttk.Button(bar, text="Refresh", command=lambda: self.show("Projects")).pack(side="left")
        table = self.table(self.body, ("Project", "Blueprint", "Version", "Status", "Last activity (UTC)"), (200, 160, 90, 120, 180))
        def loaded(items):
            for item in items:
                table.insert("", "end", iid=item["job_id"], values=(Path(item["destination_path"]).name,
                    item["blueprint_key"], item["blueprint_version"], _job_status(item), item["updated_at"][:19]))
            if not items:
                ttk.Label(self.body, text="No generated projects yet. Create a project from an available blueprint.", style="Muted.TLabel").pack(anchor="w", pady=10)
        table.bind("<Double-1>", lambda _: self.show_job(table.selection()[0]) if table.selection() else None)
        self.work("Reading projects", self.studio.application.jobs, loaded)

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
                             job["blueprint_key"], job["blueprint_version"], _job_status(job), job["updated_at"][:19]))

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
            result = value["result"] or {}

            def decision(publish: bool) -> None:
                def complete(outcome):
                    window.destroy()
                    self.show(self.current)
                    self.status.set("Project generated with warnings" if publish else "Staged project cancelled")

                self.start("Publishing project" if publish else "Cancelling generation",
                           lambda cancel, notify: self.studio.generation.resolve_review(
                               job, result["review"], publish=publish, cancel=cancel, notify=notify),
                           complete, cancellable=publish)

            def copy_setup():
                filename = filedialog.asksaveasfilename(parent=window, defaultextension=".json", initialfile="setup.json")
                if filename:
                    path = Path(filename)
                    write_new(path, canonical(value["setup"]) + b"\n")
                    self.copy(config_command(self.studio.data, path))

            if result.get("verification") == "review-required" and value["finished_at"] is None:
                ttk.Button(bar, text="Publish with warnings", style="Primary.TButton",
                           command=lambda: decision(True)).pack(side="left", padx=(0, 7))
                ttk.Button(bar, text="Cancel generation", command=lambda: decision(False)).pack(side="left")
            else:
                ttk.Button(bar, text="Save setup and copy CLI command…", command=copy_setup).pack(side="left", padx=(0, 7))
                ttk.Button(bar, text="Open project folder", state="normal" if value["destination_available"] else "disabled",
                           command=lambda: self.open_path(Path(value["destination_path"]))).pack(side="left")
            ttk.Button(bar, text="Close", command=window.destroy).pack(side="right")
            content = self.scroll_form(area) if result.get("checks") else area
            show_generation_checks(self, content, result.get("checks", []), host=result.get("host"))
            self.text(content, value, height=9)

        self.work("Reading job evidence", lambda: self.studio.history(job), ready)

    def settings(self) -> None:
        """Separate ordinary preferences from administrative database operations."""
        body = self.body
        tabs = ttk.Notebook(body)
        tabs.pack(fill="both", expand=True)
        general = ttk.Frame(tabs, padding=12)
        administration = ttk.Frame(tabs, padding=12)
        tabs.add(general, text="General")
        tabs.add(administration, text="Administration")
        ttk.Label(general, text="Appearance and local generation defaults", style="Heading.TLabel").pack(anchor="w", pady=(0, 10))
        ttk.Label(administration, text="Data Management", style="Heading.TLabel").pack(anchor="w")
        ttk.Label(administration, text="Back up and restore each database independently. Restore first preserves the current database when possible.", style="Muted.TLabel", wraplength=690).pack(anchor="w", pady=(4, 10))
        ttk.Label(administration, text=f"Data location: {self.studio.data}", wraplength=690).pack(anchor="w", pady=(0, 9))
        recovery = ttk.LabelFrame(administration, text="Select database", padding=9)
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
        ttk.Button(administration, text="Runtime diagnostics", command=lambda: self.work(
            "Reading runtime diagnostics", self.studio.doctor,
            lambda value: self.detail("Runtime diagnostics", value))).pack(anchor="w", pady=(2, 0))
        preferences = ttk.LabelFrame(general, text="Preferences", padding=9)
        preferences.pack(fill="x")
        preferences.columnconfigure(1, weight=1)
        ttk.Label(preferences, text="Studio color palette").grid(row=0, column=0, sticky="w", padx=(0, 10), pady=3)
        palette_picker = ttk.Combobox(preferences, state="disabled", values=("Built-in theme",))
        palette_picker.current(0)
        palette_picker.grid(row=0, column=1, sticky="ew", pady=3)
        palette_notice = ttk.Label(preferences, style="Muted.TLabel", wraplength=520)
        palette_notice.grid(row=1, column=1, sticky="w", pady=(0, 4))
        palette_ids = [None]

        def refresh_picker(appearance):
            self.apply_appearance(appearance)
            _, choices = appearance
            palette_ids[:] = [None, *choices]
            palette_picker.configure(values=("Built-in theme", *(f"{item['name']} ({key})" for key, item in choices.items())),
                                     state="readonly")
            selected = self.saved_settings.get("studio_palette")
            palette_picker.current(palette_ids.index(selected) if selected in palette_ids else 0)
            if selected and selected not in choices:
                palette_notice.configure(text=f"Saved palette ‘{selected}’ is unavailable. Studio is using the built-in theme.")
            elif not choices:
                palette_notice.configure(text="Import a compatible palette in the Color Palette Library to use it here.")
            else:
                palette_notice.configure(text="Palette changes are saved immediately.")

        def select_palette(_):
            index = palette_picker.current()
            if index < 0:
                return
            choice = palette_ids[index]
            palette_picker.configure(state="disabled")

            def persist_palette():
                self.studio.save_setting("studio_palette", choice)
                return self.studio.appearance(include_choices=True)

            def failed(error):
                palette_picker.configure(state="readonly")
                previous = self.saved_settings.get("studio_palette")
                palette_picker.current(palette_ids.index(previous) if previous in palette_ids else 0)
                self.failure(error)

            self.work("Saving Studio palette", persist_palette, refresh_picker, failed)

        palette_picker.bind("<<ComboboxSelected>>", select_palette)
        fields = {}
        labels = (("theme", "Built-in theme"), ("operator", "Approving operator"), ("repository_parent", "Default repository parent"),
                  ("python", "Approved Python executable"), ("git", "Approved Git executable"))
        for index, (key, label) in enumerate(labels, start=2):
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

        save_button = ttk.Button(general, text="Save preferences", style="Primary.TButton", command=save, state="disabled")
        save_button.pack(anchor="e", pady=8)
        ttk.Button(general, text="Manage Setup Profiles", command=lambda: self.show("Setup Profiles")).pack(anchor="w")
        ttk.Label(administration, text="Version 1 package limits: 20,000 entries, 32 MiB per file, 256 MiB uncompressed.", wraplength=690).pack(anchor="w", pady=(8, 0))
        ttk.Label(administration, text="Generation requires approval of reviewed native commands. Certification requires all declared platform evidence.", wraplength=690).pack(anchor="w", pady=(4, 0))

        def ready(appearance):
            refresh_picker(appearance)
            settings = self.saved_settings
            for key, item in fields.items():
                item.set(settings.get("tool_paths", {}).get(key, "") if key in {"python", "git"} else settings.get(key, "system" if key == "theme" else ""))
            save_button.configure(state="normal")

        self.work("Reading preferences", lambda: self.studio.appearance(include_choices=True), ready,
                  lambda error: self.status.set(str(error)))

    def help(self) -> None:
        """Explain the supported blueprint, project, and recovery workflows."""
        ttk.Label(self.body, text=f"{HEADING} {__version__}", style="Heading.TLabel").pack(anchor="w")
        ttk.Label(self.body, text="Import a portable blueprint package in Blueprint Library. Review it, then run the declared verification checks. Certification and activation are separate owner approved actions.", wraplength=720).pack(anchor="w", pady=(8, 9))
        ttk.Label(self.body, text="Create a project from a certified blueprint. Review its plan and destination before explicitly starting generation. Generated projects are independent of ABS.", wraplength=720).pack(anchor="w", pady=(0, 9))
        ttk.Label(self.body, text="Use Setup Profiles to reuse non secret setup choices. Generation History keeps exact results, including failures and interrupted work.", wraplength=720).pack(anchor="w", pady=(0, 9))
        ttk.Label(self.body, text="If startup or a database check fails, preserve the data directory and use Settings → Administration → Data Management to check, back up, restore, or explicitly initialize a missing database.", wraplength=720).pack(anchor="w", pady=(0, 9))
        ttk.Label(self.body, text="Keyboard: Alt+1 through Alt+7 navigates, Tab moves focus, Enter activates, Escape closes dialogs, and Ctrl+Q exits.", style="Muted.TLabel", wraplength=720).pack(anchor="w", pady=(0, 9))
        docs = Path(__file__).resolve().parent / "resources" / "docs"
        if not docs.is_dir():
            docs = Path(__file__).resolve().parents[2] / "docs"
        tools = ttk.Frame(self.body)
        tools.pack(fill="x", pady=(0, 10))
        for label, filename in (("Operations guide", "OPERATIONS.md"), ("Developer guide", "DEVELOPMENT.md"), ("License notices", "LICENSE-INVENTORY.md")):
            ttk.Button(tools, text=label, command=lambda name=filename: self.open_path(docs / name)).pack(side="left", padx=(0, 7))

    def recovery(self, error) -> None:
        """Keep database administration reachable when normal startup cannot complete."""
        self.current = "Startup recovery"
        self.clear("Startup recovery")
        ttk.Label(self.body, text="ABS could not open the workspace", style="Heading.TLabel").pack(anchor="w")
        ttk.Label(self.body, text=str(error), wraplength=760).pack(anchor="w", pady=(8, 12))
        ttk.Label(self.body, text="Your existing files have been preserved. Review each database before restoring or initializing it.", wraplength=760).pack(anchor="w", pady=(0, 12))
        ttk.Button(self.body, text="Open Data Management", style="Primary.TButton", command=lambda: self.show("Settings")).pack(anchor="w")


def launch(studio: Studio, *, smoke: bool = False, report: Path | None = None) -> int:
    """Start the native desktop or run the install/startup smoke path."""
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        raise StudioError(3, "desktop-display", "A local graphical Tcl/Tk desktop session is required.") from exc
    app = Desktop(root, studio, initial=False)
    app.clear("Starting")
    ttk.Label(app.body, text="Preparing your workspace…", style="Heading.TLabel").pack(anchor="w", pady=(12, 0))
    app.work("Checking application data", studio.startup, lambda _: app.show("Home"), app.recovery)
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
        if app.current == "Startup recovery":
            root.destroy()
            raise StudioError(5, "desktop-smoke", "Startup recovery opened instead of the workspace.")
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
