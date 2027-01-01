"""Resolve the generated ABS palette bundle and apply accessible ttk styles."""

import json
from pathlib import Path
import re
from tkinter import ttk

DEFAULT = {
    "background": "#eff4f7", "surface": "#ffffff", "text": "#172f41", "textMuted": "#4d6576",
    "border": "#859aa9", "primary": "#126b64", "primaryHover": "#0c544f",
    "onPrimary": "#ffffff", "selection": "#d6ebe8", "navigation": "#142c3e",
    "onNavigation": "#f0fafb", "chart1": "#126b64", "chart2": "#285fc0",
    "chart3": "#a14b16", "chart4": "#834caf", "chart5": "#b02d63",
    "success": "#24744d", "warning": "#a45415", "danger": "#a43d42",
}
PAIRS = (("text", "background"), ("text", "surface"), ("text", "selection"),
         ("textMuted", "background"), ("textMuted", "surface"), ("onPrimary", "primary"),
         ("onPrimary", "primaryHover"))
REQUIRED = tuple(dict.fromkeys(role for pair in PAIRS for role in pair)) + ("border",)
OPTIONAL = ("navigation", "onNavigation", "chart1", "chart2", "chart3", "chart4", "chart5",
            "success", "warning", "danger")


def contrast(first, second):
    def luminance(color):
        channels = [int(color[i:i+2], 16) / 255 for i in (1, 3, 5)]
        channels = [value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
                    for value in channels]
        return sum(a*b for a, b in zip(channels, (0.2126, 0.7152, 0.0722), strict=True))
    low, high = sorted((luminance(first), luminance(second)))
    return (high + 0.05) / (low + 0.05)


def readable_mark(color, surface, text, minimum):
    """Adjust a mark toward the verified text color while preserving its hue."""
    start = tuple(int(color[i:i+2], 16) for i in (1, 3, 5))
    target = tuple(int(text[i:i+2], 16) for i in (1, 3, 5))
    for step in range(11):
        candidate = "#" + "".join(
            f"{round((component*(10-step) + end*step)/10):02x}"
            for component, end in zip(start, target, strict=True)
        )
        if contrast(candidate, surface) >= minimum:
            return candidate
    return text


class Palettes:
    def __init__(self, path: Path | None = None):
        self.items = {}
        self.default = None
        path = path or Path(__file__).parents[1] / "palette-bundle.json"
        if not path.exists():
            return
        try:
            bundle = json.loads(path.read_text(encoding="utf-8"))
            for item in bundle["palettes"]:
                tokens = item["tokens"]
                colors = {role: value for role, value in tokens["colors"].items()
                          if isinstance(value, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", value)}
                if all(role in colors for role in REQUIRED) and all(
                    contrast(colors[fg], colors[bg]) >= 4.5 for fg, bg in PAIRS
                ):
                    self.items[item["id"]] = (tokens["name"], colors)
            self.default = bundle["default"] if bundle["default"] in self.items else next(iter(self.items), None)
        except (ValueError, TypeError, KeyError, AttributeError, OSError):
            self.items, self.default = {}, None

    def resolve(self, saved):
        return saved if len(self.items) > 1 and saved in self.items else self.default

    def colors(self, saved):
        key = self.resolve(saved)
        if key is None:
            return dict(DEFAULT)
        _, tokens = self.items[key]
        theme = dict(tokens)
        nav, fg = tokens.get("navigation"), tokens.get("onNavigation")
        if not nav or not fg or contrast(nav, fg) < 4.5:
            theme.update(navigation=tokens["surface"], onNavigation=tokens["text"])
        for role in OPTIONAL[2:]:
            color = tokens.get(role, DEFAULT[role])
            theme[role] = readable_mark(color, tokens["surface"], tokens["text"],
                                        3 if role.startswith("chart") else 4.5)
        return theme


def install(root, c):
    root.configure(background=c["background"])
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", background=c["background"], foreground=c["text"],
                    bordercolor=c["border"], focuscolor=c["text"],
                    font=("TkDefaultFont", 10))
    for name in ("TEntry", "TCombobox", "TSpinbox", "Treeview"):
        style.configure(name, fieldbackground=c["surface"], foreground=c["text"],
                        selectbackground=c["selection"], selectforeground=c["text"],
                        insertcolor=c["text"], arrowcolor=c["text"], lightcolor=c["surface"],
                        darkcolor=c["surface"])
        style.map(name, fieldbackground=[("readonly", c["surface"])],
                  foreground=[("disabled", c["textMuted"]), ("readonly", c["text"])])
    for name in ("TButton", "TCheckbutton", "TRadiobutton", "TNotebook.Tab"):
        style.configure(name, padding=(8, 5), background=c["surface"])
        style.map(name, background=[("pressed", c["selection"]), ("selected", c["selection"]),
                                    ("active", c["selection"])],
                  foreground=[("disabled", c["textMuted"]), ("!disabled", c["text"])])
    style.configure("Primary.TButton", background=c["primary"], foreground=c["onPrimary"])
    style.map("Primary.TButton", background=[("active", c["primaryHover"])],
              foreground=[("active", c["onPrimary"])])
    style.configure("Nav.TFrame", background=c["navigation"])
    style.configure("Nav.TLabel", background=c["navigation"], foreground=c["onNavigation"], font=("TkDefaultFont", 12, "bold"))
    style.configure("Nav.TButton", anchor="w", padding=(12, 7), background=c["navigation"], foreground=c["onNavigation"],
                    bordercolor=c["navigation"], lightcolor=c["navigation"], darkcolor=c["navigation"], focuscolor=c["onNavigation"])
    style.map("Nav.TButton", background=[("active", c["selection"]), ("focus", c["selection"])],
              foreground=[("active", c["text"]), ("focus", c["text"]), ("!disabled", c["onNavigation"])])
    style.configure("Active.Nav.TButton", background=c["selection"], foreground=c["text"])
    style.map("Active.Nav.TButton", foreground=[("!disabled", c["text"])])
    style.configure("Title.TLabel", font=("TkDefaultFont", 22, "bold"))
    style.configure("Section.TLabel", font=("TkDefaultFont", 13, "bold"))
    style.configure("Muted.TLabel", foreground=c["textMuted"])
    style.configure("Card.TFrame", background=c["surface"], borderwidth=1, relief="solid")
    style.configure("Card.TLabel", background=c["surface"], foreground=c["text"], font=("TkDefaultFont", 11, "bold"))
    style.configure("Note.Card.TLabel", background=c["surface"], foreground=c["textMuted"], font=("TkDefaultFont", 9))
    style.configure("Treeview", background=c["surface"], rowheight=24)
    style.map("Treeview", background=[("selected", c["selection"])], foreground=[("selected", c["text"])])
    style.configure("Treeview.Heading", background=c["background"], foreground=c["text"])
    style.configure("TScale", troughcolor=c["selection"], sliderlength=18)
    style.configure("Horizontal.TProgressbar", background=c["primary"], troughcolor=c["selection"])
    style.configure("Vertical.TScrollbar", background=c["surface"], troughcolor=c["background"],
                    arrowcolor=c["textMuted"], bordercolor=c["border"], lightcolor=c["surface"], darkcolor=c["surface"])
    root.option_add("*TCombobox*Listbox.background", c["surface"])
    root.option_add("*TCombobox*Listbox.foreground", c["text"])
    root.option_add("*TCombobox*Listbox.selectBackground", c["selection"])
    root.option_add("*TCombobox*Listbox.selectForeground", c["text"])
