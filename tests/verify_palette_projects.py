"""Generate nine projects through the ABS CLI and exercise their independent runtimes."""

import argparse
from contextlib import ExitStack, closing
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from importlib import import_module
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread

from werkzeug.middleware.dispatcher import DispatcherMiddleware
from werkzeug.serving import make_server
from werkzeug.wrappers import Response


CHECKOUT = Path(__file__).resolve().parents[1]
BLUEPRINTS = {"python-tkinter": "1.3.2", "python-web": "1.1.1", "pwa-interactive-workspace": "1.1.0"}
CASES = {
    "zero": [],
    "single": ["--palette", "forest-mint-dark"],
    "multi": ["--palette", "forest-mint-dark", "--palette", "warm-coral-light",
              "--default-palette", "warm-coral-light"],
}

# Probe generated Tk controls with real windows and real settings storage across app restarts.
TK_RUN = """
from contextlib import contextmanager
from importlib import import_module
import logging
from pathlib import Path
import sys
import tkinter as tk

module, directory, mode = sys.argv[1:]
app = import_module(f"{module}.app")

@contextmanager
def launch():
    root = tk.Tk()
    store = app.Store(Path(directory), theme="system", demo=False)
    desktop = app.Desktop(root, store, logging.getLogger("palette-check"))
    root.update()
    try:
        yield desktop
    finally:
        root.destroy()

with launch() as window:
    expected = {"zero": "#f2f5f8", "single": "#101A18", "multi": "#F7EBE4"}[mode]
    assert window.root.cget("background").casefold() == expected.casefold()
    window.shell.buttons["Settings"].invoke()
    window.root.update()
    assert hasattr(window, "theme_value") == (mode == "multi")
    if mode == "multi":
        assert window.theme.selected == "warm-coral-light"
        assert window.theme.style.lookup("Primary.TButton", "foreground") == "#FFF9F4"
        label = next(label for label, key in window.theme_choices.items() if key == "forest-mint-dark")
        window.theme_value.set(label)
        window.apply_button.invoke()
        window.root.update()
        assert window.theme.style.lookup("Primary.TButton", "background") == "#B8E8C9"
        assert window.theme.style.lookup("Primary.TButton", "background", ("active",)) == "#CEF3DA"
        assert window.theme.style.lookup("Primary.TButton", "foreground", ("active",)) == "#15271C"
        assert window.root.cget("background") == "#101A18"

if mode == "multi":
    with launch() as window:
        assert window.theme.selected == "forest-mint-dark" and window.root.cget("background") == "#101A18"
        window.store.set_theme("unavailable")
    with launch() as window:
        assert window.theme.selected == "warm-coral-light" and window.root.cget("background") == "#F7EBE4"
"""


class StaticAssets(SimpleHTTPRequestHandler):
    """Serve the published PWA releases from a common loopback origin."""

    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".mjs": "text/javascript",
                      ".json": "application/json", ".webmanifest": "application/manifest+json"}

    def log_message(self, *_args):
        pass


