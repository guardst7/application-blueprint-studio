"""Native shell, immutable query controller and coordinated workspace rendering."""

from dataclasses import replace
from datetime import date, datetime, timedelta
import gc
from pathlib import Path
import re
from threading import Event
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from ..application import AnalyticsService, QueryWorker, detail_index, export_csv, preview_csv
from ..domain import ANCHOR, Dimension as D, FilterState, Grain, Metric, Query, Selection, Sort, ViewState
from .controls import RangeSlider, ScrollPage, calendar_popup, choose_many
from .operations import PAGES, aggregate_export, component, kpis, records_table, selection
from .theme import Palettes, install
from .visual_data import Kind as K, Table
from .visuals import figure, formatted, table

CAPTIONS = {
    "Overview": "Fleet summary, trends, cost composition and exceptions",
    "Trends": "Inspect trends by reporting period",
    "Comparisons": "Compare sites, asset types and cost drivers",
    "Distributions": "Explore variability and downtime timing",
    "Performance": "Track actuals, thresholds and planned output",
    "Records": "Find underlying asset-day observations and source events",
    "Data quality": "Review coverage, provenance and CSV validation history",
    "Component gallery": "Explore reusable components with the current data filters",
    "Settings": "Manage display preferences and the local dataset",
}
MEASURE_COMPONENTS = {K.LINE, K.MULTI, K.AREA, K.VERTICAL}


