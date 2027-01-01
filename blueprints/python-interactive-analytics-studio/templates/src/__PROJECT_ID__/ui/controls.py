"""Native calendar, multi-selector, dual-bound filter and scrolling surface."""

import calendar
from datetime import date
import tkinter as tk
from tkinter import ttk


def calendar_popup(parent, chosen, commit, title):
    """Show a keyboard-operable month and return one ISO calendar date."""
    dialog = tk.Toplevel(parent)
    dialog.title(title)
    dialog.transient(parent.winfo_toplevel())
    dialog.resizable(False, False)
    dialog.bind("<Escape>", lambda _: dialog.destroy())
    dialog.grab_set()
    frame = ttk.Frame(dialog, padding=12)
    frame.pack(fill="both", expand=True)
    month = chosen.replace(day=1)

    def pick(day):
        commit(day)
        dialog.destroy()

    def move(offset):
        nonlocal month
        year, index = divmod(month.year*12 + month.month - 1 + offset, 12)
        if 1 <= year <= 9999:
            month = date(year, index+1, 1)
            render()

    def render():
        for child in frame.winfo_children():
            child.destroy()
        previous = ttk.Button(frame, text="‹", width=3, command=lambda: move(-1))
        previous.grid(row=0, column=0)
        ttk.Label(frame, text=month.strftime("%B %Y"), style="Section.TLabel").grid(row=0, column=1, columnspan=5)
        ttk.Button(frame, text="›", width=3, command=lambda: move(1)).grid(row=0, column=6)
        for index in range(7):
            ttk.Label(frame, text=calendar.day_abbr[index]).grid(row=1, column=index, pady=4)
        focus = previous
        for row, week in enumerate(calendar.Calendar().monthdayscalendar(month.year, month.month), 2):
            for column, number in enumerate(week):
                if number:
                    day = month.replace(day=number)
                    button = ttk.Button(frame, text=str(number), width=3, command=lambda day=day: pick(day),
                                        style="Primary.TButton" if day == chosen else "TButton")
                    button.grid(row=row, column=column, padx=1, pady=1)
                    if day == chosen:
                        focus = button
        focus.focus_set()

    render()
    return dialog


def choose_many(parent, choices, current, commit, title, colors):
    dialog = tk.Toplevel(parent)
    dialog.title(title)
    dialog.transient(parent.winfo_toplevel())
    dialog.bind("<Escape>", lambda _: dialog.destroy())
    dialog.grab_set()
    panel = ttk.Frame(dialog, padding=12)
    panel.pack(fill="both", expand=True)
    ttk.Label(panel, text="Select any combination. No checked items means no results.").pack(anchor="w")
    values = {choice: tk.BooleanVar(value=choice in (choices if current is None else current)) for choice in choices}
    for choice, state in values.items():
        ttk.Checkbutton(panel, text=choice, variable=state).pack(anchor="w", pady=1)
    buttons = ttk.Frame(panel)
    buttons.pack(fill="x", pady=(8, 0))

    def finish(result):
        commit(result)
        dialog.destroy()

    ttk.Button(buttons, text="All (unrestricted)", command=lambda: finish(None)).pack(side="left")
    apply = ttk.Button(buttons, text="Apply", style="Primary.TButton",
                       command=lambda: finish(tuple(choice for choice in choices if values[choice].get())))
    apply.pack(side="right")
    apply.focus_set()
    return dialog


class RangeSlider(ttk.Frame):
    """A two-thumb control with linked scales and ordered inclusive integer bounds."""

    def __init__(self, parent, callback, low, high):
        super().__init__(parent)
        self.callback = callback
        self.low, self.high = tk.DoubleVar(value=low), tk.DoubleVar(value=high)
        self.value = tk.StringVar()
        ttk.Label(self, text="Utilization range").grid(row=0, column=0, sticky="w")
        self.scales = (
            ttk.Scale(self, from_=0, to=100, length=89, variable=self.low, command=lambda _: self.changed(True)),
            ttk.Scale(self, from_=0, to=100, length=89, variable=self.high, command=lambda _: self.changed(False)),
        )
        for index, (label, scale) in enumerate(zip(("Min", "Max"), self.scales, strict=True), 1):
            ttk.Label(self, text=label, style="Muted.TLabel").grid(row=0, column=index*2-1, padx=(6, 1))
            scale.grid(row=0, column=index*2, sticky="w")
        ttk.Label(self, textvariable=self.value, width=12).grid(row=0, column=5, padx=5)
        self.update_label()

    def changed(self, lower):
        low, high = self.bounds()
        if low > high:
            (self.high if lower else self.low).set(low if lower else high)
        self.update_label()
        self.callback()

    def bounds(self):
        return round(self.low.get()), round(self.high.get())

    def update_label(self):
        low, high = self.bounds()
        self.value.set(f"{low}–{high}%")


class ScrollPage(ttk.Frame):
    def __init__(self, parent, colors):
        super().__init__(parent)
        self.canvas = tk.Canvas(self, highlightthickness=0, background=colors["background"])
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        bar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        bar.grid(row=0, column=1, sticky="ns")
        self.canvas.configure(yscrollcommand=bar.set)
        self.content = ttk.Frame(self.canvas, padding=(3, 3, 8, 10))
        self.window = self.canvas.create_window(0, 0, window=self.content, anchor="nw")
        self.canvas.bind("<Configure>", lambda event: self.canvas.itemconfigure(self.window, width=event.width))
        self.content.bind("<Configure>", lambda _: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<MouseWheel>", self.wheel)
        self.canvas.bind("<Button-4>", self.wheel)
        self.canvas.bind("<Button-5>", self.wheel)

    def wheel(self, event):
        if event.num == 4:
            delta = -3
        elif event.num == 5:
            delta = 3
        else:
            delta = -max(-3, min(3, event.delta // 40))
        self.canvas.yview_scroll(delta, "units")
        return "break"
