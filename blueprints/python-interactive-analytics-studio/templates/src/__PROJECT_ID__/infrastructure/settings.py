"""Project-specific storage and atomic, independently saved display preferences."""

from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile

PROJECT_ROOT = Path(__file__).resolve().parents[3]


def location(slug: str) -> Path:
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local")))
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local" / "share")))
    identity = sha256(str(PROJECT_ROOT).encode()).hexdigest()[:12]
    return base / f"{slug}-{identity}"


class Settings:
    def __init__(self, folder: Path):
        self.path = folder / "settings.json"
        self.values = {}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                self.values = data
        except (OSError, ValueError):
            pass

    def save(self, **changes):
        settings = self.values | changes
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode="w", dir=self.path.parent, encoding="utf-8",
                                         newline="\n", delete=False) as stream:
            staged = Path(stream.name)
            try:
                json.dump(settings, stream, indent=2)
                stream.flush()
                os.fsync(stream.fileno())
            except BaseException:
                stream.close()
                staged.unlink(missing_ok=True)
                raise
        try:
            staged.replace(self.path)
        finally:
            staged.unlink(missing_ok=True)
        self.values = settings
