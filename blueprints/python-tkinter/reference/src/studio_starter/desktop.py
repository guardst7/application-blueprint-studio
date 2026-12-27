"""Reusable Tk widgets and styles. Call these APIs on the Tk thread."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
import tkinter as tk
from tkinter import font, ttk

XS, SM, MD, LG, XL = 4, 8, 12, 16, 24
PREFERENCES = {"System": "system", "Light": "light", "Dark": "dark"}

PALETTES = {
    "light": {
        "canvas": "#f2f5f8", "panel": "#ffffff", "nav": "#e7edf3",
        "text": "#142437", "muted": "#485d73", "border": "#8094a8",
        "line": "#cbd6e1", "accent": "#00645f", "on_accent": "#ffffff",
        "hover": "#e5edf5", "selected": "#d4eae7", "focus": "#104fb3",
        "error": "#a42338", "on_error": "#ffffff",
    },
    "dark": {
        "canvas": "#141e2a", "panel": "#1e2b3a", "nav": "#192635",
        "text": "#eef4fb", "muted": "#b9c8d8", "border": "#8498af",
        "line": "#3f5268", "accent": "#89e1d3", "on_accent": "#0b2624",
        "hover": "#32455a", "selected": "#274d4d", "focus": "#a6c7ff",
        "error": "#ffadba", "on_error": "#42131a",
    },
}


class Theme:
    """Own a root's named fonts, ttk styles and palette for classic Tk widgets."""

    def __init__(self, root: tk.Tk, preference: str) -> None:
        self.root = root
        self.style = ttk.Style(root)
        default = font.nametofont("TkDefaultFont", root)
        size = abs(default.cget("size"))
        family = default.cget("family")
        self.body = font.Font(root=root, family=family, size=size)
        self.heading = font.Font(root=root, family=family, size=size + 11, weight="bold")
        self.section = font.Font(root=root, family=family, size=size + 1, weight="bold")
        self.metric = font.Font(root=root, family=family, size=size + 13, weight="bold")
        self._texts: set[tk.Text] = set()
        self.apply(preference)

    def _system_scheme(self) -> str:
        # Tk 8.6 exposes native window colors on Windows, but no portable
        # desktop theme API. Evaluate Tk's available color when applying System.
        if self.root.tk.call("tk", "windowingsystem") == "win32":
            red, green, blue = self.root.winfo_rgb("SystemWindow")
            if (0.2126 * red + 0.7152 * green + 0.0722 * blue) < 32768:
                return "dark"
        return "light"

    def apply(self, preference: str) -> None:
        """Apply a stored preference immediately, including to existing Text widgets."""
        self.scheme = self._system_scheme() if preference == "system" else preference
        p = self.palette = PALETTES[self.scheme]
        s = self.style
        s.theme_use("clam")
        self.root.configure(background=p["canvas"])
        s.configure(".", font=self.body, background=p["canvas"], foreground=p["text"],
                    bordercolor=p["line"], lightcolor=p["line"], darkcolor=p["line"],
                    troughcolor=p["nav"], focuscolor=p["focus"], arrowcolor=p["text"])
        s.configure("Nav.TFrame", background=p["nav"])
        s.configure("Panel.TFrame", background=p["panel"], bordercolor=p["line"],
                    borderwidth=1, relief="solid")
        s.configure("Toolbar.TFrame", background=p["panel"])
        s.configure("TLabel", foreground=p["text"], background=p["canvas"])
        s.configure("Title.TLabel", font=self.heading)
        s.configure("Muted.TLabel", foreground=p["muted"])
        s.configure("Brand.TLabel", font=self.section, background=p["nav"])
        s.configure("Panel.TLabel", background=p["panel"])
        s.configure("PanelTitle.TLabel", background=p["panel"], font=self.section)
        s.configure("PanelMuted.TLabel", foreground=p["muted"], background=p["panel"])
        s.configure("Metric.TLabel", background=p["panel"], font=self.metric)
        s.configure("Field.TLabel", font=self.section)
        s.configure("Error.TLabel", foreground=p["error"])
        s.configure("TButton", padding=(MD, SM), background=p["panel"], bordercolor=p["border"])
        s.configure("Primary.TButton", background=p["accent"], foreground=p["on_accent"], bordercolor=p["accent"])
        s.configure("Danger.TButton", background=p["error"], foreground=p["on_error"], bordercolor=p["error"])
        s.configure("Nav.TButton", background=p["nav"], bordercolor=p["nav"], anchor="w")
        s.configure("Current.Nav.TButton", background=p["selected"], bordercolor=p["accent"], font=self.section)
        for name, normal, hover, ink in (
            ("TButton", p["panel"], p["hover"], p["text"]),
            ("Primary.TButton", p["accent"], p["selected"], p["on_accent"]),
            ("Danger.TButton", p["error"], p["hover"], p["on_error"]),
            ("Nav.TButton", p["nav"], p["hover"], p["text"]),
            ("Current.Nav.TButton", p["selected"], p["hover"], p["text"]),
        ):
            s.map(name, background=[("disabled", p["nav"]), ("pressed", p["selected"]), ("active", hover), ("!active", normal)],
                  foreground=[("disabled", p["muted"]), ("pressed", p["text"]), ("active", p["text"]), ("!active", ink)],
                  bordercolor=[("focus", p["focus"])])
        for name in ("TEntry", "TCombobox"):
            s.configure(name, padding=SM, fieldbackground=p["panel"], insertcolor=p["text"], bordercolor=p["border"])
            s.map(name, fieldbackground=[("readonly", p["panel"])],
                  bordercolor=[("focus", p["focus"]), ("invalid", p["error"])],
                  foreground=[("readonly", p["text"])])
        self.root.option_add("*TCombobox*Listbox.background", p["panel"])
        self.root.option_add("*TCombobox*Listbox.foreground", p["text"])
        self.root.option_add("*TCombobox*Listbox.selectBackground", p["accent"])
        self.root.option_add("*TCombobox*Listbox.selectForeground", p["on_accent"])
        s.configure("Treeview", rowheight=self.body.metrics("linespace") + 2 * SM,
                    background=p["panel"], fieldbackground=p["panel"], bordercolor=p["border"])
        s.map("Treeview", foreground=[("selected", p["on_accent"])],
              background=[("selected", p["accent"])], bordercolor=[("focus", p["focus"])])
        s.configure("Treeview.Heading", background=p["nav"], foreground=p["text"], font=self.section, padding=SM)
        s.map("Treeview.Heading", background=[("active", p["nav"])])
        s.configure("TScrollbar", background=p["hover"], bordercolor=p["line"])
        s.map("TScrollbar", background=[("active", p["border"])])
        for widget in self._texts:
            self._paint_text(widget)

    def _paint_text(self, widget: tk.Text) -> None:
        p = self.palette
        widget.configure(background=p["panel"], foreground=p["text"], insertbackground=p["text"],
                         selectbackground=p["accent"], selectforeground=p["on_accent"],
                         highlightbackground=p["border"], highlightcolor=p["focus"])

    def text(self, parent: tk.Misc, *, height: int = 6, name: str = "text_area") -> tuple[ttk.Frame, tk.Text]:
        """Return a scrollable, themed Text; Tab moves focus and Ctrl+Tab inserts a tab."""
        frame = ttk.Frame(parent)
        area = tk.Text(frame, name=name, wrap="word", height=height, width=28, font=self.body,
                       relief="flat", borderwidth=0, highlightthickness=2, padx=SM, pady=SM, takefocus=True)
        bar = ttk.Scrollbar(frame, orient="vertical", command=area.yview)
        area.configure(yscrollcommand=bar.set)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)
        area.grid(row=0, column=0, sticky="nsew")
        bar.grid(row=0, column=1, sticky="ns")

        def traverse(direction: int) -> str:
            target = area.tk_focusNext() if direction == 1 else area.tk_focusPrev()
            if target is not None:
                target.focus_set()
            return "break"

        def insert_tab(_event: tk.Event) -> str:
            area.insert("insert", "\t")
            return "break"

        area.bind("<Tab>", lambda _: traverse(1))
        area.bind("<Shift-Tab>", lambda _: traverse(-1))
        area.bind("<ISO_Left_Tab>", lambda _: traverse(-1))
        area.bind("<Control-Tab>", insert_tab)
        self._paint_text(area)
        self._texts.add(area)
        area.bind("<Destroy>", lambda _: self._texts.discard(area))
        return frame, area