class Studio:
    def __init__(self, root, repository, settings, name):
        self.root, self.repository, self.settings, self.name = root, repository, settings, name
        self.service = AnalyticsService(repository)
        self.worker = QueryWorker()
        self.palettes = Palettes()
        self.palette = self.palettes.resolve(settings.values.get("palette"))
        self.colors = self.palettes.colors(self.palette)
        try:
            scale = float(settings.values.get("scale", 1.0))
        except (TypeError, ValueError):
            scale = 1.0
        self.scale = scale if scale in (1.0, 1.15, 1.25) else 1.0
        self.base_scale = float(root.tk.call("tk", "scaling"))
        root.tk.call("tk", "scaling", self.base_scale*self.scale)
        self.page_name, self.selection, self.snapshot = "Overview", None, None
        self.sites, self.types, self.hourly_date = None, None, None
        self.details = None
        self._initialized = Event()
        self._timer = self._poll = None
        self._mutation = None
        self._closing = False
        self._last_refresh = None
        self._sort = Sort.DATE
        self._reverse = True
        self._page = 0
        root.title(name)
        geometry = settings.values.get("geometry", "")
        if not isinstance(geometry, str) or not re.fullmatch(r"\d{3,4}x\d{3,4}", geometry):
            geometry = f"{min(1440,root.winfo_screenwidth()-44)}x{min(900,root.winfo_screenheight()-108)}"
        root.geometry(geometry)
        root.minsize(930, 580)
        root.protocol("WM_DELETE_WINDOW", self.close)

        def var(value):
            return tk.StringVar(root, value)

        filters = FilterState()
        self.start, self.end, self.search = var(filters.start.isoformat()), var(filters.end.isoformat()), var("")
        self.metric, self.grain, self.group = var(Metric.OUTPUT), var(Grain.MONTH), var(D.SITE)
        self.mode, self.gallery = var("Actual"), var(K.KPI)
        self.top, self.bins, self.page_size = var("10"), var("12"), var("25")
        self.threshold = tk.DoubleVar(root, 45)
        self.threshold_label = var("45 min")
        self.comparison = tk.BooleanVar(root, True)
        self.provenance = var("Synthetic operations dataset")
        self.status = var("Opening local database…")
        self.scope = var("Selection · none")
        self.site_label, self.type_label = var("All sites"), var("All asset types")
        self.page_label = var("Page 1 of 1")
        self._build()
        # Finalize unreachable Tcl objects on Tk's owning thread instead of
        # letting a background allocation trigger automatic collection.
        self._auto_gc = gc.isenabled()
        gc.disable()
        self.root.bind("<Control-r>", lambda _: self.queue(now=True))
        self.root.bind("<Escape>", lambda _: self.clear_selection())
        self.root.bind("<F6>", lambda _: self.search_entry.focus_set())
        self.root.bind_all("<MouseWheel>", self.scroll_event, add="+")
        self.root.bind_all("<Button-4>", self.scroll_event, add="+")
        self.root.bind_all("<Button-5>", self.scroll_event, add="+")
        self._poll = root.after(35, self.poll)
        self.queue(now=True)

    def scroll_event(self, event):
        widget = event.widget
        if isinstance(widget, (ttk.Treeview, ttk.Entry, ttk.Combobox, ttk.Spinbox, ttk.Scale, tk.Text, tk.Listbox)):
            return
        if str(widget).startswith(str(self.scroll.content)):
            self.scroll.wheel(event)

    def _build(self):
        install(self.root, self.colors)
        for child in self.root.winfo_children():
            child.destroy()
        self.shell = ttk.Frame(self.root)
        self.shell.pack(fill="both", expand=True)
        self.nav = ttk.Frame(self.shell, style="Nav.TFrame", padding=(10, 18))
        self.nav.pack(side="left", fill="y")
        ttk.Label(self.nav, text="Operations\nAnalytics", style="Nav.TLabel").pack(anchor="w", padx=11, pady=(0, 17))
        self.nav_buttons = {}
        for name in PAGES:
            button = ttk.Button(self.nav, text=name, width=17, style="Nav.TButton",
                                command=lambda name=name: self.navigate(name))
            button.pack(fill="x", pady=1)
            self.nav_buttons[name] = button
        main = ttk.Frame(self.shell, padding=(15, 10))
        main.pack(side="left", fill="both", expand=True)
        header = ttk.Frame(main)
        header.pack(fill="x")
        self.title = ttk.Label(header, style="Title.TLabel")
        self.title.pack(side="left")
        ttk.Button(header, text="Export CSV…", command=self.export_dialog).pack(side="right", padx=(6, 0))
        ttk.Button(header, text="Refresh", command=lambda: self.queue(now=True)).pack(side="right")
        ttk.Button(header, text="Reset filters", command=self.reset_filters).pack(side="right", padx=6)
        self.subtitle = ttk.Label(main, style="Muted.TLabel")
        self.subtitle.pack(anchor="w", pady=(0, 8))
        self.controls_holder = ttk.Frame(main)
        self.controls_holder.pack(fill="x")
        self._filters(self.controls_holder)
        self.options = ttk.Frame(main)
        self.options.pack(fill="x", pady=(3, 4))
        status = ttk.Frame(main)
        status.pack(side="bottom", fill="x", pady=(5, 0))
        ttk.Label(status, textvariable=self.provenance).pack(side="left")
        self.cancel_button = ttk.Button(status, text="Cancel query", command=self.cancel_query)
        self.cancel_button.pack(side="right")
        self.cancel_button.state(["disabled"])
        ttk.Label(status, textvariable=self.status, style="Muted.TLabel").pack(side="right", padx=10)
        self.busy = ttk.Progressbar(status, mode="indeterminate", length=52)
        self.scroll = ScrollPage(main, self.colors)
        self.scroll.pack(fill="both", expand=True)
        self._header()

    def _filters(self, parent):
        self.filters_bar = ttk.Frame(parent, padding=(0, 1, 0, 2))
        self.filters_bar.pack(fill="x")
        row = ttk.Frame(self.filters_bar)
        row.pack(fill="x")
        for title, variable in (("From", self.start), ("Through", self.end)):
            ttk.Label(row, text=title).pack(side="left", padx=(0, 3))
            entry = ttk.Entry(row, textvariable=variable, width=12)
            entry.pack(side="left")
            entry.bind("<Return>", lambda _: self.queue(now=True))
            entry.bind("<FocusOut>", lambda _: self.queue_if_changed())
            ttk.Button(row, text="Pick", width=4, command=lambda title=title, var=variable: self.pick_date(title, var)).pack(side="left", padx=(2, 8))
        preset = ttk.Combobox(row, width=13, state="readonly",
                              values=("Last 7 days", "Last 30 days", "Current month", "Full sample"))
        preset.set("Date presets")
        preset.pack(side="left", padx=(0, 7))
        preset.bind("<<ComboboxSelected>>", lambda _: self.apply_preset(preset.get()))
        ttk.Label(row, text=f"Ref {ANCHOR}").pack(side="left", padx=3)
        self.preset = preset
        second = ttk.Frame(self.filters_bar)
        second.pack(fill="x", pady=(4, 0))
        self.site_button = ttk.Button(second, textvariable=self.site_label, command=lambda: self.multi("sites"))
        self.type_button = ttk.Button(second, textvariable=self.type_label, command=lambda: self.multi("types"))
        for button in (self.site_button, self.type_button):
            button.pack(side="left", padx=(0, 6))
        ttk.Label(second, text="Asset search").pack(side="left", padx=(3, 4))
        self.search_entry = ttk.Entry(second, width=14, textvariable=self.search)
        self.search_entry.pack(side="left", padx=(0, 10))
        self.search_entry.bind("<KeyRelease>", lambda _: self.queue())
        ttk.Label(second, textvariable=self.scope, style="Muted.TLabel", width=25).pack(side="left")
        self.clear_button = ttk.Button(second, text="Clear selection", command=self.clear_selection)
        self.clear_button.pack(side="left")

    def _header(self):
        self.title.configure(text=self.page_name)
        self.subtitle.configure(text=CAPTIONS[self.page_name])
        for name, button in self.nav_buttons.items():
            button.configure(style="Active.Nav.TButton" if name == self.page_name else "Nav.TButton")
        for child in self.options.winfo_children():
            child.destroy()
        self.measure_chooser = None
        self._sync_scope()
        if self.page_name == "Settings":
            self.filters_bar.pack_forget()
            return
        self.filters_bar.pack(fill="x")
        if self.page_name == "Component gallery":
            ttk.Label(self.options, text="Component").pack(side="left", padx=(0, 5))
            self.combo(self.options, self.gallery, tuple(K), width=24, callback=self.gallery_changed)
            ttk.Button(self.options, text="Component reference", command=self.reference).pack(side="left", padx=5)
        if self.page_name in ("Trends", "Comparisons", "Overview", "Component gallery"):
            ttk.Label(self.options, text="Measure").pack(side="left", padx=(0, 4))
            self.measure_chooser = self.combo(self.options, self.metric, tuple(Metric), 12)
            self.sync_measure()
        if self.page_name in ("Trends", "Overview"):
            ttk.Label(self.options, text="Period").pack(side="left", padx=(5, 4))
            self.combo(self.options, self.grain, tuple(Grain), 7)
        if self.page_name == "Comparisons":
            ttk.Label(self.options, text="Group").pack(side="left", padx=4)
            self.combo(self.options, self.group, (D.SITE, D.TYPE, D.ASSET), 12)
            self.spin("Top N", self.top, 3, 24)
            ttk.Checkbutton(self.options, text="Show target comparison", variable=self.comparison,
                            command=self.change_comparison).pack(side="left", padx=5)
        if self.page_name == "Overview":
            for text in ("Actual", "Target", "Variance"):
                ttk.Radiobutton(self.options, text=text, value=text, variable=self.mode, command=self.queue).pack(side="left", padx=(5, 0))
        if self.page_name == "Performance":
            ttk.Label(self.options, text="Downtime threshold").pack(side="left")
            self.threshold_scale = ttk.Scale(self.options, variable=self.threshold, from_=0, to=180,
                                             length=200, command=self.threshold_changed)
            self.threshold_scale.pack(side="left", padx=7)
            ttk.Label(self.options, textvariable=self.threshold_label).pack(side="left")
        low, high = getattr(self, "range_value", (0, 100))
        if self.page_name == "Distributions":
            self.range_control = RangeSlider(self.options, self.range_changed, low, high)
            self.range_control.pack(side="left")
            self.spin("Bins", self.bins, 3, 30)
            ttk.Button(self.options, text="Hourly day…", command=self.pick_hour).pack(side="left", padx=5)
            self.hour_button = ttk.Button(self.options, text="All hours/days", command=self.clear_hour)
            self.hour_button.pack(side="left")
            if not self.hourly_date:
                self.hour_button.state(["disabled"])
            else:
                self.hour_button.configure(text=f"Clear {self.hourly_date}")
        if self.page_name == "Records":
            ttk.Label(self.options, text="Page size").pack(side="left")
            self.combo(self.options, self.page_size, ("10", "25", "50", "100"), 5)
            self.previous_button = ttk.Button(self.options, text="Previous", command=lambda: self.page_records(-1))
            self.previous_button.pack(side="left", padx=6)
            ttk.Label(self.options, textvariable=self.page_label).pack(side="left")
            self.next_button = ttk.Button(self.options, text="Next", command=lambda: self.page_records(1))
            self.next_button.pack(side="left", padx=6)

    def gallery_changed(self):
        self.sync_measure()
        self.queue(now=True)

    def change_comparison(self):
        self.sync_measure()
        self.queue()

    def sync_measure(self):
        if self.measure_chooser is None:
            return
        active = self.page_name in ("Overview", "Trends") or (
            self.page_name == "Comparisons" and not self.comparison.get()
        )
        if self.page_name == "Component gallery":
            kind = K(self.gallery.get())
            active = kind in MEASURE_COMPONENTS or (kind is K.GROUPED and not self.comparison.get())
        self.measure_chooser.configure(state="readonly" if active else "disabled")

    def busy_state(self, active):
        shown = bool(self.busy.winfo_manager())
        if active and not shown:
            self.busy.pack(side="right")
            self.busy.start(45)
        elif not active and shown:
            self.busy.stop()
            self.busy.pack_forget()

    def combo(self, parent, variable, values, width, callback=None):
        widget = ttk.Combobox(parent, textvariable=variable, values=values, width=width, state="readonly")
        widget.pack(side="left", padx=(0, 5))
        widget.bind("<<ComboboxSelected>>", lambda _: (callback or self.queue)())
        return widget

    def spin(self, label, variable, low, high):
        ttk.Label(self.options, text=label).pack(side="left", padx=(5, 3))
        spin = ttk.Spinbox(self.options, from_=low, to=high, increment=1, textvariable=variable,
                           width=4, command=self.queue)
        spin.pack(side="left", padx=(0, 4))
        spin.bind("<Return>", lambda _: self.queue(now=True))
        spin.bind("<FocusOut>", lambda _: self.queue_if_changed())

    def threshold_changed(self, _):
        self.threshold_label.set(f"{round(self.threshold.get())} min")
        self.queue()

    def range_changed(self):
        self.range_value = self.range_control.bounds()
        self.queue()

    def apply_preset(self, choice):
        ends = {"Last 7 days": ANCHOR-timedelta(days=6), "Last 30 days": ANCHOR-timedelta(days=29),
                "Current month": ANCHOR.replace(day=1), "Full sample": FilterState().start}
        self.start.set(ends[choice].isoformat())
        self.end.set(ANCHOR.isoformat())
        self.queue(now=True)

    def pick_date(self, title, variable):
        try:
            initial = date.fromisoformat(variable.get())
        except ValueError:
            initial = ANCHOR
        def commit(value):
            variable.set(value.isoformat())
            self.queue(now=True)
        return calendar_popup(self.root, initial, commit, f"Choose {title.lower()} date")

    def pick_hour(self):
        def commit(value):
            self.hourly_date = value
            self._header()
            self.queue(now=True)
        return calendar_popup(self.root, self.hourly_date or ANCHOR, commit, "Choose the hourly analysis day")

    def clear_hour(self):
        self.hourly_date = None
        self._header()
        self.queue(now=True)

    def multi(self, dimension):
        if not self.snapshot:
            return
        field = "site" if dimension == "sites" else "kind"
        values = tuple(sorted({getattr(asset, field) for asset in self.snapshot.data.assets}))
        def commit(result):
            setattr(self, dimension, result)
            self._sync_scope()
            self.queue(now=True)
        return choose_many(self.root, values, getattr(self, dimension), commit, f"Choose {dimension}", self.colors)

    def _sync_scope(self):
        for value, label, name in ((self.sites, self.site_label, "sites"), (self.types, self.type_label, "asset types")):
            label.set(f"All {name}" if value is None else f"{len(value)} {name}")
        text = self.selection.label if self.selection else "none"
        self.scope.set(f"Selection · {text[:27]}")
        self.clear_button.state(["!disabled" if self.selection else "disabled"])

    def navigate(self, name):
        if self._mutation:
            return
        self.page_name = name
        self.details = None
        self._header()
        self.scroll.canvas.yview_moveto(0)
        self.queue(now=True, keep_page=name == "Records", replace_page=True)

    def reset_filters(self):
        filters, view = FilterState(), ViewState()
        self.start.set(filters.start.isoformat())
        self.end.set(filters.end.isoformat())
        self.search.set("")
        self.preset.set("Date presets")
        self.sites = self.types = self.selection = self.hourly_date = self.details = None
        self.range_value = (0, 100)
        self.threshold.set(view.threshold)
        self.threshold_label.set("45 min")
        self.bins.set(str(view.bins))
        self.top.set(str(view.top))
        self.mode.set("Actual")
        self._header()
        self.queue(now=True)

    def clear_selection(self):
        if self.selection:
            self.selection = None
            self.details = None
            self._sync_scope()
            self.queue(now=True)

    def chart_select(self, key):
        if not isinstance(key, Selection):
            return
        self.selection = None if self.selection == key else key
        self._sync_scope()
        self.queue(now=True)

    def select_range(self, kind, payload, spec):
        if kind == "points":
            pairs = tuple(dict.fromkeys(pair for key in payload for pair in key.records))
            self.chart_select(selection(f"{len(pairs):,} selected observations", records=pairs))
            return
        points = spec.series[0].points
        first, last = (max(0, min(len(points)-1, item)) for item in payload)
        lo, hi = dict(points[first].key.keys)[D.START], dict(points[last].key.keys)[D.END]
        self.chart_select(selection(f"{lo} to {hi}", (D.START, lo), (D.END, hi)))

    def chart_drill(self, key):
        if not isinstance(key, Selection):
            return
        self.selection = key
        self.navigate("Records")
        if len(key.records) == 1:
            self.record_back = "Records"
            self.details = key.records[0]

    def read_query(self):
        filters = FilterState(date.fromisoformat(self.start.get()), date.fromisoformat(self.end.get()),
                              self.sites, self.types, self.search.get().strip(), getattr(self, "range_value", (0, 100)))
        # The hourly date is local to Distributions. Compatible selection keys
        # from its heatmap still carry the chosen date into Records.
        hourly = self.hourly_date if self.page_name == "Distributions" else None
        return Query(filters, ViewState(
            Metric(self.metric.get()), Grain(self.grain.get()), D(self.group.get()), round(self.threshold.get()),
            int(self.bins.get()), int(self.top.get()), self._sort, self._reverse, self._page,
            int(self.page_size.get()), self.comparison.get(), hourly
        ), self.selection)

    def queue_if_changed(self):
        if self._mutation or self._closing:
            return
        try:
            current = self.read_query()
        except ValueError:
            self.queue(now=True)
            return
        if self.snapshot and current != self.snapshot.query:
            self.queue(now=True)

    def queue(self, *, now=False, keep_page=False, replace_page=False):
        if self._closing or self._mutation:
            return
        if self._timer:
            self.root.after_cancel(self._timer)
            self._timer = None
        self.worker.invalidate()
        if not keep_page:
            self._page = 0
        if replace_page:
            for child in self.scroll.content.winfo_children():
                child.destroy()
            ttk.Label(self.scroll.content, text="Loading workspace…").pack(pady=24)
        self.status.set("Updating · previous results shown" if self.snapshot else "Loading operations data…")
        self.cancel_button.state(["!disabled"])
        self.busy_state(True)
        if now:
            self.submit()
        else:
            self._timer = self.root.after(200, self.submit)

    def submit(self):
        self._timer = None
        try:
            query = self.read_query()
        except ValueError as error:
            self.status.set(f"Filters need attention · {error}. Showing previous results.")
            self.cancel_button.state(["disabled"])
            self.busy_state(False)
            return
        page, gallery = self.page_name, K(self.gallery.get())
        mode = self.mode.get() if page == "Overview" else "Measure"
        repository, service, initialized = self.repository, self.service, self._initialized

        def run(cancel):
            if not initialized.is_set():
                repository.initialize()
                initialized.set()
            snapshot = service.snapshot(query, cancel)
            wanted = (gallery,) if page == "Component gallery" else PAGES[page]
            specs = tuple(component(kind, snapshot, mode=mode) for kind in wanted)
            return snapshot, specs
        self.worker.submit(run)

    def cancel_query(self):
        if self._mutation:
            return
        if self._timer:
            self.root.after_cancel(self._timer)
            self._timer = None
        self.worker.invalidate()
        self.cancel_button.state(["disabled"])
        self.busy_state(False)
        self.status.set("Query canceled · previous results retained" if self.snapshot else "Query canceled · use Refresh")

    def poll(self):
        if self._closing:
            return
        receipt = self.worker.receive()
        if receipt:
            result, error = receipt
            self.cancel_button.state(["disabled"])
            self.busy_state(False)
            if self._mutation:
                callback, self._mutation = self._mutation, None
                if error:
                    messagebox.showerror("Operation failed", str(error), parent=self.root)
                    self.queue(now=True)
                else:
                    callback(result)
            elif error:
                self.status.set("Query failed · previous results are stale" if self.snapshot else "Could not load operations data")
                self.error_panel(str(error))
            else:
                self.snapshot, self.specs = result
                self._last_refresh = datetime.now().strftime("%H:%M:%S")
                has_csv = any(row.source == "csv" for row in self.snapshot.records)
                self.provenance.set("Synthetic operations · CSV observations included" if has_csv else "Synthetic operations dataset")
                self.status.set(f"{len(self.snapshot.records):,} rows  ·  Refreshed {self._last_refresh}")
                self.render()
        self._poll = self.root.after(35, self.poll)

    def error_panel(self, error):
        message = error if isinstance(error, str) and "SELECT" not in error else "Check the local database and try Refresh."
        panel = ttk.Frame(self.scroll.content, padding=7)
        children = self.scroll.content.winfo_children()
        panel.pack(fill="x", **({"before": children[0]} if children else {}))
        ttk.Label(panel, text=message, wraplength=640).pack(anchor="w")
        ttk.Button(panel, text="Retry", command=lambda: self.queue(now=True)).pack(anchor="w")

    def render(self):
        parent = self.scroll.content
        anchor = self.scroll.canvas.yview()[0]
        prior_row = None
        previous_tree = getattr(self, "records_tree", None)
        if previous_tree is not None and previous_tree.winfo_exists() and self.root.focus_get() is previous_tree:
            chosen = previous_tree.selection()
            if chosen and chosen[0].isdigit():
                prior_row = tuple(previous_tree.item(chosen[0], "values")[:2])
        for child in parent.winfo_children():
            child.destroy()
        snapshot = self.snapshot
        if self.page_name == "Settings":
            self.render_settings(parent)
        elif self.page_name == "Data quality":
            self.render_quality(parent)
        elif self.page_name == "Records":
            self.render_records(parent)
            if prior_row and not self.details and self.records_tree.winfo_exists():
                self.records_tree.focus_set()
                for node in self.records_tree.get_children():
                    if tuple(self.records_tree.item(node, "values")[:2]) == prior_row:
                        self.records_tree.selection_set(node)
                        self.records_tree.focus(node)
                        self.records_tree.see(node)
                        break
        else:
            self.render_charts(parent)
        self.scroll.canvas.yview_moveto(anchor)
        gc.collect()

    def render_charts(self, parent):
        snapshot = self.snapshot
        if self.page_name == "Overview":
            cards = ttk.Frame(parent)
            cards.pack(fill="x", pady=(0, 8))
            for index, spec in enumerate(kpis(snapshot)):
                cards.columnconfigure(index, weight=1, uniform="card")
                self.plot(cards, spec, height=64).grid(row=0, column=index, sticky="nsew", padx=(0, 5))
        if self.page_name == "Trends":
            panes = ttk.Panedwindow(parent, orient="vertical")
            panes.pack(fill="both", expand=True)
            self.trend_splitter = panes
            charts = ttk.Frame(panes)
            rows = ttk.Frame(panes)
            panes.add(charts, weight=4)
            panes.add(rows, weight=1)
        else:
            charts, rows = parent, parent
        if self.page_name in ("Trends", "Distributions"):
            notebook = ttk.Notebook(charts)
            notebook.pack(fill="both", expand=True)
            self.chart_tabs = notebook
            groups = ((self.specs[:2], "Series"), (self.specs[2:-1], "Area and compact trends")) if self.page_name == "Trends" else (
                (self.specs[:2], "Distributions"), (self.specs[2:-1], "Timing and spread")
            )
            for specs, label in groups:
                panel = ttk.Frame(notebook, padding=6)
                notebook.add(panel, text=label)
                self.chart_grid(panel, specs)
            active = getattr(self, "active_tabs", {}).get(self.page_name, 0)
            notebook.select(active)
            page = self.page_name
            def remember(_):
                self.active_tabs = getattr(self, "active_tabs", {})
                if notebook.winfo_exists() and notebook.select():
                    self.active_tabs[page] = notebook.index(notebook.select())
            notebook.bind("<<NotebookTabChanged>>", remember)
            self.show_table(rows, records_table(snapshot), open_record=self.open_detail, height=6)
        else:
            self.chart_grid(charts, self.specs)

    def chart_grid(self, parent, specs):
        grid = ttk.Frame(parent)
        grid.pack(fill="both", expand=True)
        grid.columnconfigure(0, weight=1, uniform="chart")
        if len(specs) > 1:
            grid.columnconfigure(1, weight=1, uniform="chart")
        for index, spec in enumerate(specs):
            row, column = divmod(index, 2)
            if isinstance(spec, Table):
                if self.page_name == "Overview":
                    spec = records_table(self.snapshot, exceptions=True)
                is_record = spec.title.startswith(("Asset-day", "Exceptions"))
                card = table(grid, spec, self.colors, open_record=self.open_detail if is_record else self.chart_select,
                             height=6, sort=self.sort_records if is_record else None)
                card.grid(row=row, column=0, columnspan=2 if len(specs) > 1 else 1, sticky="nsew", padx=4, pady=4)
            else:
                height = 310 if len(specs) == 1 else (153 if self.page_name == "Overview" else 204)
                card = self.plot(grid, spec, height=height)
                card.grid(row=row, column=column, sticky="nsew", padx=4, pady=4)

    def plot(self, parent, spec, height):
        return figure(parent, spec, self.colors, self.chart_select, self.select_range, self.chart_drill, height=height)

    def show_table(self, parent, data, *, open_record=None, sort=None, height=9):
        widget = table(parent, data, self.colors, open_record=open_record, sort=sort, height=height)
        widget.pack(fill="both", expand=True, pady=(3, 7))
        return widget.tree

    def page_records(self, delta):
        if self.snapshot:
            self._page = max(0, self.snapshot.page_index + delta)
            self.queue(now=True, keep_page=True)

    def sort_records(self, column):
        mapping = {"Date": Sort.DATE, "Asset": Sort.ASSET, "Site": Sort.SITE,
                   "Output": Sort.OUTPUT, "Avail. %": Sort.UTILIZATION}
        if column in mapping:
            field = mapping[column]
            self._reverse = not self._reverse if self._sort == field else False
            self._sort = field
            self.queue(now=True)

    def render_records(self, parent):
        snapshot = self.snapshot
        self.page_label.set(f"Page {snapshot.page_index+1} of {snapshot.page_count}")
        self.previous_button.state(["!disabled" if snapshot.page_index else "disabled"])
        self.next_button.state(["!disabled" if snapshot.page_index+1 < snapshot.page_count else "disabled"])
        if self.details:
            self.render_detail(parent)
        else:
            self.records_tree = self.show_table(parent, records_table(snapshot), open_record=self.open_detail,
                                                sort=self.sort_records, height=16)

    def open_detail(self, key):
        if not isinstance(key, Selection) or not key.records:
            return
        self.record_back = self.page_name
        self.details = key.records[0]
        self.page_name = "Records"
        self._header()
        self.render()

    def render_detail(self, parent):
        def back():
            origin = getattr(self, "record_back", "Records")
            self.details = None
            if origin == "Records":
                self.render()
            else:
                self.navigate(origin)
        ttk.Button(parent, text="Back to results", command=back).pack(anchor="w")
        record = next((row for row in self.snapshot.records if row.key == self.details), None)
        if not record:
            ttk.Label(parent, text="This record is outside the current filters.").pack(anchor="w", pady=8)
            return
        downtime, costs, _ = detail_index(self.snapshot.data.current)
        ttk.Label(parent, text=f"{record.asset} · {record.day} · {record.site} {record.kind}", style="Section.TLabel").pack(anchor="w", pady=8)
        ttk.Label(parent, text=f"{record.output:,} actual units  /  {record.target:,} planned  ·  "
                  f"{record.running} / {record.scheduled} running minutes  ·  Source: {record.source}").pack(anchor="w")
        self.show_table(parent, Table("Downtime events", ("Local timestamp", "Reason", "Minutes"),
                         tuple((item.local.isoformat(sep=" ", timespec="minutes"), item.reason, item.minutes)
                               for item in downtime.get(record.key, ()))), height=5)
        self.show_table(parent, Table("Cost events", ("UTC timestamp", "Category", "Amount USD"),
                         tuple((item.start.isoformat(sep=" ", timespec="minutes"), item.category, item.cents/100)
                               for item in costs.get(record.key, ()))), height=5)

    def render_quality(self, parent):
        snapshot = self.snapshot
        expected = snapshot.expected
        observed = len(snapshot.records)
        missing = expected - observed if expected is not None else None
        ttk.Label(parent, text="2025 operations fixture · America/Chicago · USD", style="Section.TLabel").pack(anchor="w")
        self.show_table(parent, Table("Coverage and exclusions", ("Measure", "Count"), (
            ("Eligible asset-days", expected), ("Observed records", observed), ("Missing observations", missing),
            ("Zero-output observations", sum(row.output == 0 for row in snapshot.records)),
            ("Excluded within selected scope", snapshot.excluded),
            ("Rejected rows in recent batches", sum(batch.rows for batch in snapshot.data.audits if batch.status == "Rejected")),
        ), note="Coverage is unavailable when bounds or event selections define a cohort."), height=6)
        self.show_table(parent, Table("Missing observation examples", ("Asset", "Business date"),
                                      snapshot.missing_examples), height=5)
        self.show_table(parent, Table("Import history", ("Source", "Status", "Rows", "Accepted", "Issues", "UTC"),
                         tuple((a.source, a.status, a.rows, a.accepted, a.issues, a.at) for a in snapshot.data.audits),
                         note="The latest 30 batches are shown. CSV files remain read-only."), height=5)
        self.show_table(parent, Table("Import diagnostics", ("Row", "Severity", "Code", "Message"),
                         tuple((i.row or "Key", i.severity, i.code, i.message) for i in snapshot.data.issues)), height=6)

    def render_settings(self, parent):
        card = ttk.Frame(parent, style="Card.TFrame", padding=15)
        card.pack(fill="x", pady=4)
        ttk.Label(card, text="Display", style="Card.TLabel").pack(anchor="w")
        if len(self.palettes.items) > 1:
            ids = tuple(self.palettes.items)
            self.palette_var = tk.StringVar()
            chooser = ttk.Combobox(card, textvariable=self.palette_var, state="readonly", width=32,
                                   values=[self.palettes.items[key][0] for key in ids])
            chooser.current(ids.index(self.palette))
            chooser.pack(anchor="w", pady=6)
            chooser.bind("<<ComboboxSelected>>", lambda _: self.change_palette(ids[chooser.current()]))
            self.palette_chooser = chooser
        else:
            name = self.palettes.items[self.palette][0] if self.palette else "Operations light"
            ttk.Label(card, text=f"Palette · {name}", style="Note.Card.TLabel").pack(anchor="w", pady=5)
        ttk.Label(card, text="Display scaling", style="Card.TLabel").pack(anchor="w", pady=(8, 3))
        zoom = ttk.Combobox(card, state="readonly", values=("100%", "115%", "125%"), width=9)
        zoom.set(f"{round(self.scale*100)}%")
        zoom.pack(anchor="w")
        zoom.bind("<<ComboboxSelected>>", lambda _: self.change_scale(int(zoom.get().rstrip("%"))/100))
        data = ttk.Frame(parent, style="Card.TFrame", padding=15)
        data.pack(fill="x", pady=8)
        ttk.Label(data, text="Local datasets", style="Card.TLabel").pack(anchor="w")
        ttk.Label(data, text=str(self.repository.folder), style="Note.Card.TLabel", wraplength=625).pack(anchor="w", pady=6)
        buttons = ttk.Frame(data)
        buttons.pack(anchor="w")
        for label, command in (("Preview CSV import…", self.import_dialog), ("Undo latest import…", self.undo_import),
                               ("Reset sample data…", self.reset_data)):
            ttk.Button(buttons, text=label, command=command).pack(side="left", padx=(0, 5))

    def change_palette(self, key):
        self.palette = self.palettes.resolve(key)
        self.colors = self.palettes.colors(self.palette)
        self.settings.save(palette=self.palette)
        self._build()
        self.render()

    def change_scale(self, value):
        self.scale = value
        self.root.tk.call("tk", "scaling", self.base_scale * value)
        self.settings.save(scale=value)
        self._build()
        self.render()

    def _operate(self, text, task, callback):
        if self._mutation:
            return
        if self._timer:
            self.root.after_cancel(self._timer)
            self._timer = None
        self._mutation = callback
        self.cancel_button.state(["disabled"])
        self.status.set(text)
        self.busy_state(True)
        self.worker.submit(task)

    def import_dialog(self):
        filename = filedialog.askopenfilename(parent=self.root, filetypes=(("CSV", "*.csv"),))
        if filename:
            path = Path(filename)
            repository = self.repository
            def preview(_):
                batch = preview_csv(path)
                return batch, repository.import_days(batch, commit=False)
            self._operate("Validating CSV…", preview, self.preview_result)

    def preview_result(self, result):
        batch, inspection = result
        dialog = tk.Toplevel(self.root)
        dialog.title("CSV import preview")
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.bind("<Escape>", lambda _: dialog.destroy())
        body = ttk.Frame(dialog, padding=12)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text=f"{batch.source} · {batch.count} rows · {len(inspection.issues)} issues",
                  style="Section.TLabel").pack(anchor="w")
        self.show_table(body, Table("First ten validated rows", ("Asset", "Date", "Scheduled", "Running", "Actual", "Target"),
                        tuple((r.asset, r.day, r.scheduled, r.running, r.output, r.target) for r in batch.rows[:10])), height=5)
        if inspection.issues:
            self.show_table(body, Table("Validation issues", ("Row", "Code", "Message"),
                            tuple((i.row or "Key", i.code, i.message) for i in inspection.issues[:25])), height=5)
        def confirm():
            dialog.destroy()
            repository = self.repository
            self._operate("Recording CSV batch…", lambda _: repository.import_days(batch, commit=True),
                          lambda output: self.action_done(f"{output.accepted} rows accepted · {len(output.issues)} issues"))
        row = ttk.Frame(body)
        row.pack(fill="x")
        ttk.Button(row, text="Close preview", command=dialog.destroy).pack(side="left")
        ttk.Button(row, text="Record rejected attempt" if inspection.issues else "Import rows",
                   command=confirm, style="Primary.TButton").pack(side="right")
        self.status.set("CSV preview ready")

    def action_done(self, text):
        messagebox.showinfo("Dataset operation", text, parent=self.root)
        self.queue(now=True)

    def undo_import(self):
        if messagebox.askyesno("Undo import", "Remove the observations from the latest successful CSV import?", parent=self.root):
            repository = self.repository
            self._operate("Reversing import…", lambda _: repository.undo_import(),
                          lambda count: self.action_done(f"{count} imported observations removed."))

    def reset_data(self):
        if messagebox.askyesno("Reset synthetic data", "Rebuild synthetic observations and events? CSV imports are retained.", parent=self.root):
            repository = self.repository
            self._operate("Rebuilding the synthetic dataset…", lambda _: repository.reset_sample(),
                          lambda _: self.action_done("Synthetic dataset rebuilt."))

    def export_dialog(self):
        if not self.snapshot:
            return
        dialog = tk.Toplevel(self.root)
        dialog.title("Export current results")
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.bind("<Escape>", lambda _: dialog.destroy())
        body = ttk.Frame(dialog, padding=15)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text=f"Export captured results · refreshed {self._last_refresh}").pack(anchor="w", pady=(0, 7))
        snapshot = self.snapshot
        def choose(aggregate):
            dialog.destroy()
            filename = filedialog.asksaveasfilename(parent=self.root, defaultextension=".csv",
                                                    filetypes=(("CSV", "*.csv"),))
            if filename:
                self._operate("Writing CSV…", lambda _: export_csv(Path(filename), snapshot, aggregate,
                               aggregate_export(snapshot) if aggregate else ()),
                               lambda sidecar: self.action_done(f"CSV and {sidecar.name} saved."))
        ttk.Button(body, text="All filtered records", command=lambda: choose(False)).pack(fill="x", pady=2)
        ttk.Button(body, text="Grouped dashboard totals", command=lambda: choose(True)).pack(fill="x", pady=2)

    def reference(self):
        from ..infrastructure.settings import PROJECT_ROOT
        path = PROJECT_ROOT / "docs" / "COMPONENT-CATALOG.md"
        dialog = tk.Toplevel(self.root)
        dialog.title("Component reference")
        dialog.geometry("860x600")
        view = tk.Text(dialog, wrap="word", bg=self.colors["surface"], fg=self.colors["text"], padx=12, pady=12)
        bar = ttk.Scrollbar(dialog, command=view.yview)
        view.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        view.pack(fill="both", expand=True)
        try:
            content = path.read_text(encoding="utf-8")
        except OSError:
            content = f"Open the generated component catalog at {path}."
        target = f"## {self.gallery.get()}\n"
        view.insert("1.0", content)
        index = view.search(target, "1.0", stopindex="end")
        if index:
            view.see(index)
        view.configure(state="disabled")

    def close(self):
        self._closing = True
        self.root.withdraw()
        self.busy_state(False)
        for task in (self._poll, self._timer):
            if task:
                self.root.after_cancel(task)
        try:
            geometry = f"{self.root.winfo_width()}x{self.root.winfo_height()}"
            self.settings.save(geometry=geometry, palette=self.palette, scale=self.scale)
        finally:
            self.worker.close()
            self.root.destroy()
            gc.collect()
            if self._auto_gc:
                gc.enable()
