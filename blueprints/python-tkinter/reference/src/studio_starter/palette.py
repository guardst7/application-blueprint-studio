"""Map a generated palette bundle to the Tkinter application's color roles."""

import json
from pathlib import Path


DEFAULT = {
    "name": "Studio default",
    "colors": {
        "background": "#f2f5f8", "surface": "#ffffff", "text": "#142437",
        "textMuted": "#485d73", "border": "#8094a8", "primary": "#00645f",
        "onPrimary": "#ffffff", "primaryHover": "#004d49", "selection": "#d4eae7",
        "secondaryHover": "#e5edf5", "navigation": "#e7edf3", "line": "#cbd6e1", "focus": "#104fb3",
        "danger": "#a42338", "onDanger": "#ffffff",
    },
}


class Palettes:
    """Read the independent generated snapshot and resolve persisted choices."""

    def __init__(self) -> None:
        path = Path(__file__).with_name("palette-bundle.json")
        # The ungenerated reference source uses its built-in default.
        bundle = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {"default": None, "palettes": []}
        self.tokens = {item["id"]: item["tokens"] for item in bundle["palettes"]}
        self.default = bundle["default"]

    def resolve(self, preference: str | None) -> str | None:
        return preference if len(self.tokens) > 1 and preference in self.tokens else self.default

    def colors(self, preference: str | None) -> dict:
        """Use paired colors for actions and readable common colors on data controls."""
        imported = self.tokens.get(self.resolve(preference))
        colors = (imported or DEFAULT)["colors"]
        # Only the blueprint default uses its private roles. Imported extensions
        # are preserved in the bundle and need an explicit, paired adapter here.
        extra = DEFAULT["colors"] if imported is None else {}
        return {
            "canvas": colors["background"], "panel": colors["surface"], "nav": extra.get("navigation", colors["surface"]),
            "text": colors["text"], "muted": colors["textMuted"], "border": colors["border"],
            "line": extra.get("line", colors["border"]), "accent": colors["primary"],
            "on_accent": colors["onPrimary"], "accent_hover": colors["primaryHover"],
            "hover": extra.get("secondaryHover", colors["selection"]), "selected": colors["selection"],
            "focus": extra.get("focus", colors["text"]),
            "error": extra.get("danger", colors["primary"]), "on_error": extra.get("onDanger", colors["onPrimary"]),
        }
