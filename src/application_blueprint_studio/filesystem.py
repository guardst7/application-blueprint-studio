"""Portable names, local storage, maintenance locks and atomic publication."""

from __future__ import annotations

from contextlib import contextmanager
import ctypes
import errno
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
import unicodedata
from collections.abc import Iterator

from .domain import StudioError

SOURCE_ROOT = Path(__file__).resolve().parents[2] if not getattr(sys, "frozen", False) else None
SOURCE_DATABASE_DIRECTORY = SOURCE_ROOT / "db" if SOURCE_ROOT else None
DEVICE = re.compile(r"(?:CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|(?:COM|LPT)[0-9¹²³])\Z", re.I)
EXCLUDED = {".git", ".hg", ".svn", ".venv", "venv", "node_modules", "__pycache__",
            ".pytest_cache", ".mypy_cache", ".ssh", ".aws", "credentials.json",
            "id_rsa", "id_ed25519", "desktop.ini", "thumbs.db"}
EXCLUDED_SUFFIX = (".exe", ".dll", ".so", ".dylib", ".pyc", ".pyo", ".pyd", ".sqlite",
                   ".sqlite3", ".db", ".db-wal", ".db-shm", ".pem", ".pfx", ".key")


def portable(path: str) -> str:
    """Check a portable NFC relative path and return its casefold key."""
    if not path or len(path.encode("utf-8")) > 1024 or path != unicodedata.normalize("NFC", path):
        raise StudioError(2, "unsafe-path", "Use a nonempty NFC path of at most 1,024 UTF-8 bytes.")
    for part in path.split("/"):
        lower = part.casefold()
        if (not part or part in (".", "..") or part[-1:] in (".", " ")
                or len(part.encode("utf-8")) > 255
                or any(c in '\\:<>|?*"' or unicodedata.category(c) in {"Cc", "Cf", "Cs"} for c in part)
                or DEVICE.fullmatch(part.split(".", 1)[0].rstrip(" "))
                or lower in EXCLUDED or lower.startswith(".env") or lower.endswith(EXCLUDED_SUFFIX)):
            raise StudioError(2, "unsafe-path", "Path contains an unsafe, reserved or excluded component.")
    return path.casefold()


def unsafe_stat(info: os.stat_result) -> bool:
    """Detect links and Windows reparse points without following them."""
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_file_attributes", 0) & 0x400)


def checked_path(path: Path, *, missing: bool = False) -> Path:
    """Validate an absolute local path and its existing ancestry without resolving links."""
    if not path.is_absolute() or ".." in path.parts or (os.name == "nt" and path.drive.startswith("\\\\")):
        raise StudioError(2, "local-path", "Specify an absolute local path without parent traversal.")
    if os.name == "nt" and ctypes.windll.kernel32.GetDriveTypeW(str(path.anchor)) != 3:
        raise StudioError(2, "local-path", "Use a fixed local Windows drive.")
    for ancestor in [*reversed(path.parents), path]:
        try:
            info = ancestor.lstat()
        except FileNotFoundError:
            if missing:
                continue
            raise StudioError(2, "missing-path", f"Path does not exist: {path}.") from None
        if unsafe_stat(info):
            raise StudioError(2, "linked-path", f"Choose a path without links or reparse points: {ancestor}.")
        if ancestor != path and not stat.S_ISDIR(info.st_mode):
            raise StudioError(2, "invalid-parent", f"Expected a directory: {ancestor}.")
    if sys.platform == "linux":
        mount = None
        for line in Path("/proc/self/mountinfo").read_text(encoding="utf-8").splitlines():
            left, right = line.split(" - ", 1)
            location = Path(re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), left.split()[4]))
            if path.is_relative_to(location) and (mount is None or len(location.parts) >= mount[0]):
                mount = (len(location.parts), right.split()[0])
        if mount and (mount[1] in {"nfs", "nfs4", "cifs", "smb3", "9p", "ceph", "afs", "glusterfs"}
                      or mount[1].startswith("fuse.")):
            raise StudioError(2, "local-path", "Choose storage on a supported local filesystem.")
    return path


