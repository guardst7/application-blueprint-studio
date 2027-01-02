"""Tk-only project wizard and schema-driven form controls."""

from __future__ import annotations

from copy import deepcopy
import json
import keyword
from pathlib import Path
import re
import shlex
import os
from time import monotonic
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
import unicodedata

from .contracts import POLICY, defaults, option_node, setup_contract, validate
from .domain import StudioError, canonical, read_json
from .filesystem import checked_path, portable, write_new
from .gui_palettes import swatches
from .palettes import incompatibility
from .wizard_result import ResultView


PROJECT_FIELDS = ("name", "slug", "identifier", "version", "author", "description", "license")
LABELS = {"name": "Project name", "slug": "Folder slug", "identifier": "Python identifier", "version": "Project version",
          "author": "Author", "description": "Description", "license": "License", "repository_parent": "Repository parent"}


def project_suggestions(name: str) -> dict[str, str]:
    """Derive editable, portable slug and identifier suggestions from a display name."""
    folded = unicodedata.normalize("NFKD", name.casefold())
    text = "".join(char for char in folded if not unicodedata.combining(char))
    words = re.findall(r"[a-z0-9]+", text)
    if not words:
        return dict.fromkeys(("slug", "identifier"), "project" if name.strip() else "")

    suggestions = {}
    for key, separator in (("slug", "-"), ("identifier", "_")):
        value = separator.join(words)[:63].rstrip(separator)
        try:
            portable(value)
        except StudioError:
            value = "project" + separator + value
        if key == "identifier" and (value[0].isdigit() or keyword.iskeyword(value)):
            value = "project_" + value
        suggestions[key] = value[:63].rstrip(separator)
    return suggestions


def config_command(data: Path, setup_path: Path, *, create: bool = True) -> str:
    """Format a copyable command with platform-appropriate argument quoting."""
    argv = ["abs-studio", "--data-dir", str(data), "--json", "project", "create" if create else "plan", "--config", str(setup_path)]
    if create:
        argv.append("--allow-execute")
    return _quote_command(argv)


def _quote_command(argv: list[str]) -> str:
    if os.name == "nt":
        return " ".join("'" + item.replace("'", "''") + "'" if any(char.isspace() or char in "'`$;&|<>" for char in item) else item
                        for item in argv)
    return shlex.join(argv)


class OptionForm:
    """Render version-one option controls and preserve optional fields and exact JSON types."""

    def __init__(self, frame: ttk.Frame, schema: dict, values: dict, *, root: dict | None = None) -> None:
        self.root = schema if root is None else root
        self.fields = {}
        self.deprecated = {}
        for key, original in schema.get("properties", {}).items():
            rule = option_node(original, self.root)
            if rule.get("deprecated"):
                if key in values:
                    self.deprecated[key] = values[key]
                continue
            group = ttk.Frame(frame)
            group.pack(fill="x", pady=(0, 7))
            present = key in values or "default" in rule
            required = key in schema.get("required", [])
            caption = rule.get("title", key.replace("_", " ").capitalize())
            tracked = tk.BooleanVar(group, value=present or required)
            if not required and "default" not in rule:
                ttk.Checkbutton(group, text=caption, variable=tracked).pack(anchor="w")
            else:
                ttk.Label(group, text=caption).pack(anchor="w")
            value = values.get(key, rule.get("default"))
            if rule.get("description"):
                ttk.Label(group, text=rule["description"], wraplength=650).pack(anchor="w", pady=(1, 3))
            read = self._control(group, key, rule, value)
            self.fields[key] = (tracked, read)

    def _control(self, parent: ttk.Frame, key: str, rule: dict, value):
        kind = rule["type"]
        if "enum" in rule:
            choices = rule["enum"]
            labels = [str(item) if isinstance(item, str) else json.dumps(item) for item in choices]
            selector = ttk.Combobox(parent, values=labels, state="readonly", width=42)
            selector.pack(anchor="w", fill="x")
            index = next((index for index, item in enumerate(choices) if type(item) is type(value) and item == value), -1)
            if index >= 0:
                selector.current(index)

            def selected():
                if selector.current() < 0:
                    raise StudioError(2, "option-selection", "Choose a value for this option.", field=f"options.{key}")
                return choices[selector.current()]

            return selected
        if kind == "object":
            group = ttk.Frame(parent, padding=(15, 3))
            group.pack(fill="x")
            return OptionForm(group, rule, value or {}, root=self.root).read
        if kind == "boolean":
            state = tk.BooleanVar(parent, value=value if isinstance(value, bool) else False)
            ttk.Checkbutton(parent, text="Enabled", variable=state).pack(anchor="w")
            return state.get
        if kind == "array":
            choices = rule["items"]["enum"]
            control = tk.Listbox(parent, selectmode="multiple", exportselection=False, height=min(5, max(1, len(choices))))
            control.pack(fill="x")
            for index, item in enumerate(choices):
                control.insert("end", str(item))
                if item in (value or []):
                    control.selection_set(index)
            return lambda: [choices[index] for index in control.curselection()]
        entry = ttk.Entry(parent)
        entry.pack(fill="x")
        if value is not None:
            entry.insert(0, str(value))

        def retrieve():
            text = entry.get()
            try:
                if kind == "integer":
                    return int(text)
                if kind == "number":
                    import math

                    number = float(text)
                    if not math.isfinite(number):
                        raise ValueError(text)
                    return number
                return text
            except ValueError as exc:
                raise StudioError(2, "option-number", "Enter a finite number of the required type.", field=f"options.{key}") from exc

        return retrieve

    def read(self) -> dict:
        """Return selected options only, leaving validation and defaults to core services."""
        return {**self.deprecated, **{key: read() for key, (included, read) in self.fields.items() if included.get()}}


