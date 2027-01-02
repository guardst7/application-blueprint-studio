"""Present a pinned generation plan on the Tk thread without executing checks."""

from __future__ import annotations

from collections.abc import Callable, Iterator
import json
import tkinter as tk
from tkinter import ttk

from .contracts import option_node


def _caption(key: str) -> str:
    return key.replace("_", " ").replace("-", " ").capitalize()


def _value_text(value: object) -> str:
    if isinstance(value, bool):
        return "On" if value else "Off"
    if isinstance(value, list):
        return ", ".join(map(_value_text, value)) or "None selected"
    return str(value) if value is not None and value != "" else "Not set"


def _option_rows(values: dict, schema: dict, root: dict, parents: tuple[str, ...] = ()) -> Iterator[tuple[str, str]]:
    """Label resolved options using the same schema titles as the wizard form."""
    for key, value in values.items():
        rule = option_node(schema.get("properties", {}).get(key, {}), root)
        path = (*parents, rule.get("title", _caption(key)))
        if isinstance(value, dict) and value:
            yield from _option_rows(value, rule, root, path)
        else:
            yield " / ".join(path), "No settings" if isinstance(value, dict) else _value_text(value)


class ReviewPlanView:
    """Show readable preflight findings and expose the exact plan on demand."""

    def __init__(self, app, frame: ttk.Frame, plan: dict, blueprint: str, schema: dict,
                 *, copy_command: Callable[[], None]) -> None:
        self.app = app
        self.plan = plan
        colors = app.palette
        style = ttk.Style(frame)
        style.configure("PlanCard.TFrame", background=colors["field"], bordercolor=colors["border"],
                        lightcolor=colors["border"], darkcolor=colors["border"])
        style.configure("PlanValue.TLabel", background=colors["field"])
        style.configure("PlanKey.TLabel", background=colors["field"], foreground=colors["muted"])
        style.configure("PlanHeading.TLabel", background=colors["field"], font=("TkDefaultFont", 11, "bold"))
        style.configure("PlanWarning.TFrame", background=colors["warning"])
        style.configure("PlanWarning.TLabel", background=colors["warning"], foreground=colors["warning_text"])
        style.configure("PlanStatus.TLabel", background=colors["field"], font=("TkDefaultFont", 10, "bold"))
        style.configure("PlanWarningStatus.TLabel", background=colors["warning"], foreground=colors["warning_text"],
                        font=("TkDefaultFont", 10, "bold"))
        style.configure("PlanDisclosure.TButton", anchor="w", padding=(10, 6))

        body = app.scroll_form(frame)
        self.canvas = body.master
        self.canvas.configure(takefocus=True)
        for key, amount, unit in (("<Up>", -1, "units"), ("<Down>", 1, "units"),
                                  ("<Prior>", -1, "pages"), ("<Next>", 1, "pages")):
            self.canvas.bind(key, lambda _, count=amount, units=unit: self.canvas.yview_scroll(count, units))

        destination = self._card(body, "Destination")
        destination.pack(fill="x", pady=(0, 10))
        ttk.Button(destination, text="Copy path", command=lambda: app.copy(plan["destination"])).grid(
            row=1, column=1, sticky="e", padx=(12, 0))
        self._label(destination, plan["destination"]).grid(row=1, column=0, sticky="ew")

        summary = ttk.Frame(body)
        summary.columnconfigure((0, 1), weight=1, uniform="review")
        summary.pack(fill="x", pady=(0, 10))
        setup = plan["setup"]
        project = self._card(summary, "Project")
        project_fields = setup["project"]
        license_name = project_fields["license"]
        self._rows(project, [(label, value) for label, value in (
            ("Name", project_fields["name"]), ("Version", project_fields["version"]),
            ("Author", project_fields.get("author")), ("License", "Proprietary" if license_name == "proprietary" else license_name),
            ("Description", project_fields.get("description"))) if value])

        template = self._card(summary, "Blueprint")
        git = setup["git"]
        git_text = "Do not initialize"
        if git["initialize"]:
            git_text = "Initialize and commit" if git["initial_commit"] else "Initialize local repository"
        self._rows(template, [("Name", blueprint), ("Version", plan["version"]),
                              ("Targets", ", ".join(platform.capitalize() for platform in setup["targets"])),
                              ("Git", git_text)])
        project.grid(row=0, column=0, sticky="nsew", padx=(0, 5))
        template.grid(row=0, column=1, sticky="nsew", padx=(5, 0))

        def arrange(event: tk.Event) -> None:
            """Stack the two summaries when their labels need more room."""
            stacked = event.width < 590
            project.grid_configure(columnspan=2 if stacked else 1, padx=(0, 0 if stacked else 5),
                                   pady=(0, 8 if stacked else 0))
            template.grid_configure(row=1 if stacked else 0, column=0 if stacked else 1,
                                    columnspan=2 if stacked else 1, padx=(0 if stacked else 5, 0))

        summary.bind("<Configure>", arrange)
        self._checks(body)

        options = list(_option_rows(setup["options"], schema, schema))
        bundle = plan.get("palette_bundle") or {}
        palettes = [item["tokens"]["name"] + (" (default)" if item["id"] == bundle["default"] else "")
                    for item in bundle.get("palettes", [])]
        if palettes:
            options.append(("Color palettes", ", ".join(palettes)))
        if options:
            choices = self._card(body, "Options and palettes")
            choices.pack(fill="x", pady=(0, 10))
            self._rows(choices, options)

        self._technical_details(body, copy_command)
        self._bind_wheel(self.canvas)

    def _checks(self, parent: ttk.Frame) -> None:
        panel = self._card(parent, f"Generation checks on {self.plan['host'].capitalize()}")
        panel.pack(fill="x", pady=(0, 10))
        prerequisites = {tool["tool"]: tool for tool in self.plan["prerequisites"]}
        attention = False
        for index, check in enumerate(self.plan["checks"], 1):
            status = check.get("status", "pending")
            warning = status in {"blocked", "skipped"}
            attention |= warning
            line = ttk.Frame(panel, padding=(8, 5), style="PlanWarning.TFrame" if warning else "PlanCard.TFrame")
            line.grid(row=index, column=0, sticky="ew", pady=(0, 3))
            line.columnconfigure(2, weight=1)
            base_style = "PlanWarning.TLabel" if warning else "PlanValue.TLabel"
            name = self._label(line, _caption(check["id"]), base_style)
            name.configure(width=20)
            name.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
            ttk.Label(line, text=status.capitalize(), width=8,
                      style="PlanWarningStatus.TLabel" if warning else "PlanStatus.TLabel").grid(row=0, column=1, sticky="nw")
            message = check.get("message")
            if check.get("reason") == "tool-missing":
                tool = prerequisites[check["tool"]]
                message = f"Could not find {tool['name']}. {tool['requirement']}"
            if message:
                self._label(line, message, base_style).grid(row=0, column=2, sticky="nsew", padx=(8, 0))
        note = ("You can review these warnings before publishing." if attention
                else "Checks run after you select Generate." if self.plan["checks"] else "No checks are planned for this host.")
        self._label(panel, note, "PlanKey.TLabel").grid(row=len(self.plan["checks"]) + 1, column=0, sticky="ew", pady=(4, 0))

    def _technical_details(self, parent: ttk.Frame, copy_command: Callable[[], None]) -> None:
        disclosure = ttk.Button(parent, text="▸  Technical details", style="PlanDisclosure.TButton")
        disclosure.pack(fill="x", pady=(0, 4))
        details = ttk.Frame(parent, padding=(0, 4, 0, 4))

        def toggle() -> None:
            if details.winfo_manager():
                details.pack_forget()
                disclosure.configure(text="▸  Technical details")
                return
            if not details.winfo_children():
                self._build_details(details, copy_command)
                self._bind_wheel(details)
            details.pack(fill="x")
            disclosure.configure(text="▾  Technical details")
            details.update_idletasks()
            self.canvas.yview_moveto(1)

        disclosure.configure(command=toggle)

    def _build_details(self, details: ttk.Frame, copy_command: Callable[[], None]) -> None:
        ttk.Button(details, text="Copy CLI command", command=copy_command).pack(anchor="w")
        self._label(details, f"Blueprint digest  {self.plan['digest']}", "Muted.TLabel").pack(fill="x", pady=(6, 4))
        tabs = ttk.Notebook(details, height=190)
        tabs.pack(fill="x")
        files = "\n".join(f"{item['action'].capitalize()}  {item['path']}" for item in self.plan["files"])
        commands = "\n\n".join(f"{check['id']} · Working directory {check['cwd']}\n"
                              + (json.dumps(check["command"], ensure_ascii=False) if check["command"] else check["message"])
                              for check in self.plan["checks"])
        for title, content in (("Planned files", files), ("Check commands", commands), ("Plan JSON", self.plan)):
            tab = ttk.Frame(tabs)
            tabs.add(tab, text=title)
            self.app.text(tab, content, height=8)

    @staticmethod
    def _label(parent: ttk.Frame, text: str, style: str = "PlanValue.TLabel") -> ttk.Label:
        label = ttk.Label(parent, text=text, style=style, justify="left", wraplength=230)
        label.bind("<Configure>", lambda event: label.configure(wraplength=event.width))
        return label

    def _card(self, parent: ttk.Frame, heading: str) -> ttk.Frame:
        card = ttk.Frame(parent, style="PlanCard.TFrame", borderwidth=1, relief="solid", padding=(12, 8))
        card.columnconfigure(0, weight=1)
        ttk.Label(card, text=heading, style="PlanHeading.TLabel").grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 5))
        return card

    def _rows(self, card: ttk.Frame, rows: list[tuple[str, str]]) -> None:
        card.columnconfigure(0, weight=0)
        card.columnconfigure(1, weight=1)
        for index, (name, value) in enumerate(rows, 1):
            ttk.Label(card, text=name, style="PlanKey.TLabel", width=12, wraplength=110, justify="left").grid(
                row=index, column=0, sticky="nw", pady=(0, 3), padx=(0, 8))
            self._label(card, value).grid(row=index, column=1, sticky="ew", pady=(0, 3))

    def _bind_wheel(self, widget: tk.Misc) -> None:
        """Scroll the plan locally and let the detailed text panes scroll independently."""
        def scroll(event: tk.Event) -> str:
            self.canvas.yview_scroll(-3 if event.num == 4 or event.delta > 0 else 3, "units")
            return "break"

        for gesture in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            widget.bind(gesture, scroll)
        for child in widget.winfo_children():
            if not isinstance(child, (tk.Text, ttk.Scrollbar)):
                self._bind_wheel(child)
