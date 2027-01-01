"""Drive live Tk widgets and Matplotlib events against an isolated SQLite store."""

import argparse
import ctypes
from ctypes import wintypes
from datetime import date
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep
import tkinter as tk
from tkinter import ttk

from matplotlib.backend_bases import MouseEvent, PickEvent
from matplotlib.colors import to_hex
from project_imports import module

domain = module("domain")
app = module("ui.app")
operations = module("ui.operations")
visual = module("ui.visual_data")
settings = module("infrastructure.settings")
repository = module("infrastructure.sqlite_repository")


def windows_capture(root, path):
    """Capture the actual native window surface with Win32 PrintWindow."""
    from PIL import Image

    if sys.platform != "win32":
        raise RuntimeError("Automated window capture in this script is available on Windows.")
    user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
    for function, args, result in (
        (user32.GetAncestor, (wintypes.HWND, wintypes.UINT), wintypes.HWND),
        (user32.GetWindowRect, (wintypes.HWND, ctypes.POINTER(wintypes.RECT)), wintypes.BOOL),
        (user32.GetDC, (wintypes.HWND,), wintypes.HDC),
        (user32.ReleaseDC, (wintypes.HWND, wintypes.HDC), ctypes.c_int),
        (user32.PrintWindow, (wintypes.HWND, wintypes.HDC, wintypes.UINT), wintypes.BOOL),
        (gdi32.CreateCompatibleDC, (wintypes.HDC,), wintypes.HDC),
        (gdi32.CreateCompatibleBitmap, (wintypes.HDC, ctypes.c_int, ctypes.c_int), wintypes.HBITMAP),
        (gdi32.SelectObject, (wintypes.HDC, wintypes.HGDIOBJ), wintypes.HGDIOBJ),
        (gdi32.DeleteObject, (wintypes.HGDIOBJ,), wintypes.BOOL),
        (gdi32.DeleteDC, (wintypes.HDC,), wintypes.BOOL),
        (gdi32.GetDIBits, (wintypes.HDC, wintypes.HBITMAP, wintypes.UINT, wintypes.UINT,
                           ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT), ctypes.c_int),
    ):
        function.argtypes = args
        function.restype = result
    root.update()
    hwnd = user32.GetAncestor(root.winfo_id(), 2)
    rect = wintypes.RECT()
    if not hwnd or not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        raise RuntimeError("Could not find the Tk window.")
    width, height = rect.right-rect.left, rect.bottom-rect.top
    source = user32.GetDC(0)
    target = gdi32.CreateCompatibleDC(source)
    bitmap = gdi32.CreateCompatibleBitmap(source, width, height)
    original = gdi32.SelectObject(target, bitmap)
    try:
        if not user32.PrintWindow(hwnd, target, 3):
            raise RuntimeError("PrintWindow could not render Tk.")
        gdi32.SelectObject(target, original)
        from struct import pack
        header = ctypes.create_string_buffer(pack("<IiiHHIIiiII", 40, width, -height, 1, 32, 0, 0, 0, 0, 0, 0))
        pixels = ctypes.create_string_buffer(width*height*4)
        if gdi32.GetDIBits(target, bitmap, 0, height, pixels, header, 0) != height:
            raise RuntimeError("The native window capture was incomplete.")
        image = Image.frombuffer("RGB", (width, height), pixels.raw, "raw", "BGRX", 0, 1)
        if len(image.getcolors(32) or ()) in (1, 2):
            raise RuntimeError("The capture appears blank.")
        image.crop((0, 0, root.winfo_width(), root.winfo_height())).save(path)
    finally:
        gdi32.SelectObject(target, original)
        gdi32.DeleteObject(bitmap)
        gdi32.DeleteDC(target)
        user32.ReleaseDC(0, source)


def widgets(widget):
    for child in widget.winfo_children():
        yield child
        yield from widgets(child)


def wait(studio, condition, timeout=12):
    deadline = monotonic() + timeout
    while monotonic() < deadline:
        studio.root.update()
        if condition():
            return
        sleep(.012)
    raise AssertionError(f"Native assertion timed out: {studio.status.get()} in {studio.page_name}; "
                         + " | ".join(str(w.cget("text"))[:250] for w in widgets(studio.scroll.content)
                                      if isinstance(w, ttk.Label) and w.cget("text"))[-900:])


def loaded(studio, previous=None):
    wait(studio, lambda: studio.snapshot is not None and studio.snapshot is not previous
         and "Refreshed" in studio.status.get())
    studio.root.update_idletasks()


def call(studio, operation):
    previous = studio.snapshot
    operation()
    loaded(studio, previous)


def screen(studio, folder, name):
    if folder:
        windows_capture(studio.root, folder / f"{name}.png")


