"""Theme-aware Tk/Matplotlib components. Set callbacks using the keys supplied in data."""

from collections import defaultdict
from math import cos, isfinite, pi, sin
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.colors import BoundaryNorm, ListedColormap, to_rgb
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle
from matplotlib.ticker import FuncFormatter, MaxNLocator
import numpy as np

from .visual_data import Kind as K

CANVAS = {K.KPI, K.RADIAL, K.BULLET, K.PROGRESS, K.STATUS}
TREND = {K.SPARK, K.LINE, K.MULTI, K.AREA, K.STACK_AREA}
HATCHES = ("", "//", "..", "xx", "++")
MARKERS = ("o", "s", "^", "D", "v")
STYLES = ("-", "--", "-.", ":", "-")


def formatted(value):
    if value is None:
        return "—"
    if isinstance(value, (int, float)):
        return f"{value:,.2f}".rstrip("0").rstrip(".") if isinstance(value, float) else f"{value:,}"
    return str(value)


def palette_colors(colors):
    return tuple(colors[f"chart{i}"] for i in range(1, 6))


def table(parent, data, colors, *, select=None, open_record=None, sort=None, height=9):
    """Build a keyboard-operable Treeview. Keys align with rows and may be omitted."""
    frame = ttk.Frame(parent, style="Card.TFrame", padding=9)
    ttk.Label(frame, text=data.title, style="Card.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 5))
    tree = ttk.Treeview(frame, columns=tuple(range(len(data.columns))), show="headings", height=height, selectmode="browse")
    for index, column in enumerate(data.columns):
        tree.heading(index, text=column, command=(lambda col=column: sort(col)) if sort else "")
        width = 230 if "timestamp" in column.lower() or column == "Message" else (112 if index == 0 else 87)
        tree.column(index, minwidth=65, width=width, stretch=True, anchor="w" if index < 3 else "e")
    tree.grid(row=1, column=0, sticky="nsew")
    frame.tree = tree
    frame.columnconfigure(0, weight=1)
    frame.rowconfigure(1, weight=1)
    for orientation, edge, callback, option in (
        ("vertical", (1, 1, "ns"), tree.yview, "yscrollcommand"),
        ("horizontal", (2, 0, "ew"), tree.xview, "xscrollcommand"),
    ):
        scrollbar = ttk.Scrollbar(frame, orient=orientation, command=callback)
        scrollbar.grid(row=edge[0], column=edge[1], sticky=edge[2])
        tree.configure(**{option: scrollbar.set})
    for index, row in enumerate(data.rows):
        tree.insert("", "end", iid=str(index), values=tuple(map(formatted, row)),
                    tags=("stripe",) if index % 2 else ())
    tree.tag_configure("stripe", background=colors["background"], foreground=colors["text"])
    if not data.rows:
        tree.insert("", "end", iid="empty", values=("No matching data",))
    ttk.Label(frame, text=data.note, style="Note.Card.TLabel", wraplength=620).grid(row=3, column=0, sticky="w", pady=(5, 0))

    def action(callback):
        chosen = tree.selection()
        if callback and chosen and chosen[0].isdigit() and int(chosen[0]) < len(data.keys):
            callback(data.keys[int(chosen[0])])

    tree.bind("<<TreeviewSelect>>", lambda _: action(select))
    tree.bind("<Double-1>", lambda _: action(open_record or select))
    tree.bind("<Return>", lambda _: action(open_record or select))
    return frame


def figure(parent, spec, colors, select, select_range, drill, *, height=224):
    """Render chart-ready series. Hover shows units and clicking dispatches a stable key."""
    if spec.kind in CANVAS:
        return indicator(parent, spec, colors, select, height=height)
    frame = ttk.Frame(parent, style="Card.TFrame", padding=(10, 8))
    ttk.Label(frame, text=spec.title, style="Card.TLabel").pack(anchor="w")
    fig = Figure(figsize=(4.5, height/100), dpi=100, facecolor=colors["surface"])
    fig.subplots_adjust(left=0.13, right=0.96, top=0.85, bottom=0.23)
    ax = fig.add_subplot(facecolor=colors["surface"])
    canvas = FigureCanvasTkAgg(fig, master=frame)
    widget = canvas.get_tk_widget()
    widget.configure(height=height, takefocus=True, highlightthickness=1,
                     highlightcolor=colors["text"], highlightbackground=colors["surface"])
    widget.pack(fill="both", expand=True)
    tip = ttk.Label(frame, text=spec.note, style="Note.Card.TLabel", wraplength=420)
    tip.pack(anchor="w", fill="x")
    frame.chart = canvas
    frame.axes = ax
    frame.tooltip = tip
    ax.tick_params(colors=colors["textMuted"], labelsize=8, length=0, pad=6)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.set_axisbelow(True)
    ax.grid(axis="y", color=colors["border"], alpha=0.28, linewidth=0.7)
    ax.set_ylabel(spec.unit, color=colors["textMuted"], fontsize=8)
    if spec.x_label:
        ax.set_xlabel(spec.x_label, color=colors["textMuted"], fontsize=8)
    ax.yaxis.set_major_locator(MaxNLocator(5))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda n, _: f"{n:,.0f}"))
    marks = []
    artists = defaultdict(list)
    style = palette_colors(colors)

    def add(artist, datum, group=None, *, note_text=None, point=None):
        if datum.value is None:
            return
        marks.append((artist, datum, group, note_text, point))
        if spec.selected and datum.key == spec.selected and hasattr(artist, "set_edgecolor") and point is None:
            artist.set_edgecolor(colors["text"])
            artist.set_linewidth(2.5)

    kind = spec.kind
    supplied = [datum.value for series in spec.series for datum in series.points if datum.value is not None]
    invalid = kind in (K.DONUT, K.TREE, K.STACK_AREA, K.SHARE_BAR) and any(value < 0 for value in supplied)
    unavailable = not supplied or any(not isfinite(value) for value in supplied) or invalid
    if unavailable:
        ax.set_axis_off()
        message = "Unsupported values for this chart" if supplied else "No matching observations"
        ax.text(.5, .52, message, ha="center", va="center", transform=ax.transAxes,
                color=colors["text"], fontsize=11)
        if not supplied:
            ax.text(.5, .37, "Adjust the filters or clear the selection.", ha="center", transform=ax.transAxes,
                    color=colors["textMuted"], fontsize=9)
    elif kind in TREND:
        _trends(ax, spec, style, colors, add, artists)
    elif kind in (K.VERTICAL, K.GROUPED, K.STACK_BAR, K.SHARE_BAR, K.HISTOGRAM, K.HORIZONTAL):
        _bars(ax, spec, style, colors, add, artists)
    elif kind is K.DONUT:
        ax.clear()
        values = spec.series[0].points
        total = sum(item.value or 0 for item in values)
        if total:
            fig.subplots_adjust(left=.07, right=.58, top=.98, bottom=.06)
            positive = [item for item in values if item.value]
            wedges, _ = ax.pie([item.value for item in positive], colors=style, startangle=90,
                               wedgeprops={"width": 1 if spec.pie else 0.38, "edgecolor": colors["surface"]})
            for index, (wedge, item) in enumerate(zip(wedges, positive, strict=True)):
                wedge.set_hatch(HATCHES[index % 5])
                add(wedge, item, note_text=f"{item.label} · {formatted(item.value)} {spec.unit} · {item.value/total:.1%}")
            legend = ax.legend(wedges, [item.label for item in positive], fontsize=9,
                               loc="center left", bbox_to_anchor=(1.02, 0.5), frameon=False)
            for item in legend.get_texts():
                item.set_color(colors["text"])
            if not spec.pie:
                number = f"{total/1_000_000:.2f}M" if total >= 1_000_000 else (f"{total/1_000:.1f}k" if total >= 10_000 else formatted(total))
                ax.text(0, 0, f"{number}\n{spec.unit}", ha="center", va="center",
                        fontsize=12, fontweight="bold", color=colors["text"])
        else:
            ax.text(.5, .5, "No positive shares", ha="center", color=colors["text"], transform=ax.transAxes)
            ax.set_axis_off()
    elif kind is K.SCATTER:
        pts = spec.series[0].points
        dots = ax.scatter([p.x for p in pts], [p.value for p in pts], c=style[0], alpha=.62, s=22, linewidths=0)
        for point in pts:
            add(dots, point, point=(point.x, point.value),
                note_text=f"{point.label} · {formatted(point.x)}% · {formatted(point.value)} {spec.unit}")
    elif kind is K.BOX:
        result = ax.boxplot([[item.value for item in series.points] for series in spec.series],
                            patch_artist=True, whis=1.5, tick_labels=[series.name for series in spec.series],
                            medianprops={"color": colors["text"], "linewidth": 1.6},
                            whiskerprops={"color": colors["text"]}, capprops={"color": colors["text"]},
                            flierprops={"markeredgecolor": colors["textMuted"], "markersize": 3})
        for index, (box, series) in enumerate(zip(result["boxes"], spec.series, strict=True)):
            box.set_facecolor(colors["selection"])
            box.set_edgecolor(style[index % 5])
            values = [p.value for p in series.points]
            q1, median, q3 = np.quantile(values, [0.25, 0.5, 0.75])
            add(box, type(series.points[0])(series.name, median),
                note_text=f"{series.name} · Q1 {q1:g}, median {median:g}, Q3 {q3:g} {spec.unit}")
    elif kind is K.HEAT:
        _heat(fig, ax, spec, colors, add)
    elif kind is K.WATERFALL:
        points = spec.series[0].points
        current = spec.baseline or 0
        labels = ["Plan", *(item.label for item in points), "Actual"]
        ax.bar(0, current, color=style[1], width=.64)
        for index, item in enumerate(points, 1):
            if item.value is None:
                continue
            next_value = current + item.value
            bar = ax.bar(index, item.value, bottom=current, width=.64,
                         color=colors["success"] if item.value >= 0 else colors["danger"],
                         hatch="" if item.value >= 0 else "//")[0]
            add(bar, item)
            ax.plot([index-.68, index-.32], [current, current], color=colors["textMuted"], linewidth=.6)
            current = next_value
        ax.bar(len(labels)-1, current, color=style[0], width=.64)
        ax.set_xticks(range(len(labels)), labels, fontsize=8)
    elif kind is K.TREE:
        _treemap(ax, spec, style, colors, add)

    names = list(artists)
    handles = {}
    if len(names) > 1 and len(names) <= 8:
        fig.subplots_adjust(top=.74)
        legend = ax.legend([artists[name][0] for name in names], names, loc="upper left",
                           bbox_to_anchor=(0, 1.29), frameon=False, ncols=min(len(names), 4), fontsize=8)
        for item, line, name in zip(legend.get_texts(), legend.legend_handles, names, strict=True):
            item.set_color(colors["text"])
            handles[item] = handles[line] = name
            item.set_picker(True)
            line.set_picker(True)
    shown = dict.fromkeys(names, True)
    press = [None]
    focused = [-1]
    point_marks = [mark for mark in marks if mark[-1] is not None]
    coordinates = np.asarray([mark[-1] for mark in point_marks]) if point_marks else None

    def hit(event):
        if event.inaxes is not ax:
            return None
        if point_marks:
            pixel = ax.transData.transform(coordinates)
            distance = (pixel[:, 0]-event.x)**2 + (pixel[:, 1]-event.y)**2
            for index in np.argsort(distance):
                mark = point_marks[index]
                if distance[index] > 100:
                    break
                if shown.get(mark[2], True):
                    return mark
        for mark in reversed(marks):
            artist, _, group, _, point = mark
            if point is None and shown.get(group, True) and artist.contains(event)[0]:
                return mark
        return None

    def tooltip(mark):
        if mark is None:
            tip.configure(text=spec.note)
        else:
            _, datum, series, description, _ = mark
            tip.configure(text=description or f"{datum.label} · {series + ' · ' if series else ''}{formatted(datum.value)} {spec.unit}")

    def release(event):
        start = press[0]
        press[0] = None
        if not start or event.inaxes is not ax or start.inaxes is not ax:
            return
        if abs(event.x-start.x) > 9 and kind in TREND:
            lo, hi = sorted((start.xdata, event.xdata))
            select_range("period", (round(lo), round(hi)), spec)
        elif (abs(event.x-start.x) > 9 or abs(event.y-start.y) > 9) and kind is K.SCATTER:
            x0, x1 = sorted((start.xdata, event.xdata))
            y0, y1 = sorted((start.ydata, event.ydata))
            keys = tuple(datum.key for _, datum, _, _, (x, y) in marks if x0 <= x <= x1 and y0 <= y <= y1)
            if keys:
                select_range("points", keys, spec)
        elif (mark := hit(event)) and mark[1].key is not None:
            (drill if start.dblclick else select)(mark[1].key)

    def toggle(event):
        name = handles.get(event.artist)
        if name is not None:
            shown[name] = not shown[name]
            for item in artists[name]:
                item.set_visible(shown[name])
            for handle, group in handles.items():
                if name == group:
                    handle.set_alpha(1 if shown[name] else .38)
            canvas.draw_idle()

    def keyboard(event):
        eligible = [mark for mark in marks if mark[1].key is not None and shown.get(mark[2], True)]
        if not eligible:
            return
        if event.keysym in ("Left", "Right"):
            focused[0] = (focused[0] + (1 if event.keysym == "Right" else -1)) % len(eligible)
            tooltip(eligible[focused[0]])
        elif event.keysym == "Return":
            (drill if event.state & 1 else select)(eligible[max(0, focused[0]) % len(eligible)][1].key)
        else:
            return
        return "break"

    def down(event):
        if event.button == 1:
            widget.focus_set()
            press[0] = event

    def resize(event):
        if kind is not K.DONUT and event.width > 0:
            fig.subplots_adjust(left=min(.26, max(.13, 74/event.width)))
        tip.configure(wraplength=max(120, event.width - 12))

    connections = (
        canvas.mpl_connect("motion_notify_event", lambda event: tooltip(hit(event))),
        canvas.mpl_connect("figure_leave_event", lambda _: tooltip(None)),
        canvas.mpl_connect("button_press_event", down),
        canvas.mpl_connect("button_release_event", release),
        canvas.mpl_connect("pick_event", toggle),
        canvas.mpl_connect("resize_event", resize),
    )

    def dispose(event):
        if event.widget is not frame:
            return
        for connection in connections:
            canvas.mpl_disconnect(connection)
        # TkAgg normally cleans these up through its FigureManager. Embedded
        # figures have no manager, so dispose of Tcl objects on the Tk thread.
        if canvas._idle_draw_id:
            frame.after_cancel(canvas._idle_draw_id)
            canvas._idle_draw_id = None
        canvas._tkphoto = None
        fig.set_canvas(None)

    frame.bind("<Destroy>", dispose)
    widget.bind("<KeyPress>", keyboard)
    canvas.draw()
    return frame


