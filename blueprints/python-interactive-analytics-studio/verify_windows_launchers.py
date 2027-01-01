"""Launch two generated projects with a disposable Windows profile directory."""

import argparse
from contextlib import closing
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep


def wait_for(predicate, process, timeout):
    deadline = monotonic() + timeout
    while monotonic() < deadline:
        result = predicate()
        if result:
            return result
        if process.poll() is not None:
            raise RuntimeError(f"The Windows launcher exited with {process.returncode}.")
        sleep(.06)
    raise TimeoutError("The Windows launcher did not produce its window and initialized data.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first", type=Path)
    parser.add_argument("second", type=Path)
    parser.add_argument("--fresh", action="store_true",
                        help="Require absent project environments and test installation and offline relaunch.")
    args = parser.parse_args()
    if sys.platform != "win32":
        parser.error("A native Windows desktop is required.")
    user32 = ctypes.windll.user32
    callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows.argtypes = (callback, wintypes.LPARAM)
    user32.GetWindowTextW.argtypes = (wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
    user32.IsWindowVisible.argtypes = (wintypes.HWND,)
    user32.PostMessageW.argtypes = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)

    def titled_windows(title):
        handles = set()

        @callback
        def observe(handle, _):
            text = ctypes.create_unicode_buffer(256)
            user32.GetWindowTextW(handle, text, len(text))
            if text.value == title and user32.IsWindowVisible(handle):
                handles.add(handle)
            return True

        user32.EnumWindows(observe, 0)
        return handles

    results = []
    with TemporaryDirectory(prefix="analytics native launcher ") as scratch:
        profile = Path(scratch) / "local-profile"
        versions = []
        for project in (args.first.resolve(), args.second.resolve()):
            setup = json.loads((project / ".abs-setup.json").read_text(encoding="utf-8"))["project"]
            batch = project / "launch-windows.bat"
            title, slug = setup["name"], setup["slug"]
            before = titled_windows(title)
            cmd = os.environ["ComSpec"]
            env = dict(os.environ, LOCALAPPDATA=str(profile))
            if args.fresh:
                if (project / ".venv").exists():
                    raise AssertionError(f"{project} already has a virtual environment.")
                env.pop("ANALYTICS_PYTHON", None)
            else:
                env["ANALYTICS_PYTHON"] = sys.executable

            def launch(environment, timeout):
                """Wait for the native window and database marker, then close the window."""
                with subprocess.Popen(f'"{cmd}" /d /s /c ""{batch}""', executable=cmd, env=environment,
                                      cwd=scratch, creationflags=subprocess.CREATE_NO_WINDOW) as process:
                    try:
                        wait_for(lambda: titled_windows(title) - before, process, timeout)
                        marker = wait_for(lambda: next(profile.glob(f"{slug}-*/initialized"), None), process, 30)
                    finally:
                        for handle in titled_windows(title) - before:
                            user32.PostMessageW(handle, 0x0010, 0, 0)
                        try:
                            process.wait(timeout=12)
                        except subprocess.TimeoutExpired:
                            process.kill()
                            process.wait(timeout=12)
                    if process.returncode:
                        raise AssertionError(f"{slug} reported an error closing its native window.")
                return marker

            marker = launch(env, 240 if args.fresh else 30)
            if args.fresh:
                site = project / ".venv" / "Lib" / "site-packages"
                versions_before = {file: file.stat().st_mtime_ns for file in site.glob("*.dist-info/METADATA")}
                assert (project / ".venv" / "Scripts" / "python.exe").is_file() and versions_before
                assert launch(dict(env, PIP_NO_INDEX="1", PIP_FIND_LINKS=""), 30) == marker
                assert versions_before == {file: file.stat().st_mtime_ns for file in site.glob("*.dist-info/METADATA")}
            store = marker.parent
            database = store / "operations.db"
            preferences = store / "settings.json"
            versions.append(database)
            with closing(sqlite3.connect(database)) as connection:
                count = connection.execute("SELECT count(*) FROM asset_day").fetchone()[0]
                db_versions = connection.execute("SELECT version FROM schema_version ORDER BY version").fetchall()
                assert count == 8709 and db_versions == [(1,), (2,)]
            assert "geometry" in json.loads(preferences.read_text(encoding="utf-8"))
            results.append({"project": slug, "observations": count, "migration_versions": db_versions, "exit_code": 0})
        assert versions[0].parent != versions[1].parent
        with closing(sqlite3.connect(versions[0])) as first, closing(sqlite3.connect(versions[1])) as second:
            with first:
                first.execute("CREATE TABLE isolation_check (value TEXT)")
            assert second.execute("SELECT name FROM sqlite_schema WHERE name='isolation_check'").fetchone() is None
        print(json.dumps({"windows_native_launches": results, "storage_isolation": True,
                          "fresh_setup_and_offline_relaunch": args.fresh}, indent=2))


if __name__ == "__main__":
    main()
