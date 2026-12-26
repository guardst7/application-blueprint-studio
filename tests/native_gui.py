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
from application_blueprint_studio.packages import validate_entries
from application_blueprint_studio.processes import platform_id
from fixture_package import config, fixture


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
            app.nav["Blueprint Library"].invoke()
            wait(app)
            assert "Initialize or restore" in app.library_view.notice.cget("text")
            for database in studio.databases.values():
                database.initialize()
            package = validate_entries(fixture(targets=[host]))
            studio.library.install(package)
            studio.verification.verify("synthetic-contract", "1.0.0", allow_execute=True)
            studio.verification.certify("synthetic-contract", "1.0.0", confirm=True, operator="Native test")
            studio.lifecycle("activate", "synthetic-contract", "1.0.0", confirm=True, operator="Native test")
            view = app.library_view
            view.refresh()
            wait(app)
            assert view.current["digest"] == package.digest
            view.tabs.select(1)
            view.files.selection_set("README.md")
            wait(app)
            assert "Fixture" in view.preview.get("1.0", "end-1c")
            app.show("New Project")
            wait(app)
            child_button(app.body, "Next").invoke()
            wait(app)
            assert app.wizard.step == 1 and app.wizard.selected["blueprint_id"] == "synthetic-contract"
            setup = config(parent, targets=[host])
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
            configuration = parent / "setup.json"
            with patch("application_blueprint_studio.wizard.filedialog.asksaveasfilename", return_value=str(configuration)):
                child_button(app.body, "Save setup…").invoke()
            assert json.loads(configuration.read_text(encoding="utf-8")) == app.wizard.plan["setup"]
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
            child_button(app.body, "Next").invoke()
            child_button(app.body, "Review plan").invoke()
            wait(app)
            with patch("application_blueprint_studio.wizard.messagebox.askyesno", return_value=True):
                child_button(app.body, "Generate…").invoke()
                wait(app)
            assert app.wizard.step == 5 and app.wizard.result["verification"] == "passed"
            assert (parent / "example" / ".abs-provenance.json").is_file()
            assert studio.history(app.wizard.result["job_id"])["status"] == "succeeded"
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
                assert [row["blueprint_id"] for row in studio.library.versions()] == ["synthetic-contract"]
                child_button(app.body, "Import folder…").invoke()
                wait(app)
                assert prompt.call_count == 2
            bundled = studio.validate_package(checkout / "artifacts" / "blueprints" / "python-tkinter-1.0.1.zip")
            assert studio.library.describe("python-tkinter", "1.0.1")["digest"] == bundled["digest"]
            assert "Imported Python Tkinter Desktop 1.0.1" in app.library_view.notice.cget("text")
            assert "New Project" in app.library_view.notice.cget("text")
            root.geometry("900x640")
            root.update()
            assert root.winfo_width() >= 850
            print(canonical({"status": "passed", "platform": sys.platform, "screens": NAVIGATION,
                             "verified": ["recovery", "lazy file preview", "generic option form", "setup and profile",
                                          "GUI and CLI plan parity", "native generation", "history", "resize",
                                          "bundled blueprint import from source-folder selection"]}).decode())
        finally:
            root.destroy()


if __name__ == "__main__":
    main()