class Shell:
    """Host app-supplied pages, global navigation and action feedback."""

    def __init__(self, root: tk.Tk, name: str, pages: Mapping[str, Callable[[], None]]) -> None:
        self.root = root
        self.pages = dict(pages)
        self.buttons: dict[str, ttk.Button] = {}
        self.page = ""
        root.title(name)
        root.columnconfigure(1, weight=1)
        root.rowconfigure(0, weight=1)

        nav = ttk.Frame(root, style="Nav.TFrame", padding=(MD, XL))
        nav.grid(row=0, column=0, sticky="nsew")
        ttk.Label(nav, text=name, style="Brand.TLabel", wraplength=144).pack(
            fill="x", padx=SM, pady=(0, XL))

        menu = tk.Menu(root)
        navigate = tk.Menu(menu, tearoff=False)
        for index, label in enumerate(self.pages, 1):
            action = lambda key=label: self.open(key)
            button = ttk.Button(nav, text=label, command=action, style="Nav.TButton", width=16)
            button.pack(fill="x", pady=(0, XS))
            self.buttons[label] = button
            accelerator = f"Alt+{index}" if index <= 9 else ""
            if accelerator:
                root.bind(f"<Alt-Key-{index}>", lambda _, key=label: self.open(key))
            navigate.add_command(label=label, command=action, accelerator=accelerator)
        menu.add_cascade(label="Navigate", menu=navigate)
        menu.add_command(label="Exit", command=root.destroy, accelerator="Ctrl+Q")
        root.configure(menu=menu)
        root.bind("<Control-q>", lambda _: root.destroy())
        root.bind("<F6>", self._toggle_focus)

        self.content = ttk.Frame(root, padding=(XL, LG, XL, MD))
        self.content.grid(row=0, column=1, sticky="nsew")
        self.status = tk.StringVar(root)
        status = ttk.Frame(root, padding=(LG, SM), style="Toolbar.TFrame")
        status.grid(row=1, column=0, columnspan=2, sticky="ew")
        ttk.Label(status, textvariable=self.status, style="Panel.TLabel").pack(anchor="w")

    def open(self, label: str) -> None:
        """Replace the page, mark the current destination and focus its navigation button."""
        for child in self.content.winfo_children():
            child.destroy()
        if self.page:
            self.buttons[self.page].configure(style="Nav.TButton")
        self.page = label
        self.buttons[label].configure(style="Current.Nav.TButton")
        self.status.set(f"{label} opened")
        self.pages[label]()
        self.buttons[label].focus_set()

    def _toggle_focus(self, _event: tk.Event) -> str:
        focused = self.root.focus_get()
        target = self.content.tk_focusNext()
        if (focused is not None and str(focused).startswith(f"{self.content}.")
                or target is None or not str(target).startswith(f"{self.content}.")):
            target = self.buttons[self.page]
        target.focus_set()
        return "break"


