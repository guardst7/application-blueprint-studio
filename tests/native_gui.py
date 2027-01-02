"""Exercise real native ABS screens and wizard/CLI parity on the current desktop."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep
import tkinter as tk
from tkinter import ttk
from unittest.mock import patch

from application_blueprint_studio.application import Studio
from application_blueprint_studio.domain import canonical
from application_blueprint_studio.gui import Desktop, NAVIGATION
from application_blueprint_studio.metadata import METADATA_FIELDS
from application_blueprint_studio.packages import Entry, METADATA_FILE, load_package, validate_entries
from application_blueprint_studio.processes import platform_id
from fixture_package import config, fixture, metadata_fixture, review_fixture


def wait(app: Desktop) -> None:
    """Pump real Tk events until queue processing and scheduled redraws finish."""
    deadline = monotonic() + 30
    while True:
        app.root.update()
        if not app.busy:
            app.root.update()
            if not app.busy:
                return
        if monotonic() >= deadline:
            raise AssertionError("Desktop work did not complete.")
        sleep(0.01)


def child_button(widget, text: str) -> ttk.Button:
    """Locate the rendered native button used for an actual workflow."""
    for child in widget.winfo_children():
        if isinstance(child, ttk.Button) and child.cget("text") == text:
            return child
        try:
            return child_button(child, text)
        except LookupError:
            continue
    raise LookupError(text)


def descendants(widget, kind):
    """Return native descendants of one requested Tk widget class."""
    found = []
    for child in widget.winfo_children():
        if isinstance(child, kind):
            found.append(child)
        found.extend(descendants(child, kind))
    return found


def verify_metadata_import(app: Desktop, parent: Path) -> None:
    """Drive the actual import buttons and inspect the comparison in each theme."""
    root, studio, view = app.root, app.studio, app.library_view
    key = "native-metadata"
    initial = {"name": "Native metadata import", "category": "Desktop App", "keywords": ["Original"]}
    changed = {"description": "Imported native fixture\n" + ("A long description wraps at the column edge. " * 16),
               "category": "desktop app", "keywords": ["Replacement"], "prerequisites": "",
               "generation_instructions": "Step by step instructions\n" * 60}

    def select_package(version, metadata, *, zip_file=False):
        source = metadata_fixture(parent / (version + (".zip" if zip_file else "")), version,
                                  metadata=metadata, manifest_update={"blueprint_id": key})
        picker = "askopenfilename" if zip_file else "askdirectory"
        with patch(f"application_blueprint_studio.gui_library.filedialog.{picker}", return_value=str(source)):
            # Bypass only the external file picker, preserving the import handlers and modal.
            child_button(app.body, "Import Blueprint…" if zip_file else "Import folder…").invoke()
            wait(app)

    def dialogs():
        return [window for window in root.winfo_children() if isinstance(window, tk.Toplevel)
                and window.title() == "Compare Blueprint Metadata"]

    select_package("1.0.0", initial)
    select_package("1.1.0", {"keywords": [" original ", "ORIGINAL"], "category": "DESKTOP APP"}, zip_file=True)
    select_package("1.2.0", None)
    assert not dialogs()
    old = studio.metadata.get(key)
    old_versions = studio.library.versions()
    old_keywords = studio.metadata.catalog("keyword")
    for theme, size, button, version in (("light", "860x585", "Cancel Import", "1.3.0"),
                                          ("system", "1130x740", "Keep Existing", "1.4.0"),
                                          ("dark", "860x585", "Overwrite", "1.5.0")):
        root.geometry(size)
        app.apply_theme(theme)
        root.update()
        select_package(version, changed, zip_file=True)
        (dialog,) = dialogs()
        assert dialog.winfo_viewable() and dialog.grab_current() == dialog
        labels = {widget.cget("text"): widget for widget in descendants(dialog, ttk.Label)}
        assert all(any(text.split("\n")[0] == field for text in labels) for field in METADATA_FIELDS.values())
        assert {"Field", "Existing", "Incoming", "Name\nOmitted · unchanged", "Category"} <= labels.keys()
        assert f"Incoming version {version}  ·  3 changed fields" in labels
        assert str(labels["Removed: Original"].cget("background")) == app.palette["removed"]
        assert str(labels["Added: Replacement"].cget("background")) == app.palette["added"]
        assert str(labels["Desktop App"].cget("background")) == app.palette["field"]
        assert int(labels[changed["description"]].cget("wraplength")) > 160
        (long_value,) = descendants(dialog, tk.Text)
        assert long_value.get("1.0", "end-1c") == changed["generation_instructions"]
        initial_scroll = long_value.yview()[0]
        long_value.yview_moveto(1)
        root.update()
        assert long_value.yview()[0] > initial_scroll and long_value.yview()[1] > 0.99, long_value.yview()
        canvas = descendants(dialog, tk.Canvas)[0]
        canvas.yview_moveto(1)
        root.update()
        assert canvas.yview()[1] == 1
        for action in ("Cancel Import", "Keep Existing", "Overwrite"):
            control = child_button(dialog, action)
            assert control.winfo_viewable()
            assert control.winfo_rootx() + control.winfo_width() <= dialog.winfo_rootx() + dialog.winfo_width()
            assert control.winfo_rooty() + control.winfo_height() <= dialog.winfo_rooty() + dialog.winfo_height()
        child_button(dialog, button).invoke()
        wait(app)
        assert not dialogs()
        if button == "Cancel Import":
            assert studio.library.versions() == old_versions
        else:
            assert studio.library.describe(key, version)["version"] == version
        if button != "Overwrite":
            assert studio.metadata.get(key) == old
            assert studio.metadata.catalog("keyword") == old_keywords

    view.table.selection_set(key)
    wait(app)
    assert view.readonly_fields["name"].get("1.0", "end-1c") == initial["name"]
    assert view.readonly_fields["description"].get("1.0", "end-1c") == changed["description"]
    assert view.readonly_fields["keywords"].get("1.0", "end-1c") == "Replacement"
    child_button(view.metadata_readonly, "Edit").invoke()
    view.meta_vars["name"].set("Edited after native import")
    child_button(view.metadata_editor, "Save").invoke()
    wait(app)
    hits = studio.metadata.search("Edited after native import", keyword="Replacement")
    assert [item["blueprint_id"] for item in hits] == [key]


def main() -> None:
    """Validate recovery, generic discovery, preview, generation and history on one host."""
    with TemporaryDirectory(prefix="abs-native-ui-") as temporary:
        parent = Path(temporary)
        studio = Studio(parent / "data")
        host = platform_id()
        root = tk.Tk()
        app = Desktop(root, studio)
        try:
            wait(app)
            assert root.winfo_ismapped() and not studio.data.exists()
            assert not root.cget("menu")
            assert child_button(app.nav["Home"].master, "Exit")
            app.show("Blueprint Library")
            wait(app)
            assert "Initialize or restore" in app.library_view.notice.cget("text")
            tabs = app.library_view.tabs
            assert tuple(tabs.tab(tab, "text") for tab in tabs.tabs()) == (
                "Discovery metadata", "Overview and evidence", "File inventory")
            assert tabs.select() == tabs.tabs()[0]
            for database in studio.databases.values():
                database.initialize()
            sealed_metadata = {"name": "Original native fixture", "category": "Version-specific category",
                               "technologies": ["SQLite", "Tcl"],
                               "prerequisites": "Python 3.12+\nSQLite 3.38+"}
            package = validate_entries([*fixture(targets=[host]), Entry(METADATA_FILE, canonical(sealed_metadata)),
                                        Entry("templates/README.md", b"Generated fixture guide.\n")])
            studio.library.install(package)
            studio.verification.verify("synthetic-contract", "1.0.0", allow_execute=True)
            studio.verification.certify("synthetic-contract", "1.0.0", confirm=True, operator="Native test")
            studio.lifecycle("activate", "synthetic-contract", "1.0.0", confirm=True, operator="Native test")
            latest = validate_entries(fixture("1.10.0", targets=[host]))
            studio.library.install(latest)
            studio.install(metadata_fixture(parent / "older.zip", "1.9.0", targets=[host]))
            view = app.library_view
            view.refresh()
            wait(app)
            assert view.table.get_children() == ("synthetic-contract",)
            assert view.table.set("synthetic-contract", "Version") == "1.10.0"
            assert view.version.cget("values") == ("1.10.0", "1.9.0", "1.0.0")
            assert view.current["digest"] == latest.digest
            view.version.set("1.0.0")
            view.version.event_generate("<<ComboboxSelected>>")
            wait(app)
            assert view.current["digest"] == package.digest
            assert view.table.set("synthetic-contract", "Version") == "1.0.0"
            exported = parent / "exported-older.zip"
            with patch("application_blueprint_studio.gui_library.simpledialog.askstring", return_value="zip"), \
                    patch("application_blueprint_studio.gui_library.filedialog.asksaveasfilename", return_value=str(exported)), \
                    patch.object(app, "detail"):
                child_button(app.body, "Export…").invoke()
                wait(app)
            assert load_package(exported).digest == package.digest
            assert view.tabs.select() == view.tabs.tabs()[0]
            assert not view.metadata_editor.winfo_manager()
            assert view.metadata_readonly.winfo_manager()
            assert len(view.readonly_fields) == 8
            assert all(field.cget("state") == "disabled" for field in view.readonly_fields.values())
            assert not any(widget.winfo_ismapped() for lookup in view.lookup_widgets.values()
                           for widget in (lookup["available"], lookup["assigned"]))
            initial = studio.metadata.get("synthetic-contract")
            for key, value in initial.items():
                if key in {"blueprint_id"}:
                    continue
                expected = ", ".join(value) if key in {"technologies", "platforms", "keywords"} else value or ""
                assert view.readonly_fields[key].get("1.0", "end-1c") == expected, key
            for width, height in ((1130, 740), (860, 585)):
                root.geometry(f"{width}x{height}")
                root.update()
                panel_left = view.tabs.winfo_rootx()
                panel_top = view.tabs.winfo_rooty()
                panel_right = panel_left + view.tabs.winfo_width()
                panel_bottom = panel_top + view.tabs.winfo_height()
                button_left = view.edit_button.winfo_rootx()
                button_top = view.edit_button.winfo_rooty()
                assert button_left >= panel_left and button_left + view.edit_button.winfo_width() <= panel_right
                assert button_top >= panel_top and button_top + view.edit_button.winfo_height() <= panel_bottom
                assert all(field.winfo_width() > 100 for field in view.readonly_fields.values())
            root.geometry("1130x740")
            root.update()
            prerequisites_bottom = (view.readonly_fields["prerequisites"].winfo_rooty()
                                    + view.readonly_fields["prerequisites"].winfo_height())
            tabs_bottom = view.tabs.winfo_rooty() + view.tabs.winfo_height()
            assert prerequisites_bottom <= tabs_bottom, (prerequisites_bottom, tabs_bottom,
                                                          view.readonly_fields["prerequisites"].winfo_height())

            child_button(view.metadata_readonly, "Edit").invoke()
            assert view.metadata_editor.winfo_manager()
            view.meta_vars["name"].set("Canceled name")
            view.meta_text["description"].delete("1.0", "end")
            view.meta_text["description"].insert("1.0", "Canceled description")
            view.cancel_metadata()
            assert studio.metadata.get("synthetic-contract") == initial
            assert not view.metadata_editor.winfo_manager()
            assert view.readonly_fields["name"].get("1.0", "end-1c") == initial["name"]

            child_button(view.metadata_readonly, "Edit").invoke()
            view.meta_vars["name"].set("Saved native fixture")
            view.meta_vars["category"].set("Desktop App")
            view.meta_text["description"].delete("1.0", "end")
            view.meta_text["description"].insert("1.0", "Native desktop fixture")
            view.lookup_widgets["technology"]["assigned"].selection_set(0, "end")
            view.change_associations("technology", False)
            technology_values = [view.lookup_widgets["technology"]["available"].get(i) for i in
                                 range(view.lookup_widgets["technology"]["available"].size())]
            view.lookup_widgets["technology"]["available"].selection_set(technology_values.index("Python"))
            view.change_associations("technology", True)
            platform_values = [view.lookup_widgets["platform"]["available"].get(i) for i in
                               range(view.lookup_widgets["platform"]["available"].size())]
            view.lookup_widgets["platform"]["available"].selection_set(platform_values.index("Windows"))
            view.change_associations("platform", True)
            keyword_values = [view.lookup_widgets["keyword"]["available"].get(i) for i in
                              range(view.lookup_widgets["keyword"]["available"].size())]
            if keyword_values:
                view.lookup_widgets["keyword"]["available"].selection_set(0)
                view.change_associations("keyword", True)
            pending = studio.metadata.get("synthetic-contract")
            assert pending["description"] == initial["description"] and pending["category"] == initial["category"]
            child_button(view.metadata_editor, "Save").invoke()
            wait(app)
            saved = studio.metadata.get("synthetic-contract")
            assert saved["name"] == "Saved native fixture"
            assert saved["description"] == "Native desktop fixture" and saved["category"] == "Desktop App"
            assert saved["technologies"] == ["Python"] and saved["platforms"] == ["Windows"]
            assert not view.metadata_editor.winfo_manager() and view.metadata_readonly.winfo_manager()
            assert view.readonly_fields["description"].get("1.0", "end-1c") == saved["description"]
            assert view.readonly_fields["technologies"].get("1.0", "end-1c") == ", ".join(saved["technologies"])

            child_button(view.metadata_readonly, "Edit").invoke()
            view.meta_vars["name"].set("Navigation should discard")
            view.meta_text["description"].delete("1.0", "end")
            view.meta_text["description"].insert("1.0", "Unsaved navigation edit")
            app.show("Settings")
            wait(app)
            assert studio.metadata.get("synthetic-contract") == saved
            app.show("Blueprint Library")
            wait(app)
            view = app.library_view
            assert view.readonly_fields["name"].get("1.0", "end-1c") == saved["name"]
            assert view.readonly_fields["description"].get("1.0", "end-1c") == saved["description"]
            assert studio.metadata.database.name == "blueprints" and studio.databases["application"].path.is_file()
            assert all(isinstance(studio.metadata.catalog(kind), list) for kind in ("category", "technology", "platform", "keyword"))
            view.metadata_search()
            wait(app)
            search_dialog = next(window for window in root.winfo_children()
                                 if isinstance(window, tk.Toplevel) and window.title() == "Search blueprint metadata")
            selectors = descendants(search_dialog, ttk.Combobox)
            assert len(selectors) == 4, len(selectors)
            assert "readonly" in selectors[0].state(), selectors[0].state()
            selectors[0].set("Desktop App")
            selectors[1].set("Python")
            selectors[2].set("Windows")
            selectors[3].set(saved["keywords"][0] if saved["keywords"] else "")
            child_button(search_dialog, "Search").invoke()
            wait(app)
            assert view.table.get_children()
            view.tabs.select(2)
            view.files.selection_set("README.md")
            wait(app)
            assert "Fixture" in view.preview.get("1.0", "end-1c")
            app.nav["Blueprint Library"].invoke()
            wait(app)
            reopened = app.library_view
            assert reopened.tabs.select() == reopened.tabs.tabs()[0]
            assert reopened.metadata_readonly.winfo_viewable()
            saved_parent = parent / "saved-repositories"
            saved_parent.mkdir()
            initial_defaults = {"repository_parent": str(saved_parent), "author": "Saved author"}
            studio.application.save_settings(initial_defaults)
            app.show("New Project")
            wait(app)
            blueprint, versions = descendants(app.body, ttk.Combobox)
            assert blueprint.cget("values") == ("synthetic-contract",)
            assert versions.cget("values") == ("1.10.0", "1.9.0", "1.0.0")
            setup = config(parent, targets=[host])
            omitted = parent / "setup-omitted-version.json"
            omitted.write_text(json.dumps(setup), encoding="utf-8")
            cli = subprocess.run([sys.executable, "-m", "application_blueprint_studio", "--data-dir", str(studio.data),
                                  "--json", "project", "plan", "--config", str(omitted)],
                                 capture_output=True, text=True, timeout=30, check=True)
            cli_plan = json.loads(cli.stdout)["data"]
            assert versions.get() == cli_plan["setup"]["blueprint_version"] == "1.10.0"
            assert cli_plan["digest"] == latest.digest
            versions.set("1.0.0")
            versions.event_generate("<<ComboboxSelected>>")
            child_button(app.body, "Next").invoke()
            wait(app)
            assert app.wizard.step == 1 and app.wizard.selected["blueprint_id"] == "synthetic-contract"
            assert app.wizard.selected["digest"] == package.digest
            fields = app.wizard.fields
            assert all(fields[key].get() == value for key, value in initial_defaults.items())
            entries = {str(widget.cget("textvariable")): widget for widget in descendants(app.body, ttk.Entry)}
            entries[str(fields["name"])].insert(0, "My Recipe App")
            assert (fields["slug"].get(), fields["identifier"].get()) == ("my-recipe-app", "my_recipe_app")
            slug_entry = entries[str(fields["slug"])]
            slug_entry.delete(0, "end")
            slug_entry.insert(0, "custom-folder")
            fields["name"].set("3 Café Tools")
            assert (fields["slug"].get(), fields["identifier"].get()) == ("custom-folder", "project_3_cafe_tools")
            child_button(app.body, "Back").invoke()
            wait(app)
            child_button(app.body, "Next").invoke()
            wait(app)
            app.wizard.fields["name"].set("class")
            assert app.wizard.fields["slug"].get() == "custom-folder"
            assert app.wizard.fields["identifier"].get() == "project_class"
            for key, field in app.wizard.fields.items():
                field.set(setup["repository_parent"] if key == "repository_parent" else setup["project"][key])
            child_button(app.body, "Next").invoke()
            assert app.wizard.step == 2 and "demo" in app.wizard.form.fields
            child_button(app.body, "Back").invoke()
            assert app.wizard.step == 1
            child_button(app.body, "Next").invoke()
            child_button(app.body, "Review plan").invoke()
            wait(app)
            assert app.wizard.step == 3 and app.wizard.plan["setup"]["options"] == {"demo": False}
            plan_labels = {label.cget("text") for label in descendants(app.body, ttk.Label)}
            assert {"Destination", str(parent / "example"), "Project", "Blueprint", "Options and palettes",
                    "Demo", "Off", "Pending", f"Generation checks on {host.capitalize()}"} <= plan_labels
            assert not {"Passed", "Failed"} & plan_labels
            assert not descendants(app.body, tk.Text)
            child_button(app.body, "Copy path").invoke()
            assert root.clipboard_get() == str(parent / "example")
            geometry = root.geometry()
            root.geometry("860x585")
            root.update()
            generate = child_button(app.body, "Generate…")
            assert generate.winfo_viewable() and generate.winfo_width() > 1
            assert generate.winfo_x() + generate.winfo_width() <= generate.master.winfo_width()
            child_button(app.body, "▸  Technical details").invoke()
            root.update()
            tabs, = descendants(app.body, ttk.Notebook)
            assert tuple(tabs.tab(tab, "text") for tab in tabs.tabs()) == ("Planned files", "Check commands", "Plan JSON")
            tab = root.nametowidget(tabs.tabs()[-1])
            tabs.select(tab)
            plan_text, = descendants(tab, tk.Text)
            assert json.loads(plan_text.get("1.0", "end-1c")) == app.wizard.plan
            assert any(app.wizard.plan["digest"] in label.cget("text") for label in descendants(app.body, ttk.Label))
            child_button(app.body, "▾  Technical details").invoke()
            assert not tabs.winfo_viewable()
            root.geometry(geometry)
            root.update()
            configuration = parent / "setup.json"
            with patch("application_blueprint_studio.wizard.filedialog.asksaveasfilename", return_value=str(configuration)):
                child_button(app.body, "Save setup…").invoke()
            assert json.loads(configuration.read_text(encoding="utf-8")) == app.wizard.plan["setup"]
            child_button(app.body, "▸  Technical details").invoke()
            child_button(app.body, "Copy CLI command").invoke()
            assert "project create" in root.clipboard_get() and str(configuration) in root.clipboard_get()
            output = subprocess.run([sys.executable, "-m", "application_blueprint_studio", "--data-dir", str(studio.data),
                                     "--json", "project", "plan", "--config", str(configuration)],
                                    capture_output=True, text=True, timeout=30, check=True)
            assert json.loads(output.stdout)["data"] == app.wizard.plan
            with patch("application_blueprint_studio.wizard.simpledialog.askstring", return_value="Native fixture"):
                child_button(app.body, "Save profile…").invoke()
                wait(app)
            [profile] = studio.application.profiles()
            app.wizard.load(profile["setup"])
            wait(app)
            assert app.wizard.step == 1 and app.wizard.fields["name"].get() == setup["project"]["name"]
            fields = app.wizard.fields
            fields["name"].set("Renamed draft")
            for key in ("slug", "identifier", "author"):
                assert fields[key].get() == setup["project"][key]
            assert fields["repository_parent"].get() == str(parent)
            fields["name"].set(setup["project"]["name"])
            child_button(app.body, "Next").invoke()
            child_button(app.body, "Review plan").invoke()
            wait(app)
            with patch("application_blueprint_studio.wizard.messagebox.askyesno", return_value=False):
                child_button(app.body, "Generate…").invoke()
            assert studio.application.settings() == initial_defaults
            with patch("application_blueprint_studio.wizard.messagebox.askyesno", return_value=True):
                child_button(app.body, "Generate…").invoke()
                wait(app)
            assert app.wizard.step == 5 and app.wizard.result["verification"] == "passed"
            provenance = json.loads((parent / "example" / ".abs-provenance.json").read_text(encoding="utf-8"))
            assert (provenance["blueprint_version"], provenance["digest"]) == ("1.0.0", package.digest)
            assert studio.history(app.wizard.result["job_id"])["status"] == "succeeded"
            assert app.wizard.generation_seconds > 0
            labels = {label.cget("text") for label in descendants(app.body, ttk.Label)}
            assert {"✓  Project generated successfully", "Generation time", "Version 1.0.0",
                    "✓  1 generation check passed", setup["project"]["name"], setup["project"]["author"],
                    setup["project"]["description"], sealed_metadata["name"], sealed_metadata["category"],
                    ", ".join(sealed_metadata["technologies"]), sealed_metadata["prerequisites"]} <= labels
            assert saved["name"] not in labels
            child_button(app.body, "Copy path").invoke()
            assert root.clipboard_get() == str(parent / "example")
            with patch.object(app, "open_path") as open_path:
                child_button(app.body, "Open project folder").invoke()
                open_path.assert_called_once_with(parent / "example")
                open_path.reset_mock()
                child_button(app.body, "Open README").invoke()
                open_path.assert_called_once_with(parent / "example" / "README.md")
                assert (parent / "example" / "README.md").is_file()
            copy_json = child_button(app.body, "Copy JSON")
            assert not copy_json.winfo_viewable()
            child_button(app.body, "▸  Technical details").invoke()
            root.update()
            assert copy_json.winfo_viewable()
            copy_json.invoke()
            assert json.loads(root.clipboard_get()) == app.wizard.result
            child_button(app.body, "▾  Technical details").invoke()
            root.update()
            assert not copy_json.winfo_viewable()
            generated_defaults = {"repository_parent": str(parent), "author": setup["project"]["author"]}
            assert studio.application.settings() == generated_defaults
            child_button(app.body, "New Project").invoke()
            wait(app)
            child_button(app.body, "Next").invoke()
            wait(app)
            fields = app.wizard.fields
            assert all(fields[key].get() == value for key, value in generated_defaults.items())
            assert all(fields[key].get() == "" for key in ("name", "slug", "identifier"))
            fields["name"].set("Occupied Destination")
            fields["author"].set("Unsaved author")
            fields["repository_parent"].set(str(saved_parent))
            child_button(app.body, "Next").invoke()
            child_button(app.body, "Review plan").invoke()
            wait(app)
            (saved_parent / "occupied-destination").mkdir()
            with patch("application_blueprint_studio.wizard.messagebox.askyesno", return_value=True):
                child_button(app.body, "Generate…").invoke()
                wait(app)
            assert app.wizard.result["status"] == "failed"
            labels = {label.cget("text") for label in descendants(app.body, ttk.Label)}
            assert {"Generation failed", "Planned location", app.wizard.result["message"]} <= labels
            assert not any(button.cget("text") == "Open project folder" for button in descendants(app.body, ttk.Button))
            child_button(app.body, "Back to review").invoke()
            assert app.wizard.step == 3
            assert studio.application.settings() == generated_defaults
            for page in NAVIGATION:
                app.nav[page].invoke()
                wait(app)
                assert app.current == page
            checkout = Path(__file__).resolve().parents[1]
            source = checkout / "blueprints" / "python-tkinter"
            app.nav["Blueprint Library"].invoke()
            wait(app)
            with patch("application_blueprint_studio.gui_library.filedialog.askdirectory", return_value=str(source)), \
                    patch("application_blueprint_studio.gui_library.messagebox.askyesno", side_effect=[False, True]) as prompt:
                child_button(app.body, "Import folder…").invoke()
                assert {row["blueprint_id"] for row in studio.library.versions()} == {"synthetic-contract"}
                child_button(app.body, "Import folder…").invoke()
                wait(app)
                assert prompt.call_count == 2
            bundled = studio.validate_package(checkout / "artifacts" / "blueprints" / "python-tkinter-1.0.1.zip")
            assert studio.library.describe("python-tkinter", "1.0.1")["digest"] == bundled["digest"]
            assert "Imported Python Tkinter Desktop 1.0.1" in app.library_view.notice.cget("text")
            assert "New Project" in app.library_view.notice.cget("text")
            verify_metadata_import(app, parent)
            app.show("New Project")
            wait(app)
            blueprint, versions = descendants(app.body, ttk.Combobox)
            assert blueprint.cget("values") == ("native-metadata", "python-tkinter", "synthetic-contract")
            for key, labels in (("python-tkinter", ("1.0.1",)),
                                ("synthetic-contract", ("1.10.0", "1.9.0", "1.0.0"))):
                blueprint.set(key)
                blueprint.event_generate("<<ComboboxSelected>>")
                wait(app)
                assert versions.cget("values") == labels
                assert versions.get() == labels[0]
            app.wizard.load(setup)
            wait(app)
            assert app.wizard.draft["blueprint_version"] == "1.10.0"
            assert app.wizard.draft["expected_digest"] == latest.digest
            studio.library.install(review_fixture(host, "2.0.0"))

            def begin_review(slug):
                app.show("New Project")
                wait(app)
                review_setup = dict(config(parent, slug=slug, targets=[host]), blueprint_version="2.0.0")
                app.wizard.load(review_setup)
                wait(app)
                child_button(app.body, "Next").invoke()
                child_button(app.body, "Review plan").invoke()
                wait(app)
                assert any("abs-fixture-missing-runtime" in label.cget("text") for label in descendants(app.body, ttk.Label))
                labels = {label.cget("text") for label in descendants(app.body, ttk.Label)}
                assert {"Blocked", "Pending", "Missing runtime"} <= labels
                assert not {"Passed", "Failed"} & labels
                assert child_button(app.body, "Generate…").instate(("!disabled",))
                with patch("application_blueprint_studio.wizard.messagebox.askyesno", return_value=True):
                    child_button(app.body, "Generate…").invoke()
                    wait(app)
                assert app.wizard.result["verification"] == "review-required"
                labels = "\n".join(label.cget("text") for label in descendants(app.body, ttk.Label))
                for check in (f"Generation checks on {host.capitalize()}", "Failed  ·  test-failure",
                              "Blocked  ·  missing-runtime", "Passed  ·  passing"):
                    assert check in labels
                assert not (parent / slug).exists()
                return app.wizard.result["job_id"]

            published = begin_review("ui-review-publish")
            with patch.object(app, "detail") as check_output:
                child_button(app.body, "View output").invoke()
                assert "Fixture assertion details" in check_output.call_args.args[1]
            child_button(app.body, "▸  Technical details").invoke()
            child_button(app.body, "Copy publish command").invoke()
            assert f"project publish --job {published} --review {app.wizard.result['review']} --confirm" in root.clipboard_get()
            child_button(app.body, "Publish with warnings").invoke()
            wait(app)
            assert app.wizard.result["verification"] == "warnings"
            assert app.wizard.result["job_id"] == published
            assert (parent / "ui-review-publish" / ".abs-provenance.json").is_file()
            assert any(label.cget("text") == "Generated with warnings" for label in descendants(app.body, ttk.Label))

            cancelled = begin_review("ui-review-cancel")
            child_button(app.body, "Decide later").invoke()
            wait(app)
            app.show_job(cancelled)
            wait(app)
            child_button(root, "Cancel generation").invoke()
            wait(app)
            assert studio.history(cancelled)["status"] == "cancelled"
            assert not (parent / "ui-review-cancel").exists()
            other_host = "linux" if host == "windows" else "windows"
            studio.library.install(validate_entries(fixture("2.0.1", targets=[other_host])))
            app.show("New Project")
            wait(app)
            app.wizard.load(dict(config(parent, slug="ui-other-host", targets=[other_host]), blueprint_version="2.0.1"))
            wait(app)
            child_button(app.body, "Next").invoke()
            child_button(app.body, "Review plan").invoke()
            wait(app)
            labels = {label.cget("text") for label in descendants(app.body, ttk.Label)}
            assert "Skipped" in labels and any(f"Run this check on {other_host}" in label for label in labels)
            root.geometry("900x640")
            root.update()
            assert root.winfo_width() >= 850
        finally:
            for timer in root.tk.splitlist(root.tk.call("after", "info")):
                root.after_cancel(timer)
            root.destroy()

        root = tk.Tk()
        try:
            app = Desktop(root, Studio(studio.data))
            wait(app)
            child_button(app.body, "New Project").invoke()
            wait(app)
            child_button(app.body, "Next").invoke()
            wait(app)
            assert all(app.wizard.fields[key].get() == value for key, value in generated_defaults.items())
            print(canonical({"status": "passed", "platform": sys.platform, "screens": NAVIGATION,
                             "verified": ["recovery", "lazy file preview", "generic option form", "setup and profile",
                                          "live project suggestions, independent overrides, defaults after generation and restart",
                                          "metadata read-only, edit, save, cancel, navigation discard and search",
                                          "one row per blueprint, numeric version selection, older export",
                                          "GUI and CLI version parity, pinned setup and older generation", "history", "resize",
                                          "readable preflight plan, small-window actions, exact details, clipboard and host-specific check statuses",
                                          "result snapshot, elapsed time, project actions, exact JSON and failure recovery",
                                          "check warnings, output, explicit publication and cancelling from persistent job history",
                                          "metadata import dialog in all themes, cancel, keep, overwrite, edit and search",
                                          "bundled blueprint import from source-folder selection"]}).decode())
        finally:
            root.destroy()


if __name__ == "__main__":
    main()