def runtime(*argv, project: Path) -> subprocess.CompletedProcess:
    """Execute a generated application with only its own source on PYTHONPATH."""
    environment = dict(os.environ, PYTHONPATH=str(project / "src"), PYTHONDONTWRITEBYTECODE="1")
    return subprocess.run(argv, cwd=project, env=environment, check=True, timeout=120)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--abs-python", type=Path, required=True)
    parser.add_argument("--browser", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--standalone-python", type=Path, help="Python with the reviewed Tkinter PyInstaller build tools")
    args = parser.parse_args()
    evidence = args.evidence.resolve()
    evidence.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="abs-palette-matrix-") as temporary, ExitStack() as stack:
        root = Path(temporary)
        public = root / "public"
        public.mkdir()
        report = {}
        web = {}
        for blueprint, expected_version in BLUEPRINTS.items():
            report[blueprint] = {}
            for case, flags in CASES.items():
                slug = f"{blueprint}-{case}"
                module = slug.replace("-", "_")
                example = CHECKOUT / "blueprints" / blueprint / "examples/default.json"
                request = json.loads(example.read_bytes())
                request.pop("blueprint_version", None)
                request["repository_parent"] = str(root)
                request["project"].update(slug=slug, identifier=module, name=f"{blueprint} {case}")
                request["git"] = {"initialize": False, "initial_commit": False}
                setup = root / f"{slug}.json"
                setup.write_text(json.dumps(request), encoding="utf-8")
                command = [str(args.abs_python.resolve()), "-m", "application_blueprint_studio",
                           "--data-dir", str(CHECKOUT / "db"), "--json", "project", "create",
                           "--config", str(setup), "--allow-execute", *flags]
                # Generate with the authoritative library without adding temporary jobs to owner history.
                # The disposable application database below uses the same installed blueprint snapshot.
                command[4] = str(root / "data")
                data = root / "data"
                environment = dict(os.environ, PYTHONPATH=str(CHECKOUT / "src"))
                if not data.exists():
                    import sqlite3
                    data.mkdir()
                    with closing(sqlite3.connect((CHECKOUT / "db/blueprints.db").as_uri() + "?mode=ro", uri=True)) as source:
                        with closing(sqlite3.connect(data / "blueprints.db")) as target:
                            source.backup(target)
                    (data / ".blueprints.maintenance").touch()
                    subprocess.run(command[:5] + ["database", "initialize", "--database", "application", "--confirm"],
                                   cwd=CHECKOUT, env=environment, capture_output=True, check=True, timeout=60)
                    inventory = subprocess.check_output(command[:6] + ["blueprint", "list"], env=environment, text=True)
                    installed = {(row["blueprint_id"], row["version"]) for row in json.loads(inventory)["data"]["versions"]}
                    for key, version in BLUEPRINTS.items():
                        if (key, version) not in installed:
                            archive = CHECKOUT / "artifacts/blueprints" / f"{key}-{version}.zip"
                            subprocess.run(command[:6] + ["blueprint", "import", "--source", str(archive),
                                                          "--metadata-resolution", "keep-existing"],
                                           env=environment, capture_output=True, check=True, timeout=60)
                generated = subprocess.run(command, cwd=CHECKOUT, env=environment, capture_output=True, text=True, timeout=90)
                assert generated.returncode == 0, generated.stdout + generated.stderr
                project = root / slug
                provenance = json.loads((project / ".abs-provenance.json").read_bytes())
                assert provenance["blueprint_version"] == expected_version
                report[blueprint][case] = {"digest": provenance["digest"], "generation": "passed"}
                if blueprint == "python-tkinter":
                    runtime(sys.executable, "scripts/smoke_gui.py", project=project)
                    runtime(sys.executable, "-c", TK_RUN, module, str(root / f"{slug}-profile"), case,
                            project=project)
                    report[blueprint][case]["native"] = "passed"
                elif blueprint == "python-web":
                    runtime(sys.executable, "scripts/check.py", "--web", project=project)
                    sys.path.insert(0, str(project / "src"))
                    web[case] = import_module(f"{module}.web").create_app(log_to_disk=False)
                    sys.path.pop(0)
                    report[blueprint][case]["flask"] = "passed"
                else:
                    for mount in ("multi", "other") if case == "multi" else (case,):
                        build = subprocess.run(["node", "build/build.mjs", f"/{mount}/"], cwd=project,
                                               capture_output=True, text=True, check=True, timeout=60)
                        release = Path(build.stdout.strip().split(" in ", 1)[1])
                        shutil.copytree(release, public / mount)
                    report[blueprint][case]["static_build"] = "passed"
                print(blueprint, case, report[blueprint][case], flush=True)

        web["other"] = web["multi"]
        application = DispatcherMiddleware(Response("Unavailable", status=404), {f"/{key}": app for key, app in web.items()})
        flask_server = make_server("127.0.0.1", 0, application, threaded=True)
        pwa_server = ThreadingHTTPServer(("127.0.0.1", 0), lambda *a, **kw: StaticAssets(*a, directory=public, **kw))
        for server in (flask_server, pwa_server):
            stack.callback(server.server_close)
            Thread(target=server.serve_forever, daemon=True).start()
            stack.callback(server.shutdown)
        browser = subprocess.run(["node", str(CHECKOUT / "tests/palette_browser.mjs"), str(args.browser.resolve()),
                                  str(root / "chromium"), str(evidence), f"http://127.0.0.1:{flask_server.server_port}",
                                  f"http://127.0.0.1:{pwa_server.server_port}"],
                                 cwd=root, capture_output=True, text=True, timeout=120)
        assert browser.returncode == 0, browser.stdout + browser.stderr
        report["browser"] = json.loads(browser.stdout)
        (evidence / "color-palettes-windows.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(browser.stdout, end="")
        if args.standalone_python:
            project = root / "python-tkinter-multi"
            runtime(str(args.standalone_python.resolve()), "scripts/package_and_smoke.py", project=project)
            report["python-tkinter"]["multi"]["standalone"] = "passed"
            (evidence / "color-palettes-windows.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
