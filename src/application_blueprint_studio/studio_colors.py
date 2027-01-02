"""Adapt installed sRGB palette tokens to the Studio desktop color roles."""

from .palettes import contrast_ratio, incompatibility


def studio_palette_issue(tokens: dict) -> str | None:
    """Validate the required Studio surfaces and text before applying a palette."""
    return incompatibility({"required_roles": ("background", "surface", "text"),
                            "contrast_pairs": (("text", "background"), ("text", "surface"))}, tokens)


def studio_colors(theme: str, tokens: dict | None = None) -> dict[str, str]:
    """Resolve built-in colors and apply readable optional roles from a Studio palette."""
    if tokens:
        color = tokens["colors"]["background"]
        theme = "dark" if contrast_ratio(color, "#ffffff") > contrast_ratio(color, "#000000") else "light"
    if theme == "dark":
        colors = dict(background="#171c24", text="#edf2f7", field="#232b36", accent="#3976aa",
                      muted="#aab6c4", border="#394453", sidebar="#11161d", removed="#402b32",
                      added="#243d34", warning="#3d3222", warning_text="#f8dfb0")
    else:
        colors = dict(background="#f5f7fa", text="#1c2835", field="#ffffff", accent="#1769aa",
                      muted="#596979", border="#d5dde6", sidebar="#eaf0f6", removed="#fbe9e9",
                      added="#e6f4ea", warning="#fff2d8", warning_text="#67430f")
    colors.update(on_accent="#ffffff", hover=colors["accent"], selection=colors["accent"], on_selection="#ffffff")
    if not tokens:
        return colors

    source = tokens["colors"]
    colors.update(background=source["background"], field=source["surface"], text=source["text"])
    muted = source.get("textMuted", colors["muted"])
    colors["muted"] = muted if all(contrast_ratio(muted, colors[role]) >= 4.5 for role in ("field", "background")) else colors["text"]
    colors["border"] = source.get("border", colors["border"])
    navigation = source.get("navigation", colors["field"])
    colors["sidebar"] = navigation if contrast_ratio(colors["text"], navigation) >= 4.5 else colors["field"]
    for role in ("removed", "added"):
        if contrast_ratio(colors["text"], colors[role]) < 4.5:
            colors[role] = colors["field"]

    def foreground(background: str, preferred: str) -> str:
        if contrast_ratio(preferred, background) >= 4.5:
            return preferred
        return max(("#000000", "#ffffff"), key=lambda ink: contrast_ratio(ink, background))

    colors["accent"] = source.get("primary", colors["accent"])
    colors["on_accent"] = foreground(colors["accent"], source.get("onPrimary", colors["on_accent"]))
    hover = source.get("primaryHover", colors["accent"])
    colors["hover"] = hover if contrast_ratio(colors["on_accent"], hover) >= 4.5 else colors["accent"]
    colors["selection"] = source.get("selection", colors["accent"])
    colors["on_selection"] = foreground(colors["selection"], colors["text"])
    return colors
