"""Exercise palette management and generation with real Tk controls on a desktop."""

import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import tkinter as tk
from tkinter import ttk
from unittest.mock import patch

from application_blueprint_studio.application import Studio
from application_blueprint_studio.domain import StudioError
from application_blueprint_studio.gui import Desktop
from fixture_package import config
from native_gui import child_button, descendants, wait


def main():
    with TemporaryDirectory(prefix="abs-native-palettes-") as directory:
        parent = Path(directory)
        studio = Studio(parent / "data")
        studio.startup()
        checkout = Path(__file__).resolve().parents[1]
        studio.install(checkout / "artifacts/blueprints/python-tkinter-1.3.2.zip")
        root = tk.Tk()
        app = Desktop(root, studio, initial=False)
        def fail_callback(_kind, error, trace):
            raise error.with_traceback(trace)
        root.report_callback_exception = fail_callback

        def select_studio_palette(app, name):
            app.show("Settings")
            wait(app)
            picker = next(box for box in descendants(app.body, ttk.Combobox)
                          if "Built-in theme" in box.cget("values"))
            picker.set(name)
            picker.event_generate("<<ComboboxSelected>>")
            wait(app)
            assert picker.get() == name

        try:
            def package(name, adjective, background, foreground):
                directory = parent / name
                directory.mkdir()
                tokens = {"name": adjective, "source": "Native check", "variant": "dark",
                          "colors": dict.fromkeys(("background", "surface", "border", "selection"), background)
                          | dict.fromkeys(("text", "textMuted", "primary", "primaryHover"), foreground)
                          | {"onPrimary": background}}
                (directory / "tokens.json").write_text(json.dumps(tokens), encoding="utf-8")
                (directory / "README.md").write_text("Verified palette documentation", encoding="utf-8")
                (directory / "examples").mkdir()
                image = tk.PhotoImage(master=root, width=80, height=60)
                image.put(foreground, to=(0, 0, 80, 60))
                png = image.tk.call(str(image), "data", "-format", "png")
                (directory / "swatches.png").write_bytes(png)
                (directory / "examples/example.png").write_bytes(png)
                return directory

            mint = package("native-mint", "Native Mint", "#101a18", "#f0f2e9")
            coral = package("native-coral", "Native Coral", "#261915", "#ffece2")
            updated = package("native-updated", "Updated Mint", "#142922", "#ffeedd")
            app.nav["Color Palette Library"].invoke()
            wait(app)
            view = app.palette_view
            for source in (mint, coral):
                with patch("application_blueprint_studio.gui_palettes.filedialog.askdirectory", return_value=str(source)):
                    child_button(app.body, "Import…").invoke()
                    wait(app)
                    assert view.tree.selection() == (source.name,)
            view.query.set("native check mint #101a18")
            child_button(app.body, "Search").invoke()
            wait(app)
            assert view.tree.get_children() == ("native-mint",)
            view.tree.selection_set("native-mint")
            wait(app)
            tabs, = descendants(view.detail, ttk.Notebook)
            assert any(label.cget("text") == "text  #f0f2e9" for label in descendants(view.detail, ttk.Label))
            for idx in (2, 3):
                tabs.select(idx)
                root.update()
                child_button(root.nametowidget(tabs.tabs()[idx]), "Open preview").invoke()
                wait(app)
                if idx == 2:
                    assert view.image.width() == 80 and view.image.get(1, 1) == (240, 242, 233)
                else:
                    assert descendants(tabs, tk.Text)[-1].get("1.0", "end-1c") == "Verified palette documentation"
            select_studio_palette(app, "Native Mint (native-mint)")
            assert studio.application.settings()["studio_palette"] == "native-mint"
            assert root.cget("background") == "#101a18"
            style = ttk.Style(root)
            assert style.lookup("TLabel", "foreground") == "#f0f2e9"
            assert style.lookup("Primary.TButton", "background") == "#f0f2e9"
            assert style.lookup("Primary.TButton", "foreground", ("!disabled",)) == "#101a18"
            app.nav["Color Palette Library"].invoke()
            wait(app)
            view = app.palette_view
            view.tree.selection_set("native-mint")
            wait(app)
            with patch("application_blueprint_studio.gui_palettes.filedialog.askdirectory", return_value=str(updated)):
                child_button(app.body, "Update…").invoke()
                wait(app)
                assert view.tree.item("native-mint", "text") == "Updated Mint"
            assert root.cget("background") == "#142922"
            for slug, chosen in (("native-one", ("native-mint",)), ("native-many", ("native-coral", "native-mint"))):
                app.show("New Project")
                wait(app)
                draft = config(parent, slug=slug, targets=["windows" if sys.platform == "win32" else "linux"])
                draft["blueprint_id"] = "python-tkinter"
                app.wizard.load(draft)
                wait(app)
                child_button(app.body, "Next").invoke()
                assert app.wizard.step == 2
                for control in descendants(app.body, ttk.Checkbutton):
                    if any(control.cget("text").endswith(f"({key})") for key in chosen):
                        control.invoke()
                assert bool(app.wizard.palette_default_row.winfo_manager()) == (len(chosen) > 1)
                if len(chosen) > 1:
                    app.wizard.palette_menu.set("native-coral")
                child_button(app.body, "Review plan").invoke()
                wait(app)
                assert app.wizard.step == 3
                expected_palettes = "Updated Mint (default)" if len(chosen) == 1 else "Native Coral (default), Updated Mint"
                assert any(label.cget("text") == expected_palettes for label in descendants(app.body, ttk.Label))
                pinned = parent / f"{slug}.json"
                pinned.write_text(json.dumps(app.wizard.plan["setup"]), encoding="utf-8")
                cli = subprocess.run([sys.executable, "-m", "application_blueprint_studio", "--data-dir", str(studio.data),
                                      "--json", "project", "plan", "--config", str(pinned)],
                                     capture_output=True, text=True, check=True, timeout=45)
                assert json.loads(cli.stdout)["data"] == app.wizard.plan
                with patch("application_blueprint_studio.wizard.messagebox.askyesno", return_value=True):
                    child_button(app.body, "Generate…").invoke()
                    wait(app)
                assert app.wizard.step == 5 and app.wizard.result["verification"] == "passed"
                bundle = json.loads((parent / slug / "src" / "fixture_app" / "palette-bundle.json").read_bytes())
                expected_default = "native-coral" if len(chosen) > 1 else "native-mint"
                assert bundle["default"] == expected_default and [item["id"] for item in bundle["palettes"]] == list(chosen)
                assert studio.application.settings()["studio_palette"] == "native-mint"
                assert root.cget("background") == "#142922"
            app.nav["Color Palette Library"].invoke()
            wait(app)
            view = app.palette_view
            view.tree.selection_set("native-mint")
            wait(app)
            with patch("application_blueprint_studio.gui_palettes.messagebox.askyesno", return_value=True):
                child_button(app.body, "Remove…").invoke()
                wait(app)
            assert view.tree.get_children() == ("native-coral",)
            assert root.cget("background") == "#f5f7fa"
            assert studio.application.settings()["studio_palette"] == "native-mint"
            select_studio_palette(app, "Native Coral (native-coral)")
            assert root.cget("background") == "#261915"
            select_studio_palette(app, "Built-in theme")
            assert studio.application.settings()["studio_palette"] is None
            assert root.cget("background") == "#f5f7fa"
            select_studio_palette(app, "Native Coral (native-coral)")
            unreadable = package("native-unreadable", "Unreadable", "#343434", "#343434")
            studio.palettes.save(unreadable)
            try:
                studio.save_setting("studio_palette", "native-unreadable")
            except StudioError as error:
                assert error.reason == "studio-palette"
            else:
                raise AssertionError("Studio accepted a palette whose text matches its background.")
            assert studio.application.settings()["studio_palette"] == "native-coral"
        finally:
            for timer in root.tk.splitlist(root.tk.call("after", "info")):
                root.after_cancel(timer)
            root.destroy()
        root = tk.Tk()
        root.report_callback_exception = fail_callback
        try:
            reopened = Desktop(root, Studio(parent / "data"))
            wait(reopened)
            assert root.cget("background") == "#261915"
            assert ttk.Style(root).lookup("Treeview", "foreground") == "#ffece2"
            reopened.show("Settings")
            wait(reopened)
            picker = next(box for box in descendants(reopened.body, ttk.Combobox)
                          if "Built-in theme" in box.cget("values"))
            assert picker.get() == "Native Coral (native-coral)"
            assert "Unreadable (native-unreadable)" not in picker.cget("values")
            print("PASS native Tk palette library, independent generated palettes, live Studio switching, update, fallback and restart")
        finally:
            root.destroy()


if __name__ == "__main__":
    main()
