"""Render a completed wizard run on the Tk thread using its reviewed snapshot."""

from __future__ import annotations

from collections.abc import Callable
import json
from pathlib import Path
import tkinter as tk
from tkinter import ttk

from .metadata import METADATA_FIELDS


class ResultView:
    """Present the user-facing outcome, with exact evidence available on demand."""

    def __init__(self, app, frame: ttk.Frame, plan: dict, metadata: dict, result: dict, seconds: float | None,
                 *, copy_command: Callable[[], None], back_to_review: Callable[[], None]) -> None:
        self.app = app
        recovery = result.get("publication_pending_recovery")
        ready = result.get("verification") == "passed" and not recovery and "status" not in result
        status = result.get("status", "failed")
        colors = app.palette
        style = ttk.Style(frame)
        banner_color = colors["added" if ready else "removed" if recovery or status != "cancelled" else "sidebar"]
        style.configure("ResultBanner.TFrame", background=banner_color)
        style.configure("ResultBanner.TLabel", background=banner_color)
        style.configure("ResultTitle.TLabel", background=banner_color, font=("TkDefaultFont", 17, "bold"))
        style.configure("ResultCard.TFrame", background=colors["field"], bordercolor=colors["border"],
                        lightcolor=colors["border"], darkcolor=colors["border"])
        style.configure("ResultCard.TLabel", background=colors["field"])
        style.configure("ResultField.TLabel", background=colors["field"], foreground=colors["muted"],
                        font=("TkDefaultFont", 10, "bold"))
        style.configure("ResultHeading.TLabel", background=colors["field"], font=("TkDefaultFont", 12, "bold"))

        footer = ttk.Frame(frame)
        footer.pack(side="bottom", fill="x", pady=(10, 0))
        tk.Frame(footer, height=1, background=colors["border"]).pack(fill="x", pady=(0, 8))
        ttk.Button(footer, text="Done", command=lambda: app.show("Projects")).pack(side="right")
        if ready:
            destination = Path(result["destination"])
            ttk.Button(footer, text="Open project folder", style="Primary.TButton",
                       command=lambda: app.open_path(destination)).pack(side="left", padx=(0, 8))
            readme = next((item["path"] for item in plan["files"]
                           if item["action"] != "directory" and item["path"].casefold() in {"readme.md", "readme.txt"}), None)
            if readme:
                ttk.Button(footer, text="Open README", command=lambda: app.open_path(destination / readme)).pack(side="left")
            ttk.Button(footer, text="New Project", command=lambda: app.show("New Project")).pack(side="right", padx=8)
        else:
            ttk.Button(footer, text="Back to review", command=back_to_review).pack(side="left")

        body = app.scroll_form(frame)
        self.canvas = body.master
        self.canvas.configure(takefocus=True)
        for key, amount in (("<Up>", -1), ("<Down>", 1), ("<Prior>", -1), ("<Next>", 1)):
            units = "units" if key in ("<Up>", "<Down>") else "pages"
            self.canvas.bind(key, lambda _, count=amount, unit=units: self.canvas.yview_scroll(count, unit))

        banner = ttk.Frame(body, style="ResultBanner.TFrame", padding=(14, 10))
        banner.pack(fill="x", pady=(0, 12))
        if ready:
            title = "✓  Project generated successfully"
            message = "Your project files were created and the required generation checks passed."
        elif recovery:
            title = "Publication needs attention"
            message = "Project files may already be at the destination. Inspect the result and resolve recovery before retrying."
        else:
            title, message = {
                "blocked": ("Generation blocked", "Resolve the issue below, then return to the review."),
                "cancelled": ("Generation cancelled", "Return to the review if you want to try again."),
            }.get(status, ("Generation failed", "Review the issue below before trying again."))
        self._label(banner, title, "ResultTitle.TLabel")
        self._label(banner, message, "ResultBanner.TLabel")
        if not ready and result.get("message"):
            self._label(banner, result["message"], "ResultBanner.TLabel", pady=(6, 0))

        cards = ttk.Frame(body)
        cards.pack(fill="x")
        cards.columnconfigure(0, weight=2, uniform="result")
        cards.columnconfigure(1, weight=3, uniform="result")
        summary = self._card(cards, "Project summary")
        blueprint = self._card(cards, "Blueprint used")
        summary.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        blueprint.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        project = plan["setup"]["project"]
        self._field(summary, "Project", project["name"])
        for key in ("author", "description"):
            if project.get(key):
                self._field(summary, key.capitalize(), project[key])
        location = result.get("destination", plan["destination"])
        copy_path = (lambda: app.copy(location)) if ready else None
        self._field(summary, "Location" if ready else "Planned location", location, copy_path=copy_path)
        if ready:
            count = sum(check["status"] == "passed" for check in result.get("checks", []))
            verification = "1 generation check passed" if count == 1 else f"{count} generation checks passed"
            self._field(summary, "Verification", f"✓  {verification}" if count else "✓  Verification passed")
        if seconds is not None:
            elapsed = f"{seconds:.1f} seconds" if seconds >= 0.1 else "Under 0.1 seconds"
            self._field(summary, "Generation time", elapsed)
        if not ready and result.get("stage"):
            self._field(summary, "Retained work folder", result["stage"])

        self._label(blueprint, metadata.get("name") or plan["blueprint_id"], "ResultHeading.TLabel", pady=(6, 0))
        self._label(blueprint, f"Version {plan['version']}", "ResultCard.TLabel")
        self._field(blueprint, "Category", metadata.get("category") or "Not specified")
        self._field(blueprint, "Technologies", ", ".join(metadata.get("technologies", [])) or "Not specified")
        self._field(blueprint, "Prerequisites / Requirements", metadata.get("prerequisites") or "Not specified")

        disclosure = ttk.Button(body, text="▸  Technical details")
        disclosure.pack(anchor="w", pady=(10, 0))
        details = ttk.Frame(body, padding=(0, 6, 0, 0))
        tools = ttk.Frame(details)
        tools.pack(fill="x", pady=(0, 6))
        payload = json.dumps(result, ensure_ascii=False, indent=2)
        ttk.Button(tools, text="Copy JSON", command=lambda: app.copy(payload)).pack(side="left", padx=(0, 6))
        ttk.Button(tools, text="Copy CLI command", command=copy_command).pack(side="left", padx=(0, 6))
        ttk.Button(tools, text="View blueprint metadata", command=lambda: app.detail(
            "Blueprint metadata", {METADATA_FIELDS[key]: value for key, value in metadata.items()})).pack(side="left")
        app.text(details, payload, height=9)

        def toggle_details() -> None:
            if details.winfo_manager():
                details.pack_forget()
                disclosure.configure(text="▸  Technical details")
            else:
                details.pack(fill="x")
                disclosure.configure(text="▾  Technical details")
                details.update_idletasks()
                self.canvas.yview_moveto(1)

        disclosure.configure(command=toggle_details)
        self._bind_wheel(self.canvas)

    @staticmethod
    def _label(parent: ttk.Frame, text: str, style: str, *, pady: tuple[int, int] = (0, 0)) -> None:
        """Wrap text to its current container width, including after window resizing."""
        label = ttk.Label(parent, text=text, style=style, justify="left")
        label.pack(anchor="w", fill="x", pady=pady)
        label.bind("<Configure>", lambda event: label.configure(wraplength=event.width))

    def _card(self, parent: ttk.Frame, title: str) -> ttk.Frame:
        card = ttk.Frame(parent, style="ResultCard.TFrame", borderwidth=1, relief="solid", padding=(12, 8))
        self._label(card, title, "ResultHeading.TLabel")
        return card

    def _field(self, card: ttk.Frame, name: str, value: str, *, copy_path: Callable[[], None] | None = None) -> None:
        tk.Frame(card, height=1, background=self.app.palette["border"]).pack(fill="x", pady=(5, 4))
        self._label(card, name, "ResultField.TLabel")
        if copy_path:
            row = ttk.Frame(card, style="ResultCard.TFrame")
            row.pack(fill="x")
            ttk.Button(row, text="Copy path", command=copy_path).pack(side="right", padx=(6, 0))
            card = row
        self._label(card, value, "ResultCard.TLabel")

    def _bind_wheel(self, widget: tk.Misc) -> None:
        """Scroll this result pane locally, leaving the evidence text's own scrolling intact."""
        if isinstance(widget, (tk.Text, ttk.Scrollbar)):
            return

        def scroll(event: tk.Event) -> str:
            direction = -1 if event.num == 4 or event.delta > 0 else 1
            self.canvas.yview_scroll(direction * 3, "units")
            return "break"

        for gesture in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            widget.bind(gesture, scroll)
        for child in widget.winfo_children():
            self._bind_wheel(child)
