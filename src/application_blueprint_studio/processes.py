"""Trusted tool resolution and bounded, cancellable native subprocess execution."""

from __future__ import annotations

from contextlib import contextmanager
import ctypes
from dataclasses import asdict, dataclass
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
from threading import Event, Thread
from time import monotonic
from collections.abc import Iterator

from .domain import StudioError
from .filesystem import checked_path

LOG_LIMIT = 16_384
ENV_ALLOW = {"SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "COMSPEC", "LANG", "LC_ALL", "LC_CTYPE",
             "DISPLAY", "XAUTHORITY", "WAYLAND_DISPLAY", "XDG_RUNTIME_DIR", "PATHEXT"}
SENSITIVE = re.compile(r"(?i)(?:[\w.-]*(?:secret|password|credential|api[_-]?key|token)[\w.-]*)")
REDACTION = re.compile(r"(?i)\b([\w.-]*(?:secret|password|credential|api[_-]?key|token)[\w.-]*)([\s\"']*[:=]\s*)[^\r\n]+")


def platform_id() -> str:
    """Return the contract name for the real host platform."""
    if sys.platform == "win32":
        return "windows"
    if sys.platform == "linux":
        return "linux"
    raise StudioError(3, "host-platform", "Release one supports Windows and Linux.")


def tool_path(executable: str, configured: str | None = None) -> Path:
    """Resolve an external local executable, never looking in the working directory."""
    if configured:
        candidate = Path(configured)
    elif executable.lower() == "python" and not getattr(sys, "frozen", False):
        candidate = Path(sys.executable).absolute()
        if candidate.name.lower() == "pythonw.exe":
            candidate = candidate.with_name("python.exe")
    else:
        found = next((candidate for part in os.get_exec_path() if Path(part).is_absolute()
                      and (candidate := shutil.which(str(Path(part) / executable)))), None)
        if found and Path(found).is_absolute():
            candidate = Path(found)
        else:
            raise StudioError(3, "tool-missing", f"Install or configure the reviewed executable '{executable}'.")
    if not candidate.is_absolute() or candidate.suffix.lower() in {".bat", ".cmd", ".ps1", ".sh"}:
        raise StudioError(3, "tool-path", f"Configure an absolute native executable for '{executable}'.")
    try:
        real = checked_path(candidate.resolve(strict=True))
    except (OSError, StudioError) as exc:
        raise StudioError(3, "tool-path", f"Configured executable is inaccessible for '{executable}'.") from exc
    if not real.is_file() or not os.access(real, os.X_OK):
        raise StudioError(3, "tool-path", f"Configured path is not executable for '{executable}'.")
    return candidate