def heading(parent: tk.Misc, title: str, subtitle: str = "") -> None:
    """Add a page title and optional context; wrap the context with the workspace."""
    frame = ttk.Frame(parent)
    frame.pack(fill="x", pady=(0, LG))
    ttk.Label(frame, text=title, style="Title.TLabel").pack(anchor="w")
    if subtitle:
        label = ttk.Label(frame, text=subtitle, style="Muted.TLabel", justify="left", wraplength=510)
        label.pack(anchor="w", pady=(XS, 0))
        frame.bind("<Configure>", lambda event: label.configure(wraplength=max(event.width, 1)))


class Toolbar(ttk.Frame):
    """Lay out related actions in order, with one optional primary action."""

    def add(self, label: str, command: Callable[[], object], *, primary: bool = False) -> ttk.Button:
        """Append a labeled button and return it for state or shortcut management."""
        button = ttk.Button(self, text=label, command=command, style="Primary.TButton" if primary else "TButton")
        button.pack(side="left", padx=(0, SM))
        return button


def card(parent: tk.Misc, title: str, *, detail: str = "", value: str = "") -> ttk.Frame:
    """Create an unpacked panel for a section or a dashboard metric."""
    panel = ttk.Frame(parent, style="Panel.TFrame", padding=LG)
    ttk.Label(panel, text=title, style="PanelTitle.TLabel").pack(anchor="w")
    if value:
        ttk.Label(panel, text=value, style="Metric.TLabel").pack(anchor="w", pady=(XS, 0))
    if detail:
        label = ttk.Label(panel, text=detail, style="PanelMuted.TLabel", justify="left", wraplength=320)
        label.pack(anchor="w", pady=(SM, 0))
        panel.bind("<Configure>", lambda event: label.configure(wraplength=max(event.width - 2 * LG, 1)))
    return panel


