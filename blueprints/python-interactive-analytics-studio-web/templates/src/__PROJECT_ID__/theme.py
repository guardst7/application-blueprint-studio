"""Render CSP-compatible styles from local, generated palette definitions."""

import json
from pathlib import Path

LIGHT_SURFACE_CHARTS = ("#1463ab", "#087868", "#91409a", "#9b5100", "#ab3f61")
DARK_SURFACE_CHARTS = ("#8bc7ff", "#9adab2", "#e3adf3", "#f5c086", "#f7a8ba")
DEEP_CHARTS = ("#03162d", "#03201a", "#230925", "#241400", "#2c0817")
PALE_CHARTS = ("#e6f2ff", "#e7faee", "#faeafa", "#fff4e4", "#ffeaf0")


def _lightness(color: str) -> float:
    rgb = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in rgb]
    return sum(v * weight for v, weight in zip(linear, (0.2126, 0.7152, 0.0722)))


def _contrast(foreground: str, background: str) -> float:
    lo, hi = sorted((_lightness(foreground), _lightness(background)))
    return (hi + 0.05) / (lo + 0.05)


def _ink(accent: str, background: str, fallback: str) -> str:
    return accent if _contrast(accent, background) >= 4.5 else fallback


def _chart_colors(colors: dict) -> list[str]:
    """Choose distinct chart marks with at least 3:1 contrast on the surface."""
    surface = colors["surface"]
    dark_surface = _lightness(surface) < 0.18
    preferred = DARK_SURFACE_CHARTS if dark_surface else LIGHT_SURFACE_CHARTS
    reserve = PALE_CHARTS if dark_surface else DEEP_CHARTS
    choices = []
    for index, color in enumerate(preferred):
        role = colors.get(f"chart{index + 1}")
        candidates = (role, color, *preferred, *reserve)
        choices.append(next(candidate.lower() for candidate in candidates
                            if candidate and candidate.lower() not in choices and _contrast(candidate, surface) >= 3))
    return choices


def _rules(selector: str, tokens: dict) -> str:
    c = tokens["colors"]
    values = {
        "canvas": c["background"], "surface": c["surface"], "ink": c["text"], "muted": c["textMuted"],
        "line": c["border"], "input-line": c["border"], "accent": c["primary"], "on-accent": c["onPrimary"],
        "accent-hover": c["primaryHover"], "selection": c["selection"],
        "link": _ink(c["primary"], c["background"], c["text"]),
        "panel-link": _ink(c["primary"], c["surface"], c["text"]), "focus": c["text"],
    }
    values.update({f"chart-{index}": color for index, color in enumerate(_chart_colors(c), 1)})
    scheme = "dark" if tokens.get("variant", "").lower() == "dark" else "light"
    declarations = "".join(f"--{name}:{value};" for name, value in values.items())
    return f"{selector}{{color-scheme:{scheme};{declarations}}}"


def load_theme() -> tuple[dict, str]:
    """Return chooser configuration and a same-origin stylesheet with the default applied."""
    bundle = json.loads(Path(__file__).with_name("palette-bundle.json").read_text(encoding="utf-8"))
    styles = []
    for item in bundle["palettes"]:
        selector = f':root[data-palette="{item["id"]}"]'
        if item["id"] == bundle["default"]:
            selector += ",:root:not([data-palette])"
        styles.append(_rules(selector, item["tokens"]))
    return bundle, "\n".join(styles)