def clean_environment(workspace: Path, executable: Path, *, git_identity: bool = False) -> dict[str, str]:
    """Construct a minimal child environment with disposable home and temp paths."""
    home = Path.home() if git_identity else workspace / "home"
    temp = workspace / "temp"
    home.mkdir(mode=0o700, exist_ok=True)
    temp.mkdir(mode=0o700, exist_ok=True)
    bindings = {key: value for key, value in os.environ.items() if key.upper() in ENV_ALLOW}
    if bindings.get("DISPLAY") and "XAUTHORITY" not in bindings:
        authority = Path.home() / ".Xauthority"
        if authority.is_file():
            bindings["XAUTHORITY"] = str(authority)
    known_system = [Path(os.environ.get("SystemRoot", "C:/Windows")) / "System32"] if os.name == "nt" else [Path("/usr/bin"), Path("/bin")]
    bindings.update(PATH=os.pathsep.join(map(str, [executable.parent, *known_system])),
                    HOME=str(home), USERPROFILE=str(home), APPDATA=str(home), LOCALAPPDATA=str(home),
                    XDG_DATA_HOME=str(home), XDG_CONFIG_HOME=str(home), XDG_CACHE_HOME=str(home),
                    TEMP=str(temp), TMP=str(temp), TMPDIR=str(temp), PYTHONDONTWRITEBYTECODE="1",
                    PYTHONIOENCODING="utf-8", PYTHONUTF8="1", PYTHONNOUSERSITE="1", GIT_CONFIG_NOSYSTEM="1",
                    GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0")
    if not git_identity:
        bindings["GIT_CONFIG_GLOBAL"] = os.devnull
    return bindings


def redact(text: str) -> str:
    """Redact credential-shaped output and values of known sensitive environment variables."""
    for key, value in os.environ.items():
        if SENSITIVE.search(key) and len(value) >= 6:
            text = text.replace(value, "[redacted]")
    text = REDACTION.sub(r"\1\2[redacted]", text)
    return "".join(char for char in text if char in "\r\n\t" or ord(char) >= 32 and char != "\x7f")


@contextmanager
def _child(argv: list[str], cwd: Path, env: dict[str, str]) -> Iterator[subprocess.Popen]:
    options = {"cwd": cwd, "env": env, "stdin": subprocess.DEVNULL, "stdout": subprocess.PIPE,
               "stderr": subprocess.STDOUT, "shell": False}
    if os.name == "nt":
        # Suspend the primary process until a kill-on-close job owns it. Children
        # cannot escape by racing the assignment between CreateProcess and resume.
        from ctypes import wintypes as wt

        class BasicLimits(ctypes.Structure):
            _fields_ = [("process_time", ctypes.c_int64), ("job_time", ctypes.c_int64),
                        ("flags", wt.DWORD), ("minimum_working_set", ctypes.c_size_t),
                        ("maximum_working_set", ctypes.c_size_t), ("active", wt.DWORD),
                        ("affinity", ctypes.c_size_t), ("priority", wt.DWORD), ("scheduling", wt.DWORD)]

        class ExtendedLimits(ctypes.Structure):
            _fields_ = [("basic", BasicLimits), ("io", ctypes.c_uint64 * 6),
                        ("process_memory", ctypes.c_size_t), ("job_memory", ctypes.c_size_t),
                        ("peak_process", ctypes.c_size_t), ("peak_job", ctypes.c_size_t)]

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.CreateJobObjectW.restype = wt.HANDLE
        job = kernel.CreateJobObjectW(None, None)
        if not job:
            raise ctypes.WinError(ctypes.get_last_error())
        handle = wt.HANDLE(job)
        limits = ExtendedLimits()
        limits.basic.flags = 0x2000
        process = None
        try:
            if not kernel.SetInformationJobObject(handle, 9, ctypes.byref(limits), ctypes.sizeof(limits)):
                raise ctypes.WinError(ctypes.get_last_error())
            process = subprocess.Popen(argv, creationflags=0x00000004 | subprocess.CREATE_NO_WINDOW, **options)
            native = wt.HANDLE(int(process._handle))
            if not kernel.AssignProcessToJobObject(handle, native):
                raise ctypes.WinError(ctypes.get_last_error())
            # CPython closes CreateProcess' initial thread handle. Resume the
            # process using its retained handle once job assignment succeeds.
            resume = ctypes.WinDLL("ntdll").NtResumeProcess
            if resume(native) != 0:
                raise OSError("Could not resume the process assigned to the Windows job.")
            yield process
        finally:
            kernel.CloseHandle(handle)
            if process is not None and process.poll() is None:
                process.kill()
                process.wait(timeout=5)
    else:
        process = subprocess.Popen(argv, start_new_session=True, **options)
        try:
            yield process
        finally:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait(timeout=5)


@dataclass(frozen=True, slots=True)
class ProcessResult:
    """Bounded evidence for one argv executed on the local host."""

    status: str
    exit_code: int | None
    duration_ms: int
    output: str
    truncated: bool

    def as_dict(self) -> dict:
        """Return a JSON-compatible result."""
        return asdict(self)


def run(argv: list[str], cwd: Path, env: dict[str, str], *, seconds: int, cancel: Event) -> ProcessResult:
    """Run an already authorized argv and bound elapsed time and captured output."""
    if cancel.is_set():
        return ProcessResult("cancelled", None, 0, "", False)
    start = monotonic()
    buffer = bytearray()
    truncated = False
    reader = None
    process = None
    status = "blocked"
    code = None

    def drain():
        nonlocal truncated
        try:
            with process.stdout as stream:
                while chunk := stream.read1(4096):
                    room = LOG_LIMIT - len(buffer)
                    buffer.extend(chunk[:room])
                    truncated |= len(chunk) > room
        except OSError:
            truncated = True

    try:
        with _child(argv, cwd, env) as process:
            reader = Thread(target=drain, name="abs-process-output", daemon=True)
            reader.start()
            while process.poll() is None:
                remaining = seconds - (monotonic() - start)
                if remaining <= 0:
                    status = "timeout"
                    break
                if cancel.wait(min(remaining, 0.05)):
                    status = "cancelled"
                    break
            else:
                code = process.returncode
                status = "passed" if code == 0 else "failed"
    except (OSError, subprocess.SubprocessError):
        status = "blocked"
        buffer.extend(b"Could not start or contain the reviewed executable.")
    if reader is not None:
        reader.join(timeout=2)
        truncated |= reader.is_alive()
    return ProcessResult(status, code, round((monotonic() - start) * 1000),
                         redact(buffer.decode("utf-8", errors="replace"))[:LOG_LIMIT], truncated)
