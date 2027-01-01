"""Render CSP-compatible styles from local, generated palette definitions."""

import json
from pathlib import Path


def _ink(accent: str, background: str, fallback: str) -> str:
    def lightness(color):
        rgb = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in rgb]
        return sum(v * weight for v, weight in zip(linear, (0.2126, 0.7152, 0.0722)))
    lo, hi = sorted((lightness(accent), lightness(background)))
    return accent if (hi + 0.05) / (lo + 0.05) >= 4.5 else fallback


def _rules(selector: str, tokens: dict) -> str:
    c = tokens["colors"]
    values = {
        "canvas": c["background"], "surface": c["surface"], "ink": c["text"], "muted": c["textMuted"],
        "line": c["border"], "input-line": c["border"], "accent": c["primary"], "on-accent": c["onPrimary"],
        "accent-hover": c["primaryHover"], "selection": c["selection"],
        "link": _ink(c["primary"], c["background"], c["text"]),
        "panel-link": _ink(c["primary"], c["surface"], c["text"]), "focus": c["text"],
        "danger": c["primary"], "on-danger": c["onPrimary"], "error-ink": c["text"],
        "success-bg": c["selection"], "warning-bg": c["selection"], "error-bg": c["selection"],
    }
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