class Wizard:
    """Short guided setup using the same plan and generation services as CLI."""

    def __init__(self, app) -> None:
        self.app = app
        self.studio = app.studio
        self.step = 0
        self.selected = None
        self.plan = None
        self.result = None
        self.generation_seconds = None
        self.setup_file = None
        self.automatic_fields = {"slug", "identifier"}
        self.draft = {"contract_version": 1, "blueprint_id": "",
                      "project": {"name": "", "slug": "", "identifier": "", "version": "0.1.0", "author": "",
                                  "description": "", "license": "proprietary"}, "targets": [], "options": {},
                      "git": {"initialize": False, "initial_commit": False}}

    def show(self) -> None:
        """Render the current step, with standard back and portable setup actions."""
        self.app.clear("New Project")
        self.app.current = "New Project"
        frame = self.app.body
        steps = ("Blueprint", "Project details", "Platforms and options", "Review plan", "Generate", "Result")
        ttk.Label(frame, text=f"{self.step + 1} of {len(steps)}  ·  {steps[self.step]}", style="Heading.TLabel").pack(anchor="w", pady=(0, 10))
        if self.step < 4:
            bar = ttk.Frame(frame)
            bar.pack(side="bottom", fill="x", pady=(12, 0))
            if self.step:
                ttk.Button(bar, text="Back", command=self.back).pack(side="left", padx=(0, 6))
            ttk.Button(bar, text="Load setup…", command=self.load_file).pack(side="left")
        (self.blueprint, self.project, self.options, self.review, self.running, self.finished)[self.step](frame)

    def back(self) -> None:
        """Save entered values where valid and return to the previous wizard step."""
        if self.step == 1:
            self._collect_project()
        elif self.step == 2:
            self._collect_options(validate_values=False)
        self.step = max(0, self.step - 1)
        self.show()

    def blueprint(self, frame: ttk.Frame) -> None:
        """Choose a blueprint and one of its installed versions."""
        ttk.Label(frame, text="Blueprint").pack(anchor="w")
        chooser = ttk.Combobox(frame, state="readonly", width=60)
        chooser.pack(anchor="w", fill="x")
        ttk.Label(frame, text="Version").pack(anchor="w", pady=(8, 0))
        versions = ttk.Combobox(frame, state="disabled", width=18)
        versions.pack(anchor="w")
        explanation = ttk.Label(frame, text="Loading available versions…", wraplength=650)
        explanation.pack(anchor="w", pady=8)
        advance = ttk.Button(frame, text="Next", state="disabled")
        advance.pack(anchor="e")

        def show_choices(grouped):
            if not chooser.winfo_exists():
                return
            chooser.configure(values=list(grouped))
            if not grouped:
                explanation.configure(text="Import a blueprint to get started.")
                ttk.Button(frame, text="Import Blueprint", command=lambda: self.app.show("Blueprint Library")).pack(anchor="w")
                return
            def show_versions(preferred=None):
                labels = [row["version"] for row in grouped[chooser.get()]]
                versions.configure(state="readonly", values=labels)
                versions.current(labels.index(preferred) if preferred in labels else 0)

            previous_key = self.selected["blueprint_id"] if self.selected else None
            chooser.set(previous_key if previous_key in grouped else next(iter(grouped)))
            show_versions(self.selected["version"] if chooser.get() == previous_key else None)
            chooser.bind("<<ComboboxSelected>>", lambda _: show_versions())
            explanation.configure(text="")
            advance.configure(state="normal", command=lambda: self.choose(grouped[chooser.get()][versions.current()]))

        self.app.work("Reading installed blueprints", self.studio.library.versions_by_blueprint, show_choices,
                      lambda error: explanation.configure(text=str(error)) if explanation.winfo_exists() else None)

    def choose(self, row: dict) -> None:
        """Pin one selected version and open its common project fields."""
        new_draft = "repository_parent" not in self.draft

        def fetch():
            options = self._blueprint_options(row["blueprint_id"], row["version"])
            settings = self.studio.application.settings() if new_draft else {}
            return options, settings

        def ready(result):
            (selected, self.palette_rows), settings = result
            if self.app.current != "New Project":
                return
            if new_draft:
                self.draft["repository_parent"] = settings.get("repository_parent", "")
                self.draft["project"]["author"] = settings.get("author", "")
            if (self.draft.get("blueprint_id"), self.draft.get("blueprint_version")) != (selected["blueprint_id"], selected["version"]):
                self.draft["options"] = {}
                self.draft["targets"] = list(selected["manifest"]["target_platforms"])
                self.draft.pop("palettes", None)
                self.draft.pop("default_palette", None)
            self.selected = selected
            self.draft.update(blueprint_id=selected["blueprint_id"], blueprint_version=selected["version"], expected_digest=selected["digest"])
            self.step = 1
            self.show()

        self.app.work("Reading blueprint schema", fetch, ready)

    def _blueprint_options(self, key: str, version: str | None) -> tuple[dict, list[dict]]:
        selected = self.studio.library.describe(key, version, latest=True)
        capability = selected["manifest"].get("palette")
        rows = self.studio.palettes.list() if capability else []
        return selected, [row for row in rows if not incompatibility(capability, row["tokens"])]

    def project(self, frame: ttk.Frame) -> None:
        """Gather portable project metadata and the owner-approved parent path."""
        form = ttk.Frame(frame)
        form.pack(fill="x")
        form.columnconfigure(1, weight=1)
        self.fields = {}
        for row, key in enumerate((*PROJECT_FIELDS, "repository_parent")):
            text = self.draft[key] if key == "repository_parent" else self.draft["project"][key]
            value = tk.StringVar(form, value=text)
            self.fields[key] = value
            ttk.Label(form, text=LABELS[key]).grid(row=row, column=0, sticky="w", padx=(0, 15), pady=4)
            if key == "license":
                item = ttk.Combobox(form, textvariable=value, state="readonly", values=("MIT", "Apache-2.0", "GPL-3.0-only", "proprietary"))
            else:
                item = ttk.Entry(form, textvariable=value)
            item.grid(row=row, column=1, sticky="ew", pady=4)
            if key == "repository_parent":
                ttk.Button(form, text="Browse…", command=lambda: self._browse_parent()).grid(row=row, column=2, padx=(5, 0))
        self._bind_project_suggestions(form)
        self.field_error = ttk.Label(form, text="", wraplength=650)
        self.field_error.grid(row=len(self.fields), column=1, sticky="w", pady=4)
        ttk.Button(frame, text="Next", command=self._next_project).pack(anchor="e", pady=(8, 0))

    def _bind_project_suggestions(self, form: ttk.Frame) -> None:
        """Track manual edits independently and remove traces when the form closes."""
        updating = False

        def suggest(*_):
            nonlocal updating
            updating = True
            try:
                values = project_suggestions(self.fields["name"].get())
                for key in self.automatic_fields:
                    self.fields[key].set(values[key])
            finally:
                updating = False

        def edited(key):
            if not updating:
                self.automatic_fields.discard(key)

        traces = [(self.fields["name"], self.fields["name"].trace_add("write", suggest))]
        for key in self.automatic_fields:
            field = self.fields[key]
            traces.append((field, field.trace_add("write", lambda *_, field_key=key: edited(field_key))))

        def cleanup(_):
            for field, token in traces:
                field.trace_remove("write", token)

        form.bind("<Destroy>", cleanup)

    def _browse_parent(self) -> None:
        selected = filedialog.askdirectory(parent=self.app.root, mustexist=True)
        if selected:
            self.fields["repository_parent"].set(selected)

    def _collect_project(self) -> None:
        self.draft["repository_parent"] = self.fields["repository_parent"].get()
        self.draft["project"] = {key: self.fields[key].get() for key in PROJECT_FIELDS}

    def _next_project(self) -> None:
        self._collect_project()
        try:
            setup_contract(self.draft)
            parent = checked_path(Path(self.draft["repository_parent"]))
            if not parent.is_dir():
                raise StudioError(2, "repository-parent", "Select an existing directory.")
        except StudioError as error:
            self.field_error.configure(text=str(error))
            return
        self.step = 2
        self.show()

    def options(self, frame: ttk.Frame) -> None:
        """Draw target, Git and blueprint options from the installed manifest and schema."""
        manifest = self.selected["manifest"]
        ttk.Label(frame, text="Target platforms", style="Heading.TLabel").pack(anchor="w")
        targets = ttk.Frame(frame)
        targets.pack(fill="x", pady=(2, 8))
        self.targets = {}
        for platform in manifest["target_platforms"]:
            enabled = tk.BooleanVar(frame, value=platform in self.draft["targets"])
            self.targets[platform] = enabled
            ttk.Checkbutton(targets, text=platform.capitalize(), variable=enabled).pack(side="left", padx=(0, 9))
        ttk.Label(frame, text="Included features: " + ", ".join(manifest["mandatory_features"]), wraplength=720).pack(anchor="w", pady=(0, 8))
        controls = self.app.scroll_form(frame)
        schema = self.selected["schema"]
        self.form = OptionForm(controls, schema, defaults(schema, self.draft["options"]))
        if manifest.get("palette"):
            self.palette_options(controls)
        self.git = {field: tk.BooleanVar(frame, value=value) for field, value in self.draft["git"].items()}
        ttk.Checkbutton(frame, text="Initialize local Git repository", variable=self.git["initialize"]).pack(anchor="w", pady=(6, 0))
        ttk.Checkbutton(frame, text="Create initial commit", variable=self.git["initial_commit"]).pack(anchor="w")
        self.field_error = ttk.Label(frame, text="", wraplength=650)
        self.field_error.pack(anchor="w")
        ttk.Button(frame, text="Review plan", command=self._plan).pack(anchor="e")

    def palette_options(self, frame: ttk.Frame) -> None:
        """Show compatible choices, token previews, and a default picker for multiple selections."""
        ttk.Label(frame, text="Color palettes", style="Heading.TLabel").pack(anchor="w", pady=(8, 0))
        ttk.Label(frame, text="Leave all unchecked to use the blueprint default.").pack(anchor="w")
        self.palette_choices = {}
        saved = self.draft.get("palettes", [])
        rows = {row["palette_id"]: row["tokens"] for row in self.palette_rows}
        for palette_id in dict.fromkeys([*saved, *rows]):
            tokens = rows.get(palette_id)
            row = ttk.Frame(frame)
            row.pack(fill="x")
            state = tk.BooleanVar(row, value=palette_id in saved)
            self.palette_choices[palette_id] = state
            ttk.Checkbutton(row, variable=state, command=self._palette_defaults,
                            text=f"{tokens['name']} ({palette_id})" if tokens else f"{palette_id} (unavailable)").pack(side="left")
            if tokens:
                preview = ttk.Frame(row)
                preview.pack(side="right")
                swatches(preview, {role: tokens["colors"][role] for role in ("background", "surface", "primary", "text")
                                   if role in tokens["colors"]}, labels=False)
        if not self.palette_choices:
            ttk.Label(frame, text="No compatible palettes are installed.").pack(anchor="w")
        self.palette_default = tk.StringVar(frame, value=self.draft.get("default_palette", ""))
        self.palette_default_row = ttk.Frame(frame)
        ttk.Label(self.palette_default_row, text="Default palette").pack(side="left", padx=(0, 8))
        self.palette_menu = ttk.Combobox(self.palette_default_row, state="readonly", textvariable=self.palette_default)
        self.palette_menu.pack(side="left", fill="x", expand=True)
        self._palette_defaults()

    def _palette_defaults(self) -> None:
        selected = [key for key, state in self.palette_choices.items() if state.get()]
        self.palette_menu.configure(values=selected)
        if len(selected) > 1:
            if self.palette_default.get() not in selected:
                self.palette_default.set("")
            self.palette_default_row.pack(fill="x", pady=(4, 8))
        else:
            self.palette_default_row.pack_forget()

    def _collect_options(self, *, validate_values: bool = True) -> None:
        try:
            values = self.form.read()
        except StudioError:
            if validate_values:
                raise
        else:
            self.draft["options"] = values
        self.draft["targets"] = [key for key, state in self.targets.items() if state.get()]
        self.draft["git"] = {name: state.get() for name, state in self.git.items()}
        if self.selected["manifest"].get("palette"):
            selected = [key for key, state in self.palette_choices.items() if state.get()]
            self.draft.pop("palettes", None)
            self.draft.pop("default_palette", None)
            if selected:
                self.draft["palettes"] = selected
            if len(selected) > 1 and (default := self.palette_default.get()):
                self.draft["default_palette"] = default
            elif len(selected) > 1 and validate_values:
                raise StudioError(2, "palette-default", "Choose a default palette for this project.")
        if validate_values:
            setup_contract(self.draft)
            validate(self.selected["schema"], defaults(self.selected["schema"], self.draft["options"]), section="options")

    def _plan(self) -> None:
        self.setup_file = None
        try:
            self._collect_options()
        except StudioError as error:
            self.field_error.configure(text=str(error))
            return

        def ready(pinned):
            if self.app.current != "New Project":
                return
            self.plan = pinned.describe()
            self.blueprint_metadata = {
                "name": pinned.package.manifest["display_name"],
                "category": pinned.package.manifest["category"],
                "prerequisites": "\n".join(tool["requirement"] for tool in pinned.package.manifest["tools"]),
                **(pinned.package.metadata or {}),
            }
            self.draft = deepcopy(self.plan["setup"])
            self.step = 3
            self.show()

        setup = deepcopy(self.draft)
        self.app.work("Planning project", lambda: self.studio.generation.plan(setup), ready)

    def review(self, frame: ttk.Frame) -> None:
        """Show pinned output, exact argv and portable save actions before approval."""
        ttk.Label(frame, text=self.plan["destination"], wraplength=650).pack(anchor="w", pady=(0, 8))
        controls = ttk.Frame(frame)
        controls.pack(side="bottom", fill="x", pady=(8, 0))
        ttk.Button(controls, text="Save setup…", command=self.save_file).pack(side="left", padx=(0, 6))
        ttk.Button(controls, text="Save profile…", command=self.save_profile).pack(side="left", padx=(0, 6))
        ttk.Button(controls, text="Copy CLI command", command=self.copy_command).pack(side="left")
        ttk.Button(controls, text="Generate…", command=self.generate).pack(side="right")
        warnings = [check for check in self.plan["checks"] if check.get("status") in {"blocked", "skipped"}]
        if warnings:
            notice = warnings[0]["message"]
            if len(warnings) > 1:
                notice = f"{len(warnings)} checks need attention. {notice} See the plan below for all check details."
            ttk.Label(frame, text=notice, wraplength=650).pack(anchor="w", pady=(0, 8))
        self.app.text(frame, self.plan)

    def save_file(self) -> bool:
        """Persist the exact reviewed setup to a new JSON file."""
        output = filedialog.asksaveasfilename(parent=self.app.root, defaultextension=".json", initialfile="setup.json")
        if not output:
            return False
        path = Path(output)
        try:
            write_new(path, canonical(self.draft) + b"\n")
        except (OSError, StudioError) as error:
            self.app.failure(error)
            return False
        self.setup_file = path
        return True

    def copy_command(self) -> None:
        """Copy a command referring to the exact saved setup."""
        if self.step == 5 and self.result.get("verification") == "review-required":
            self.app.copy(_quote_command(["abs-studio", "--data-dir", str(self.studio.data), "--json",
                                          "project", "publish", "--job", self.result["job_id"],
                                          "--review", self.result["review"], "--confirm"]))
            return
        if self.setup_file is not None or self.save_file():
            self.app.copy(config_command(self.studio.data, self.setup_file))

    def save_profile(self) -> None:
        """Save the current pinned setup as a reusable named profile."""
        name = simpledialog.askstring("Save profile", "Profile name", parent=self.app.root)
        if name:
            setup = deepcopy(self.draft)
            self.app.work("Saving profile", lambda: self.studio.save_profile(name, setup), lambda _: self.app.status.set("Profile saved"))

    def load_file(self) -> None:
        """Load a portable setup and validate the exact installed version before editing."""
        filename = filedialog.askopenfilename(parent=self.app.root, filetypes=[("Setup JSON", "*.json")])
        if filename:
            path = Path(filename)
            self.app.work("Loading setup", lambda: read_json(checked_path(path.absolute())), self.load)

    def load(self, setup: dict) -> None:
        """Open a setup from disk or a stored profile, keeping digest requirements."""
        setup_contract(setup)

        def ready(result):
            selected, self.palette_rows = result
            if setup.get("expected_digest", selected["digest"]) != selected["digest"]:
                raise StudioError(3, "setup-version", "Setup requires its exact installed blueprint version.")
            self.setup_file = None
            self.selected = selected
            self.draft = deepcopy(setup)
            self.automatic_fields.clear()
            self.draft.update(blueprint_version=selected["version"], expected_digest=selected["digest"])
            self.step = 1
            self.show()

        self.app.work("Opening saved setup", lambda: self._blueprint_options(
            setup["blueprint_id"], setup.get("blueprint_version")), ready)

    def generate(self) -> None:
        """Ask for execution approval, then start the shared generator worker."""
        if not messagebox.askyesno("Generate project", "Run the reviewed checks? If a check needs attention, you can review it before publication.",
                                   parent=self.app.root):
            return
        self.generation_seconds = None
        plan = self.plan
        self._run_generation("Generating project", lambda cancel, notify: self.studio.generation.create(
            plan["setup"], allow_execute=True, cancel=cancel, notify=notify, reviewed=plan))

    def _resolve_generation(self, publish: bool) -> None:
        """Finish a staged generation without rerunning its checks."""
        job, review = self.result["job_id"], self.result["review"]
        self._run_generation("Publishing project" if publish else "Cancelling generation",
                             lambda cancel, notify: self.studio.generation.resolve_review(
                                 job, review, publish=publish, cancel=cancel, notify=notify),
                             cancelling=not publish)

    def _run_generation(self, label, operation, *, cancelling: bool = False) -> None:
        """Run generation or a review decision and render its terminal or staged result."""
        previous_seconds = self.generation_seconds or 0
        previous_result = self.result if self.step == 5 else None
        self.step = 4
        self.show()
        setup = self.plan["setup"]
        preferences = {"repository_parent": setup["repository_parent"], "author": setup["project"]["author"]}

        def create(cancel, notify):
            started = monotonic()
            result = operation(cancel, notify)
            seconds = previous_seconds + monotonic() - started
            if cancelling:
                return {**result, "status": "cancelled"}, seconds, None
            if result.get("verification") not in {"passed", "warnings"}:
                return result, seconds, None
            try:
                self.studio.application.save_settings(preferences)
            except (StudioError, OSError) as error:
                return result, seconds, str(error)
            return result, seconds, None

        def complete(outcome):
            self.result, self.generation_seconds, settings_error = outcome
            self.step = 5
            self.show()
            if settings_error:
                self.app.status.set(f"Project generated. Could not remember project defaults. {settings_error}")

        def failed(error):
            details = getattr(error, "data", {})
            if previous_result and previous_result.get("review") and not details:
                self.result = {**previous_result, "message": str(error)}
            else:
                self.result = {"status": "blocked" if getattr(error, "code", 0) == 3 else "cancelled" if getattr(error, "code", 0) == 7 else "failed",
                               "message": str(error), **details}
            self.step = 5
            self.show()

        self.app.start(label, create, complete, failed, cancellable=not cancelling)

    def running(self, frame: ttk.Frame) -> None:
        """Report that generation is running in the background."""
        ttk.Label(frame, text="The status bar shows the current step. You can cancel until publication starts.", wraplength=650).pack(anchor="w")

    def finished(self, frame: ttk.Frame) -> None:
        """Render the reviewed project and pinned blueprint alongside actual run evidence."""
        ResultView(self.app, frame, self.plan, self.blueprint_metadata, self.result, self.generation_seconds,
                   copy_command=self.copy_command, back_to_review=self._return_to_review, resolve=self._resolve_generation)

    def _return_to_review(self) -> None:
        self.step = 3
        self.show()