def _trends(ax, spec, style, colors, add, artists):
    base = np.zeros(len(spec.series[0].points))
    complete = np.logical_and.reduce([[point.value is not None for point in series.points] for series in spec.series])
    for index, series in enumerate(spec.series):
        x = np.arange(len(series.points))
        y = np.asarray([np.nan if point.value is None else point.value for point in series.points])
        color = style[index % 5]
        if spec.kind is K.STACK_AREA:
            visible = np.where(complete, base + y, np.nan)
            band = ax.fill_between(x, base, visible, color=color, alpha=.52, hatch=HATCHES[index % 5])
            artists[series.name].append(band)
            base = visible
        else:
            visible = y
            if spec.kind is K.AREA:
                artists[series.name].append(ax.fill_between(x, 0, y, color=color, alpha=.27))
        line, = ax.plot(x, visible, color=color, marker=MARKERS[index % 5], linestyle=STYLES[index % 5],
                        markersize=3 if len(x) < 42 else 0, linewidth=1.6, label=series.name)
        artists[series.name].insert(0, line)
        for i, datum in enumerate(series.points):
            if isfinite(visible[i]):
                add(line, datum, series.name, point=(i, visible[i]))
                if spec.selected and spec.selected == datum.key:
                    mark = ax.scatter([i], [visible[i]], facecolors=colors["selection"], edgecolors=colors["text"], zorder=5)
                    artists[series.name].append(mark)
    if spec.kind is K.SPARK:
        ax.set_axis_off()
    else:
        labels = spec.series[0].points
        stride = max(1, (len(labels)+4)//5)
        ax.set_xticks(range(0, len(labels), stride), [p.label for p in labels[::stride]], fontsize=8)


def _bars(ax, spec, style, colors, add, artists):
    labels = [p.label for p in spec.series[0].points]
    axis = np.arange(len(labels))
    base = np.zeros(len(labels))
    count = len(spec.series)
    stacked = spec.kind in (K.STACK_BAR, K.SHARE_BAR)
    horizontal = spec.kind is K.HORIZONTAL
    for index, series in enumerate(spec.series):
        values = np.asarray([np.nan if datum.value is None else datum.value for datum in series.points])
        color = style[index % 5]
        width = .72 if stacked else .78/count
        positions = axis if stacked else axis + width*(index-(count-1)/2)
        if horizontal:
            bars = ax.barh(positions, values, height=width, color=color)
        else:
            bars = ax.bar(positions, values, width=width, bottom=base if stacked else None,
                          color=color, hatch=HATCHES[index % 5])
        if stacked:
            base += np.nan_to_num(values)
        artists[series.name].extend(bars)
        for bar, datum in zip(bars, series.points, strict=True):
            add(bar, datum, series.name)
    if horizontal:
        ax.invert_yaxis()
        ax.set_yticks(axis, labels, fontsize=7)
        ax.set_ylabel("")
        ax.set_xlabel(spec.unit, color=colors["textMuted"], fontsize=8)
        ax.grid(axis="x", color=colors["border"], alpha=.25)
    else:
        stride = max(1, (len(labels)+7)//8)
        if count > 1:
            ax.figure.subplots_adjust(top=0.77)
        ax.set_xticks(axis[::stride], labels[::stride], fontsize=8, rotation=20 if len(labels) > 6 else 0)
        if spec.kind is K.SHARE_BAR:
            ax.set_ylim(0, 100)


def _heat(fig, ax, spec, colors, add):
    matrix = np.asarray([[point.value for point in series.points] for series in spec.series])
    high = max(1, int(np.max(matrix)))
    levels = np.unique(np.round(np.linspace(0, high + 1, min(high + 2, 6))).astype(int))
    surface, ink = np.asarray(to_rgb(colors["surface"])), np.asarray(to_rgb(colors["chart1"]))
    blends = [surface*(1-weight)+ink*weight for weight in np.linspace(.13, 1, len(levels)-1)]
    norm = BoundaryNorm(levels, len(blends))
    img = ax.imshow(matrix, aspect="auto", cmap=ListedColormap(blends), norm=norm)
    bar = fig.colorbar(img, ax=ax, fraction=.045, pad=.05, ticks=levels[:-1])
    bar.ax.tick_params(colors=colors["textMuted"], labelsize=7)
    ax.set_yticks(range(len(spec.series)), [series.name for series in spec.series])
    ax.set_xticks(range(0, 24, 3), [f"{hour:02d}" for hour in range(0, 24, 3)])
    for y, series in enumerate(spec.series):
        for x, point in enumerate(series.points):
            rect = ax.add_patch(Rectangle((x-.5, y-.5), 1, 1, fill=False, linewidth=0))
            add(rect, point, series.name)
    ax.set_xticks(np.arange(-0.5, matrix.shape[1], 1), minor=True)
    ax.set_yticks(np.arange(-0.5, matrix.shape[0], 1), minor=True)
    ax.tick_params(which="minor", length=0)
    ax.grid(False)
    ax.grid(which="minor", color=colors["border"], linewidth=.25, alpha=.5)


def _treemap(ax, spec, style, colors, add):
    ax.set_axis_off()
    total = sum(point.value or 0 for series in spec.series for point in series.points)
    if not total:
        ax.text(.5, .5, "No positive shares", ha="center", color=colors["text"], transform=ax.transAxes)
        return
    x = 0
    for index, series in enumerate(spec.series):
        group = sum(point.value or 0 for point in series.points)
        if not group:
            continue
        width, y = group/total, 0
        for offset, point in enumerate(series.points):
            if not point.value:
                continue
            height = point.value/group
            box = ax.add_patch(Rectangle((x, y), width, height, facecolor=colors["selection"],
                                         edgecolor=style[index % 5], linewidth=1.6, hatch=HATCHES[offset % 5] if height < .14 else ""))
            add(box, point, series.name)
            if width > .10 and height > .14:
                ax.text(x+width/2, y+height/2, f"{series.name}\n{point.label}", ha="center", va="center",
                        color=colors["text"], fontsize=8)
            y += height
        x += width
    ax.set(xlim=(0, 1), ylim=(0, 1))


def indicator(parent, spec, colors, select, *, height):
    """Draw a compact indicator using the common palette and accessible focus."""
    frame = ttk.Frame(parent, style="Card.TFrame", padding=(10, 8))
    ttk.Label(frame, text=spec.title, style="Card.TLabel").pack(anchor="w")
    canvas = tk.Canvas(frame, height=height, background=colors["surface"], highlightthickness=1,
                       highlightbackground=colors["surface"], highlightcolor=colors["text"], takefocus=True)
    frame.canvas = canvas
    canvas.pack(fill="both", expand=True)
    datum = spec.series[0].points[0]
    value, unit = datum.value, spec.unit
    actual = f"{formatted(value)}{unit if unit == '%' else ' ' + unit}" if value is not None else "Unavailable"
    fg, muted = colors["text"], colors["textMuted"]
    value_font = tkfont.Font(root=canvas, family="TkDefaultFont", size=23, weight="bold")
    largest = value_font.measure(formatted(value))

    def draw(_):
        w, h = canvas.winfo_width(), canvas.winfo_height()
        canvas.delete("all")
        kind = spec.kind
        if kind is K.KPI:
            value_font.configure(size=max(12, min(24, int(23*(w-8)/max(largest, 1)))))
            canvas.create_text(3, h*.37, text=formatted(value), anchor="w", fill=fg, font=value_font)
            canvas.create_text(4, h*.83, text=unit, anchor="w", fill=muted, font=("TkDefaultFont", 9))
        elif value is None or not isfinite(value):
            canvas.create_text(w/2, h*.43, text="No matching observations · unavailable", fill=fg)
        elif kind is K.RADIAL:
            radius = min(w*.34, h*.59)
            cx, cy = w/2, h*.78
            box = (cx-radius, cy-radius, cx+radius, cy+radius)
            low, high = spec.bounds
            to_angle = lambda value: 180 * min(1, max(0, (value-low)/(high-low)))
            previous = low
            cuts = (*spec.ranges, high) if len(spec.ranges) == 2 else (low+.7*(high-low), low+.85*(high-low), high)
            for band, end in zip(("danger", "warning", "success"), cuts, strict=True):
                canvas.create_arc(*box, start=180-to_angle(end), extent=to_angle(end)-to_angle(previous),
                                  style="arc", width=12, outline=colors[band])
                previous = end
            theta = pi * (1 - to_angle(value)/180)
            canvas.create_line(cx, cy, cx+radius*.82*cos(theta), cy-radius*.82*sin(theta), fill=fg, width=3)
            canvas.create_oval(cx-4, cy-4, cx+4, cy+4, fill=fg, outline=fg)
            canvas.create_text(cx, h*.41, text=actual, fill=fg, font=("TkDefaultFont", 22, "bold"))
            canvas.create_text(cx, cy+20, text=f"Target {formatted(spec.baseline)}% · Scale {low:g}–{high:g}%",
                               fill=muted)
        elif kind in (K.BULLET, K.PROGRESS):
            low, high = spec.bounds
            size = lambda n: 20+(w-40)*min(1, max(0, (n-low)/(high-low)))
            cy = h*.55
            canvas.create_rectangle(20, cy-10, w-20, cy+10, fill=colors["selection"], outline=colors["border"])
            previous = low
            for band, end in zip(("danger", "warning", "success"), (*spec.ranges, high)):
                if kind is K.BULLET and end > previous:
                    canvas.create_rectangle(size(previous), cy-10, size(end), cy+10, fill=colors[band], stipple="gray25", width=0)
                previous = end
            canvas.create_rectangle(20, cy-4, size(value), cy+4, fill=colors["chart1"], width=0)
            if spec.baseline is not None:
                marker = size(spec.baseline)
                canvas.create_line(marker, cy-15, marker, cy+15, fill=fg, width=3)
            canvas.create_text(w/2, cy-33, text=actual, fill=fg, font=("TkDefaultFont", 20, "bold"))
            if spec.baseline is not None:
                canvas.create_text(w/2, cy+32, text=f"Target {formatted(spec.baseline)} {unit}", fill=muted)
        else:
            color = colors["danger"] if value > 0 else colors["success"]
            canvas.create_text(w/2, h*.34, text="▲  Above limit" if value > 0 else "✓  Within limit",
                               fill=color, font=("TkDefaultFont", 15, "bold"))
            canvas.create_text(w/2, h*.61, text=actual, fill=fg, font=("TkDefaultFont", 21, "bold"))

    ttk.Label(frame, text=spec.note, style="Note.Card.TLabel", wraplength=330).pack(anchor="w")
    canvas.bind("<Configure>", draw)
    if datum.key is not None:
        canvas.bind("<Button-1>", lambda _: select(datum.key))
        canvas.bind("<Return>", lambda _: select(datum.key))
    return frame