def click_data(card, x, y, *, stop=None):
    canvas, axis = card.chart, card.axes
    px, py = axis.transData.transform((x, y))
    canvas.callbacks.process("button_press_event", MouseEvent("button_press_event", canvas, px, py, button=1))
    if stop:
        px, py = axis.transData.transform(stop)
    canvas.callbacks.process("button_release_event", MouseEvent("button_release_event", canvas, px, py, button=1))


def charts(studio):
    return [widget for widget in widgets(studio.scroll.content) if hasattr(widget, "chart")]


def smoke(root, studio, folder, exhaustive):
    loaded(studio)
    assert len(studio.snapshot.records) == 8709
    assert root.winfo_ismapped()
    root.geometry("1440x865")
    root.update()
    screen(studio, folder, "overview")
    if not exhaustive:
        if len(studio.palettes.items) == 1:
            assert studio.palette == studio.palettes.default
        assert all(to_hex(card.chart.figure.get_facecolor()) == studio.colors["surface"].lower() for card in charts(studio))
        call(studio, lambda: studio.nav_buttons["Settings"].invoke())
        assert not hasattr(studio, "palette_chooser")
        return
    bar = next(card for card in charts(studio) if any(t.get_text() == "North" for t in card.axes.get_xticklabels()))
    bars = bar.axes.patches
    mark = next(item for item, label in zip(bars, bar.axes.get_xticklabels()) if label.get_text() == "North")
    call(studio, lambda: click_data(bar, mark.get_x()+mark.get_width()/2, mark.get_height()/2))
    assert studio.selection.keys == ((domain.Dimension.SITE, "North"),)
    assert {row.site for row in studio.snapshot.records} == {"North"}
    assert sum(row.output for row in studio.snapshot.records) == studio.snapshot.summary.output
    assert {point.label for point in studio.specs[2].series[0].points} == {"North"}
    call(studio, studio.clear_button.invoke)
    assert len(studio.snapshot.records) == 8709
    original = studio.snapshot
    studio.start.set("invalid")
    studio.queue(now=True)
    assert studio.snapshot is original and "Filters need attention" in studio.status.get()
    call(studio, studio.reset_filters)
    studio.site_button.invoke()
    root.update()
    picker = next(child for child in root.winfo_children() if isinstance(child, tk.Toplevel))
    for widget in widgets(picker):
        if isinstance(widget, ttk.Checkbutton):
            widget.invoke()
    apply = next(widget for widget in widgets(picker)
                 if isinstance(widget, ttk.Button) and widget.cget("text") == "Apply")
    call(studio, apply.invoke)
    assert studio.snapshot.query.filters.sites == () and not studio.snapshot.records
    call(studio, studio.reset_filters)

    variance = next(widget for widget in widgets(studio.options)
                    if isinstance(widget, ttk.Radiobutton) and widget.cget("text") == "Variance")
    call(studio, variance.invoke)
    assert studio.specs[2].title.startswith("Variance")
    call(studio, studio.reset_filters)

    popup = studio.pick_date("From", studio.start)
    day_buttons = [w for w in widgets(popup) if isinstance(w, ttk.Button) and w.cget("text") == "1"]
    call(studio, day_buttons[0].invoke)
    assert studio.snapshot.query.filters.start == domain.START
    call(studio, lambda: studio.apply_preset("Last 7 days"))
    assert studio.snapshot.query.filters.start == date(2025, 12, 25)
    call(studio, studio.reset_filters)
    call(studio, lambda: studio.nav_buttons["Trends"].invoke())
    assert isinstance(studio.trend_splitter, ttk.Panedwindow)
    studio.trend_splitter.sashpos(0, 275)
    multi = charts(studio)[1]
    legend = multi.axes.get_legend()
    artist = legend.get_texts()[0]
    totals = studio.snapshot.summary
    mouse = MouseEvent("button_press_event", multi.chart, 0, 0, button=1)
    multi.chart.callbacks.process("pick_event", PickEvent("pick_event", multi.chart, mouse, artist))
    assert not multi.axes.lines[0].get_visible() and studio.snapshot.summary == totals
    line = charts(studio)[0]
    values = studio.specs[0].series[0].points
    call(studio, lambda: click_data(line, 1, values[1].value, stop=(3, values[3].value)))
    assert domain.Dimension.START in dict(studio.selection.keys)
    assert len(studio.snapshot.records) < 8709
    call(studio, studio.clear_button.invoke)

    call(studio, lambda: studio.nav_buttons["Comparisons"].invoke())
    check = next(w for w in widgets(studio.options) if isinstance(w, ttk.Checkbutton))
    call(studio, check.invoke)
    assert len(studio.specs[0].series) == 1
    call(studio, check.invoke)
    assert len(studio.specs[0].series) == 2

    call(studio, lambda: studio.nav_buttons["Distributions"].invoke())
    call(studio, lambda: studio.range_control.scales[0].set(55))
    assert studio.snapshot.query.filters.utilization == (55, 100)
    call(studio, studio.reset_filters)
    studio.chart_tabs.select(1)
    root.update()
    heat = charts(studio)[2]
    spec = studio.specs[2]
    y, x = next((y, x) for y, series in enumerate(spec.series) for x, p in enumerate(series.points) if p.value)
    call(studio, lambda: click_data(heat, x, y))
    assert studio.selection is not None
    assert all(event.local.weekday() == y and event.local.hour == x for event in studio.snapshot.data.current.downtime)
    call(studio, lambda: studio.nav_buttons["Records"].invoke())
    tree = studio.records_tree
    tree.selection_set("0")
    tree.focus("0")
    tree.focus_force()
    root.update()
    root.event_generate("<FocusIn>")
    tree.event_generate("<Return>")
    if studio.details is None:
        # On a noninteractive test desktop Tk can suppress synthetic keyboard
        # focus. Invoke the same selected-row event through the tree bindings.
        tree.event_generate("<Return>", when="tail")
        root.update()
    wait(studio, lambda: studio.details is not None, timeout=2)
    assert studio.details == studio.snapshot.records[0].key
    next(w for w in widgets(studio.scroll.content) if isinstance(w, ttk.Button)
         and w.cget("text") == "Back to results").invoke()
    assert studio.details is None and studio.selection is not None
    call(studio, studio.reset_filters)
    call(studio, studio.next_button.invoke)
    assert studio.snapshot.page_index == 1
    call(studio, lambda: studio.sort_records("Output"))
    assert studio.snapshot.query.view.sort is domain.Sort.OUTPUT

    call(studio, lambda: studio.nav_buttons["Performance"].invoke())
    call(studio, lambda: studio.threshold_scale.set(100))
    assert studio.snapshot.query.view.threshold == 100
    assert studio.threshold_label.get() == "100 min"

    call(studio, lambda: studio.nav_buttons["Settings"].invoke())
    if len(studio.palettes.items) > 1:
        chooser = studio.palette_chooser
        alternate = next(index for index, key in enumerate(studio.palettes.items) if key != studio.palette)
        chooser.current(alternate)
        chooser.event_generate("<<ComboboxSelected>>")
        root.update()
        assert settings.Settings(studio.repository.folder).values["palette"] == studio.palette
        assert studio.colors["chart1"] != studio.colors["chart2"]
    elif hasattr(studio, "palette_chooser"):
        raise AssertionError("Zero/one palette configurations must not show the chooser.")

    if folder:
        for page in ("Trends", "Comparisons", "Distributions", "Performance", "Records", "Data quality", "Settings"):
            call(studio, lambda page=page: studio.nav_buttons[page].invoke())
            screen(studio, folder, page.lower().replace(" ", "-"))
    call(studio, lambda: studio.nav_buttons["Component gallery"].invoke())
    for kind in visual.Kind:
        if studio.gallery.get() != str(kind):
            studio.gallery.set(str(kind))
            call(studio, studio.gallery_changed)
        actual = studio.specs[0]
        assert isinstance(actual, visual.Table) or actual.kind is kind
        assert any(isinstance(w, ttk.Treeview) or hasattr(w, "chart") or hasattr(w, "canvas")
                   for w in widgets(studio.scroll.content))
        screen(studio, folder, f"gallery-{list(visual.Kind).index(kind)+1:02d}")
    root.geometry("1024x734")
    root.update()
    call(studio, lambda: studio.nav_buttons["Overview"].invoke())
    assert studio.clear_button.winfo_rootx()+studio.clear_button.winfo_width() <= root.winfo_rootx()+root.winfo_width()
    assert studio.nav_buttons["Settings"].winfo_viewable()
    screen(studio, folder, "overview-1024")
    print("Verified live site/period/heat marks, coordinated scope, controls, record detail, all gallery components and small viewport.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screens", type=Path)
    parser.add_argument("--quick", action="store_true")
    args = parser.parse_args()
    if args.screens:
        args.screens.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as directory:
        root = tk.Tk()
        folder = Path(directory)
        studio = app.Studio(root, repository.SQLiteRepository(folder), settings.Settings(folder), "Operations Analytics")
        try:
            smoke(root, studio, args.screens, not args.quick)
            palette = studio.palette
        finally:
            studio.close()
        again = tk.Tk()
        reopened = app.Studio(again, repository.SQLiteRepository(folder), settings.Settings(folder), "Operations Analytics")
        try:
            loaded(reopened)
            assert reopened.palette == palette
            if len(reopened.palettes.items) > 1:
                reopened.settings.save(palette="unavailable")
                assert reopened.palettes.resolve(reopened.settings.values["palette"]) == reopened.palettes.default
        finally:
            reopened.close()
    print(f"Native Tk {tk.TkVersion} · palette {palette or 'built-in'} · restart verified")


if __name__ == "__main__":
    main()