def labeled_input(parent: tk.Misc, label: str, control: tk.Widget) -> ttk.Label:
    """Return a visible label that moves focus to its control when clicked."""
    caption = ttk.Label(parent, text=label, style="Field.TLabel")
    caption.bind("<Button-1>", lambda _: control.focus_set())
    return caption


@dataclass(frozen=True)
class Column:
    """Table column ID, visible heading and preferred width in pixels."""

    key: str
    title: str
    width: int


@dataclass(frozen=True)
class Row:
    """Stable item ID, displayed values and optional additional search text."""

    key: str
    values: tuple[str, ...]
    search_text: str = ""


class DataTable(ttk.Frame):
    """A searchable, single-selection table with keyboard and empty-state actions."""

    def __init__(self, parent: tk.Misc, columns: Iterable[Column], *, search_label: str,
                 empty: tuple[str, str], empty_action: tuple[str, Callable[[], object]] | None = None,
                 on_select: Callable[[str | None], None], on_open: Callable[[], object],
                 sortable: bool = False) -> None:
        super().__init__(parent)
        self._rows: tuple[Row, ...] = ()
        self._on_select = on_select
        self._selection: str | None = None
        self._empty = empty
        self._sort_index: int | None = None
        self._descending = False
        self.query = tk.StringVar(self)
        bar = ttk.Frame(self)
        bar.pack(fill="x", pady=(0, SM))
        self.search = ttk.Entry(bar, name="search", textvariable=self.query, width=21)
        labeled_input(bar, search_label, self.search).pack(side="left", padx=(0, SM))
        self.search.pack(side="left", fill="x", expand=True)
        self.clear_button = ttk.Button(bar, text="Clear", command=self.clear)
        self.clear_button.pack(side="left", padx=(SM, 0))

        self.count = tk.StringVar(self)
        ttk.Label(self, textvariable=self.count, style="Muted.TLabel").pack(anchor="w", pady=(0, SM))
        body = ttk.Frame(self)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=1)
        self._columns = tuple(columns)
        self.tree = ttk.Treeview(body, name="results", columns=[column.key for column in self._columns],
                                 show="headings", selectmode="browse", height=5)
        for index, column in enumerate(self._columns):
            self.tree.heading(column.key, text=column.title)
            if sortable:
                self.tree.heading(column.key, command=lambda column_index=index: self.sort_by(column_index))
            self.tree.column(column.key, width=column.width, minwidth=column.width, stretch=True)
        self.tree.grid(sticky="nsew")
        vertical = ttk.Scrollbar(body, orient="vertical", command=self.tree.yview)
        horizontal = ttk.Scrollbar(body, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")

        self.empty_panel = card(body, "")
        self.empty_title = self.empty_panel.winfo_children()[0]
        self.empty_detail = ttk.Label(self.empty_panel, style="PanelMuted.TLabel", justify="left", wraplength=225)
        self.empty_detail.pack(anchor="w", pady=(XS, SM))
        self.empty_action = ttk.Button(self.empty_panel, command=empty_action[1], text=empty_action[0]) if empty_action else None
        self.empty_clear = ttk.Button(self.empty_panel, text="Clear search", command=self.clear)
        self.empty_panel.grid(row=0, column=0, columnspan=2, rowspan=2, sticky="nsew")
        self.empty_panel.grid_remove()

        self.query.trace_add("write", lambda *_: self._render(self.selection))
        self.search.bind("<Escape>", lambda _: self.clear())
        self.tree.bind("<<TreeviewSelect>>", lambda _: self._notify())
        self.tree.bind("<Return>", lambda _: on_open() if self.selection else None)
        self.tree.bind("<Down>", lambda _: self._start_selection(0))
        self.tree.bind("<Up>", lambda _: self._start_selection(-1))

        def open_row(event: tk.Event) -> str | None:
            if self.tree.identify_region(event.x, event.y) == "cell":
                self.tree.selection_set(self.tree.identify_row(event.y))
                on_open()
                return "break"
            return None

        self.tree.bind("<Double-1>", open_row)

    def _start_selection(self, index: int) -> str | None:
        rows = self.tree.get_children()
        if rows and self.selection is None:
            key = rows[index]
            self.tree.focus(key)
            self.tree.selection_set(key)
            self.tree.see(key)
            return "break"
        return None

    @property
    def selection(self) -> str | None:
        """Return the selected stable ID, if any."""
        selected = self.tree.selection()
        return selected[0] if selected else None

    def clear(self) -> None:
        """Reset the filter and return focus to its entry."""
        self.query.set("")
        self.search.focus_set()

    @property
    def visible_keys(self) -> tuple[str, ...]:
        """Return the filtered row IDs in their displayed order."""
        return self.tree.get_children()

    def sort_by(self, index: int) -> None:
        """Sort by a zero-based column index, reversing the current column on repetition."""
        self._descending = index == self._sort_index and not self._descending
        self._sort_index = index
        for current, column in enumerate(self._columns):
            arrow = (" ▼" if self._descending else " ▲") if current == index else ""
            self.tree.heading(column.key, text=column.title + arrow)
        self._render(self.selection)

    def set_rows(self, rows: Iterable[Row], selected: str | None = None) -> None:
        """Replace backing rows and keep a visible selection by stable ID."""
        self._rows = tuple(rows)
        self._render(selected if selected is not None else self.selection)

    def _notify(self) -> None:
        selected = self.selection
        if selected != self._selection:
            self._selection = selected
            self._on_select(selected)

    def _render(self, selected: str | None) -> None:
        query = self.query.get().strip().casefold()
        rows = [row for row in self._rows
                if not query or any(query in value.casefold() for value in (*row.values, row.search_text))]
        index = self._sort_index
        if index is not None:
            rows.sort(key=lambda row: row.values[index].casefold(), reverse=self._descending)
        self.tree.delete(*self.tree.get_children())
        for row in rows:
            self.tree.insert("", "end", iid=row.key, values=row.values)
        if selected and self.tree.exists(selected):
            self.tree.selection_set(selected)
            self.tree.focus(selected)
            self.tree.see(selected)
        self.count.set(f"{len(rows)} of {len(self._rows)} shown" if query else f"{len(rows)} shown")
        self.clear_button.state(["!disabled" if self.query.get() else "disabled"])
        self.tree.configure(takefocus=bool(rows))
        if rows:
            self.empty_panel.grid_remove()
        else:
            if self.empty_action is not None:
                self.empty_action.pack_forget()
            self.empty_clear.pack_forget()
            title, detail = ("No matching results", "Try a different search or clear the filter.") if query else self._empty
            self.empty_title.configure(text=title)
            self.empty_detail.configure(text=detail)
            action = self.empty_clear if query else self.empty_action
            if action is not None:
                action.pack(anchor="w")
            self.empty_panel.grid()
        self._notify()


@dataclass(frozen=True)
class Field:
    """A form field's key, visible label, optional help and input type."""

    key: str
    label: str
    help: str = ""
    required: bool = False
    multiline: bool = False
    choices: tuple[str, ...] | None = None


class _Modal(tk.Toplevel):
    def __init__(self, parent: tk.Tk, title: str) -> None:
        super().__init__(parent)
        self.withdraw()
        self.title(title)
        self.transient(parent)
        self.previous_focus = parent.focus_get()
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda _: self.close())

    def show(self, first: tk.Widget) -> None:
        """Open within the app, take the modal grab and focus the chosen control."""
        self.update_idletasks()
        parent = self.master
        x = parent.winfo_rootx() + max(0, (parent.winfo_width() - self.winfo_reqwidth()) // 2)
        y = parent.winfo_rooty() + max(0, (parent.winfo_height() - self.winfo_reqheight()) // 2)
        self.geometry(f"+{x}+{y}")
        self.deiconify()
        self.wait_visibility()
        self.grab_set()
        first.focus_set()

    def close(self) -> None:
        """Close the dialog and restore focus if its opener still exists."""
        self.destroy()
        if self.previous_focus is not None and self.previous_focus.winfo_exists():
            self.previous_focus.focus_set()


class FormDialog(_Modal):
    """Render app-supplied fields and validation with consistent Save and Cancel actions."""

    def __init__(self, parent: tk.Tk, theme: Theme, title: str, fields: Iterable[Field],
                 values: Mapping[str, str], *, validate: Callable[[Mapping[str, str]], Mapping[str, str]],
                 submit: Callable[[Mapping[str, str]], str | None], save_label: str = "Save") -> None:
        super().__init__(parent, title)
        self.validate = validate
        self.submit = submit
        self.controls: dict[str, ttk.Entry | tk.Text] = {}
        self.errors: dict[str, tk.StringVar] = {}
        self.bind("<Control-Return>", self._keyboard_save)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        body = ttk.Frame(self, padding=XL)
        body.grid(sticky="nsew")
        body.columnconfigure(0, weight=1)
        ttk.Label(body, text=title, style="Title.TLabel").grid(sticky="w", pady=(0, MD))
        row = 1
        for field in fields:
            if field.multiline:
                frame, control = theme.text(body, height=4, name=field.key)
                control.insert("1.0", values.get(field.key, ""))
                body.rowconfigure(row + 1, weight=1)
            elif field.choices is not None:
                control = ttk.Combobox(body, name=field.key, width=44, values=field.choices, state="readonly")
                frame = control
                control.set(values.get(field.key, ""))
            else:
                control = ttk.Entry(body, name=field.key, width=44)
                frame = control
                control.insert(0, values.get(field.key, ""))
            self.controls[field.key] = control
            control.bind("<Control-Return>", self._keyboard_save)
            label = f"{field.label} (required)" if field.required else field.label
            labeled_input(body, label, control).grid(row=row, sticky="w", pady=(SM, XS))
            frame.grid(row=row + 1, sticky="nsew")
            if field.help:
                ttk.Label(body, text=field.help, style="Muted.TLabel", wraplength=370).grid(
                    row=row + 2, sticky="w", pady=(XS, 0))
            self.errors[field.key] = tk.StringVar(self)
            ttk.Label(body, textvariable=self.errors[field.key], style="Error.TLabel", wraplength=370).grid(
                row=row + 3, sticky="w")
            row += 4
        self.error = tk.StringVar(self)
        ttk.Label(body, textvariable=self.error, style="Error.TLabel", wraplength=370).grid(row=row, sticky="w")
        actions = Toolbar(body)
        actions.grid(row=row + 1, sticky="e", pady=(MD, 0))
        self.cancel_button = actions.add("Cancel", self.close)
        self.save_button = actions.add(save_label, self.save, primary=True)
        self.update_idletasks()
        self.minsize(self.winfo_reqwidth(), self.winfo_reqheight())
        self.show(next(iter(self.controls.values()), self.cancel_button))

    def _keyboard_save(self, _event: tk.Event) -> str:
        self.save()
        return "break"

    def save(self) -> None:
        """Display validation errors in field order or submit the values on the Tk thread."""
        values = {key: control.get("1.0", "end-1c") if isinstance(control, tk.Text) else control.get()
                  for key, control in self.controls.items()}
        errors = self.validate(values)
        self.error.set(errors.get("", ""))
        first_invalid = None
        for key, control in self.controls.items():
            message = errors.get(key, "")
            self.errors[key].set(message)
            if isinstance(control, ttk.Entry):
                control.state(["invalid" if message else "!invalid"])
            if message and first_invalid is None:
                first_invalid = control
        if first_invalid is not None:
            first_invalid.focus_set()
        if not errors:
            failure = self.submit(values)
            if failure:
                self.error.set(failure)
            else:
                self.close()


class ConfirmationDialog(_Modal):
    """Ask for explicit confirmation, with Cancel focused by default."""

    def __init__(self, parent: tk.Tk, title: str, message: str, confirm_label: str,
                 confirm: Callable[[], None], *, destructive: bool = False) -> None:
        super().__init__(parent, title)
        frame = ttk.Frame(self, padding=XL)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text=title, style="Title.TLabel").pack(anchor="w")
        ttk.Label(frame, text=message, wraplength=370, justify="left").pack(anchor="w", pady=(SM, LG))
        actions = Toolbar(frame)
        actions.pack(anchor="e")
        self.cancel_button = actions.add("Cancel", self.close)

        def accept() -> None:
            self.close()
            confirm()

        self.confirm_button = actions.add(confirm_label, accept, primary=True)
        if destructive:
            self.confirm_button.configure(style="Danger.TButton")
        self.resizable(False, False)
        self.show(self.cancel_button)
