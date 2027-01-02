"""Verify first launch, offline restart and dependency repair from published sources."""

import argparse
from contextlib import contextmanager
import csv
from io import BytesIO
import os
from pathlib import Path
import re
import socket
import subprocess
import tempfile
import time
from urllib.request import ProxyHandler, build_opener
from zipfile import ZipFile

PORT = re.compile(r"ready at (http://[^ ]+/)")


def free_port() -> int:
    """Select an ephemeral local port for a disposable server."""
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


@contextmanager
def launched(project: Path, cwd: Path, log: Path, environment: dict[str, str], *, args=()):
    """Start the public Windows or Linux launcher and clean up only its process tree."""
    if os.name == "nt":
        batch = project / "launch_windows.bat"
        command = ["cmd.exe", "/d", "/c", "call", str(batch), "--no-browser", *args]
        startup = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
    else:
        command = [str(project / "launch_linux.sh"), "--no-browser", *args]
        startup = {"start_new_session": True}
    with log.open("wb") as output:
        process = subprocess.Popen(command, cwd=cwd, env=environment, stdout=output,
                                   stderr=subprocess.STDOUT, **startup)
        try:
            yield process
        finally:
            if process.poll() is None:
                if os.name == "nt":
                    subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"],
                                   capture_output=True, timeout=15, check=False)
                else:
                    import signal
                    os.killpg(process.pid, signal.SIGTERM)
                process.wait(timeout=15)


def ready(process: subprocess.Popen, log: Path) -> str:
    """Wait for the real listener or report its launch failure."""
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        output = log.read_text(encoding="utf-8", errors="replace")
        if process.poll() is not None:
            raise RuntimeError(output)
        if address := PORT.search(output):
            return address[1]
        time.sleep(0.15)
    raise RuntimeError(f"Launcher did not serve within three minutes. See {log}.")


def smoke(address: str) -> None:
    """Read the dashboard, exercise a scope and validate its downloaded records."""
    opener = build_opener(ProxyHandler({}))
    with opener.open(address, timeout=10) as response:
        assert b'id="record-count">8,709' in response.read()
    query = "?site=North&start=2025-12-01&end=2025-12-31"
    with opener.open(address + "workspace/records" + query, timeout=10) as response:
        assert b"Asset-day records" in response.read()
    with opener.open(address + "export/records" + query, timeout=10) as response:
        with ZipFile(BytesIO(response.read())) as archive:
            rows = list(csv.DictReader(archive.read("records.csv").decode().splitlines()))
    assert len(rows) > 100 and {row["site_code"] for row in rows} == {"North"}
    print(f"Dashboard and filtered CSV passed ({len(rows)} North records).", flush=True)


def verify(project: Path, evidence: Path, wheels: list[Path]) -> None:
    """Test a newly generated project with no prebuilt environment."""
    env = os.environ.copy()
    for key in ("WEB_HOST", "WEB_PORT", "WEB_DATA_DIR", "WEB_SECURE_COOKIE", "PIP_TARGET", "PIP_PREFIX"):
        env.pop(key, None)
    venv = project / ".venv"
    assert not venv.exists() and not (project / ".env").exists()
    evidence.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="analytics-launch-cwd-") as directory:
        cwd = Path(directory)
        empty = cwd / "empty-wheelhouse"
        empty.mkdir()
        empty_index = dict(env, PIP_CONFIG_FILE=os.devnull, PIP_NO_INDEX="1",
                           PIP_FIND_LINKS=empty.as_uri(), PIP_NO_CACHE_DIR="1")
        source = dict(empty_index, PIP_FIND_LINKS=" ".join(path.as_uri() for path in wheels)) if wheels else env
        port = ("--port", str(free_port()))
        first_log = evidence / "first-launch.log"
        with launched(project, cwd, first_log, source, args=port) as process:
            smoke(ready(process, first_log))
        assert "Creating the project Python environment..." in first_log.read_text()
        assert "Installing the pinned web analytics dependencies..." in first_log.read_text()
        assert venv.is_dir() and not (project / ".env").exists()
        databases = list((project / "data").glob("*.sqlite3"))
        assert len(databases) == 1
        modified = databases[0].stat().st_mtime_ns

        offline_log = evidence / "offline-relaunch.log"
        with launched(project, cwd, offline_log, empty_index, args=port) as process:
            smoke(ready(process, offline_log))
        assert "Installing the pinned" not in offline_log.read_text()
        assert databases[0].stat().st_mtime_ns == modified

        flask = next(venv.glob("**/site-packages/flask/__init__.py"))
        flask.rename(flask.with_name("__init__.py.first-launch-test"))
        blocked_log = evidence / "unavailable-wheels.log"
        with launched(project, cwd, blocked_log, empty_index, args=port) as process:
            assert process.wait(timeout=120) == 1
        blocked = blocked_log.read_text(encoding="utf-8", errors="replace")
        assert "Web analytics setup failed" in blocked and "README.md" in blocked

        repair_log = evidence / "repair-launch.log"
        with launched(project, cwd, repair_log, source, args=port) as process:
            smoke(ready(process, repair_log))
        assert flask.is_file()
        assert "Installing the pinned" in repair_log.read_text()
        assert databases[0].stat().st_mtime_ns == modified
    print("Public launcher passed clean first launch, offline restart, missing-wheel failure and repair.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--wheel-dir", type=Path, action="append", default=[])
    arguments = parser.parse_args()
    verify(arguments.project.resolve(), arguments.evidence.resolve(), [path.resolve() for path in arguments.wheel_dir])
