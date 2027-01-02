"""Shared use cases used by the graphical and headless entry points."""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile

from . import __version__
from .contracts import POLICY, resolve_setup, setup_contract
from .domain import StudioError, canonical
from .filesystem import SOURCE_DATABASE_DIRECTORY, checked_path, data_directory, write_new
from .generation import Generator
from .library import BlueprintRepository, check_library
from .metadata import MetadataRepository
from .packages import export_package, load_package
from .palettes import PaletteLibrary
from .processes import platform_id, tool_path
from .repositories import ApplicationRepository, Database
from .studio_colors import studio_palette_issue
from .verification import Verification, authorization


class Studio:
    """Configure independent repositories and expose shared release-one use cases."""

    def __init__(self, data: Path | None = None) -> None:
        self.data = data_directory(data)
        self.databases = {"application": Database(self.data, "application"),
                          "blueprints": Database(self.data, "blueprints", check_library)}
        self.application = ApplicationRepository(self.databases["application"])
        self.library = BlueprintRepository(self.databases["blueprints"])
        self.metadata = MetadataRepository(self.databases["blueprints"])
        self.palettes = PaletteLibrary(self.databases["blueprints"])
        self.generation = Generator(self.application, self.library, self.palettes)
        self.verification = Verification(self.application, self.library)

    def startup(self) -> dict:
        """Initialize only a positively identified new data directory and validate both stores.

        A small state file distinguishes an interrupted first initialization from an
        established installation. Existing contents are always validated before they
        are reused; a completed installation with a missing database fails closed.
        """
        marker = self.data / ".abs-install-state.json"
        checked_path(self.data, missing=True)
        exists = self.data.exists()
        if not exists:
            self.data.mkdir(mode=0o700, parents=True)
            fresh = True
        else:
            if not self.data.is_dir():
                raise StudioError(5, "data-directory", "The application data location is not a directory.")
            fresh = not any(self.data.iterdir())

        state = None
        if marker.exists():
            checked_path(marker)
            try:
                value = json.loads(marker.read_text(encoding="utf-8"))
                if value.get("format") != 1 or value.get("state") not in {"initializing", "ready"}:
                    raise ValueError("invalid install state")
                state = value["state"]
            except (OSError, ValueError, AttributeError, json.JSONDecodeError) as exc:
                raise StudioError(5, "startup-state", "Startup state is unreadable. Preserve this data directory and use recovery.") from exc
        elif fresh:
            write_new(marker, b'{"format":1,"state":"initializing"}\n')
            state = "initializing"
        elif self.data == SOURCE_DATABASE_DIRECTORY and all(db.path.is_file() for db in self.databases.values()):
            for database in self.databases.values():
                database.migrate()
            write_new(marker, b'{"format":1,"state":"ready"}\n')
            return {"initialized": False, "databases": list(self.databases)}
        else:
            raise StudioError(5, "startup-ambiguous", "This data directory has no startup record. Check both databases in Settings > Administration > Data Management.")

        if state == "ready":
            for database in self.databases.values():
                if not database.path.exists():
                    raise StudioError(5, "database-missing", f"{database.name}.db is missing from an established data directory. Restore it from a verified backup.")
                database.migrate()
            return {"initialized": False, "databases": [db.name for db in self.databases.values()]}

        # The initializing marker is written before either database. Retry only this
        # known incomplete setup, validating every surviving database before work.
        for database in self.databases.values():
            if database.path.exists():
                database.migrate()
            else:
                database.initialize()
        fd, filename = tempfile.mkstemp(prefix=".abs-install-state-", dir=self.data)
        temporary = Path(filename)
        try:
            with os.fdopen(fd, "wb") as output:
                output.write(b'{"format":1,"state":"ready"}\n')
                output.flush()
                os.fsync(output.fileno())
            os.replace(temporary, marker)
        finally:
            temporary.unlink(missing_ok=True)
        return {"initialized": True, "databases": [db.name for db in self.databases.values()]}

    def doctor(self) -> dict:
        """Report runtime capabilities and individual database health without writes."""
        result = {"version": __version__, "python": sys.version.split()[0], "sqlite": sqlite3.sqlite_version,
                  "tk_available": all(importlib.util.find_spec(name) is not None for name in ("tkinter", "_tkinter")),
                  "data_directory": str(self.data), "platform": platform_id(), "databases": {}, "tools": {}}
        for name, database in self.databases.items():
            try:
                result["databases"][name] = {**database.check(full=False), "status": "available"}
            except (StudioError, OSError) as exc:
                result["databases"][name] = {"status": "recovery", "code": getattr(exc, "reason", "local-io"),
                                             "message": str(exc) if isinstance(exc, StudioError) else "Database path is inaccessible."}
        for name in ("python", "git"):
            try:
                result["tools"][name] = str(tool_path(name))
            except StudioError:
                result["tools"][name] = None
        return result

    def validate_package(self, source: Path) -> dict:
        """Preview a package's exact identity and checked contents without writing or executing."""
        return load_package(source).summary()

    def install(self, source: Path, expected_digest: str | None = None, *, metadata_resolution: str | None = None,
                expected_review: str | None = None) -> dict:
        """Load and install a package with optional pins for its contents and metadata comparison."""
        package = load_package(source)
        if expected_digest is not None and package.digest != expected_digest:
            raise StudioError(4, "package-changed", "Package changed after preflight. Review it again before import.")
        return self.library.install(package, metadata_resolution=metadata_resolution, expected_review=expected_review)

    def export(self, key: str, version: str, destination: Path, format: str) -> dict:
        """Create a detached export only after checking the installed snapshot."""
        _, package = self.library.snapshot(key, version)
        return export_package(package, destination, format)

    def lifecycle(self, action: str, key: str, version: str | None, *, confirm: bool,
                  operator: str | None = None) -> dict:
        """Require explicit authorization for a version lifecycle operation."""
        name = authorization(confirm, operator or self.get_operator(), identity=True)
        return self.library.lifecycle(action, key, version, name)

    def get_operator(self) -> str | None:
        """Return the explicitly configured owner identity, if available."""
        try:
            return self.application.settings().get("operator")
        except StudioError:
            return None

    def save_profile(self, name: str, setup: dict) -> dict:
        """Validate and save pinned non-secret metadata independently of project existence."""
        setup_contract(setup)
        version = self.library.describe(setup["blueprint_id"], setup.get("blueprint_version"), latest=True)
        resolved = resolve_setup(setup, version["manifest"], version["schema"], version["digest"])
        self.application.save_profile(name, resolved)
        return {"name": name.strip(), "setup": resolved}

    def export_profile(self, name: str, output: Path) -> dict:
        """Export one selected portable setup to a new file."""
        match = next((entry for entry in self.application.profiles() if entry["name"] == name), None)
        if match is None:
            raise StudioError(2, "profile-missing", "Profile does not exist.")
        write_new(output, canonical(match["setup"]) + b"\n")
        return {"name": name, "output": str(output.absolute())}

    def save_setting(self, key: str, value: object) -> dict:
        """Validate stored settings before they can affect any future operation."""
        if key == "theme" and isinstance(value, str) and value in {"system", "light", "dark"}:
            pass
        elif key == "studio_palette" and (value is None or isinstance(value, str)):
            if value is not None:
                palette = self.palettes.show(value)
                if issue := studio_palette_issue(palette["tokens"]):
                    raise StudioError(2, "studio-palette", f"This palette is incompatible with Studio ({issue}).")
        elif key == "repository_parent" and isinstance(value, str):
            path = checked_path(Path(value))
            if not path.is_dir():
                raise StudioError(2, "repository-parent", "Choose an existing directory.")
        elif key == "operator" and isinstance(value, str):
            value = authorization(True, value, identity=True)
        elif key == "tool_paths" and isinstance(value, dict) and all(isinstance(v, str) for v in value.values()):
            for name, executable in value.items():
                tool_path(name, executable)
        else:
            raise StudioError(2, "setting-value", "Setting key or value is unsupported.")
        self.application.save_setting(key, value)
        return {"key": key, "value": value}

    def appearance(self, *, include_choices: bool = False) -> tuple[dict, dict[str, dict]]:
        """Resolve the saved palette and optionally list compatible installed choices."""
        settings = self.application.settings()
        selected = settings.get("studio_palette")
        if not include_choices and not selected:
            return settings, {}
        try:
            rows = self.palettes.list()
        except StudioError:
            # The built-in appearance keeps Settings and database recovery usable.
            return settings, {}
        return settings, {row["palette_id"]: row["tokens"] for row in rows
                          if (include_choices or row["palette_id"] == selected) and not studio_palette_issue(row["tokens"])}

    def history(self, job: str | None = None, status: str | None = None) -> dict:
        """Read historic operations without requiring the original library snapshot."""
        if job is None:
            return {"jobs": self.application.jobs(status)}
        result = self.application.job(job)
        try:
            version = self.library.describe(result["blueprint_key"], result["blueprint_version"])
            available = version["digest"] == result["blueprint_digest"]
        except StudioError:
            available = False
        result["blueprint_available"] = available
        result["destination_available"] = Path(result["destination_path"]).is_dir()
        return result