def data_directory(override: Path | None = None) -> Path:
    """Resolve the data directory and protect the checkout's database support folders."""
    if override is not None:
        result = override.absolute()
    elif os.name == "nt":
        result = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "ApplicationBlueprintStudio"
    else:
        xdg = Path(os.environ.get("XDG_DATA_HOME", ""))
        result = (xdg if xdg.is_absolute() else Path.home() / ".local" / "share") / "application-blueprint-studio"
    checked_path(result, missing=True)
    if SOURCE_DATABASE_DIRECTORY in result.parents:
        raise StudioError(2, "seed-path", "Select the checkout's db directory or a separate runtime directory.")
    return result


def no_replace(source: Path, destination: Path) -> None:
    """Publish on one filesystem with the native no-replace rename or fail closed."""
    try:
        if os.name == "nt":
            os.rename(source, destination)
        elif sys.platform == "linux":
            library = ctypes.CDLL(None, use_errno=True)
            try:
                rename = library.renameat2
            except AttributeError as exc:
                raise StudioError(3, "exclusive-rename", "renameat2 is unavailable on this host.") from exc
            rename.argtypes = (ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint)
            rename.restype = ctypes.c_int
            if rename(-100, os.fsencode(source), -100, os.fsencode(destination), 1):
                error = ctypes.get_errno()
                if error in (errno.ENOSYS, errno.EOPNOTSUPP, errno.EINVAL, errno.EXDEV):
                    raise StudioError(3, "exclusive-rename", "The filesystem does not support exclusive publication.")
                raise OSError(error, os.strerror(error), destination)
        else:
            raise StudioError(3, "exclusive-rename", "Exclusive publication requires Windows or Linux.")
    except FileExistsError as exc:
        raise StudioError(4, "destination-exists", f"Choose a new destination: {destination}.") from exc


def write_new(destination: Path, content: bytes) -> None:
    """Write and flush a complete file before publishing to an unoccupied path."""
    destination = checked_path(destination.absolute(), missing=True)
    checked_path(destination.parent)
    with tempfile.NamedTemporaryFile(dir=destination.parent, prefix=".abs-write-", delete=False) as output:
        temporary = Path(output.name)
        try:
            output.write(content)
            output.flush()
            os.fsync(output.fileno())
            output.close()
            no_replace(temporary, destination)
        finally:
            output.close()
            temporary.unlink(missing_ok=True)


@contextmanager
def file_lock(path: Path, *, exclusive: bool, create: bool = True) -> Iterator[None]:
    """Hold a nonblocking shared or exclusive cross-process byte-range lock."""
    flags = (os.O_CREAT | os.O_RDWR) if create else os.O_RDONLY
    flags |= getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
    if path.is_symlink() or (path.exists() and unsafe_stat(path.lstat())):
        raise StudioError(5, "lock-path", "The maintenance lock must be a regular local file.")
    try:
        fd = os.open(path, flags, 0o600)
    except FileNotFoundError:
        if create:
            raise
        raise StudioError(3, "database-lock-missing", "Initialize or migrate the database directory first.") from None
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise StudioError(5, "lock-path", "The maintenance lock must be a regular local file.")
        if os.name == "nt":
            import msvcrt
            from ctypes import wintypes as wt

            class Overlapped(ctypes.Structure):
                _fields_ = [("internal", ctypes.c_size_t), ("internal_high", ctypes.c_size_t),
                            ("offset", wt.DWORD), ("offset_high", wt.DWORD), ("event", wt.HANDLE)]

            handle = wt.HANDLE(msvcrt.get_osfhandle(fd))
            data = Overlapped()
            kernel = ctypes.WinDLL("kernel32", use_last_error=True)
            if not kernel.LockFileEx(handle, 1 | (2 if exclusive else 0), 0, 1, 0, ctypes.byref(data)):
                error = ctypes.get_last_error()
                if error in (32, 33):
                    raise StudioError(4, "maintenance-busy", "Close other database operations and retry.")
                raise ctypes.WinError(error)
        else:
            import fcntl

            try:
                fcntl.flock(fd, fcntl.LOCK_NB | (fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH))
            except BlockingIOError as exc:
                raise StudioError(4, "maintenance-busy", "Close other database operations and retry.") from exc
        yield
    finally:
        os.close(fd)
