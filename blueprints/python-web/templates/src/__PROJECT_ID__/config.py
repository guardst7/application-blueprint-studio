"""Generated project metadata and validated local server settings."""

from dataclasses import dataclass
from ipaddress import ip_address
import os
from pathlib import Path

NAME = {{ project.name | py_literal }}
IDENTIFIER = {{ project.identifier | py_literal }}
SLUG = {{ project.slug | py_literal }}
VERSION = {{ project.version | py_literal }}
DESCRIPTION = {{ project.description | py_literal }}
AUTHOR = {{ project.author | py_literal }}
LICENSE = {{ project.license | py_literal }}
DATABASE_NAME = {{ options.database_name | py_literal }}
DEFAULT_PORT = {{ options.default_port | py_literal }}
ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    """Local data and HTTP settings shared by the Flask factory and Waitress."""

    data_dir: Path
    host: str
    port: int
    trusted_hosts: tuple[str, ...]
    secure_cookie: bool

    @classmethod
    def load(cls, *, data_dir: Path | None = None, host: str | None = None, port: int | None = None,
             allow_network: bool = False) -> "Settings":
        """Read defaults, environment, and explicit overrides. Raise ValueError for unsafe settings."""
        address = ip_address(host or os.environ.get("WEB_HOST", "127.0.0.1"))
        port = int(os.environ.get("WEB_PORT", DEFAULT_PORT)) if port is None else port
        if not 1024 <= port <= 65535:
            raise ValueError("Choose a port from 1024 through 65535.")
        trusted = tuple(value.strip() for value in os.environ.get("WEB_TRUSTED_HOSTS", "").split(",") if value.strip())
        if not address.is_loopback and (not allow_network or not trusted):
            raise ValueError("Network binding requires --allow-network and explicit WEB_TRUSTED_HOSTS.")
        if any(value.startswith(".") or "*" in value for value in trusted):
            raise ValueError("Use exact host names or IP addresses in WEB_TRUSTED_HOSTS.")
        if address.is_loopback:
            local_host = f"[{address}]" if address.version == 6 else str(address)
            trusted = tuple(dict.fromkeys((local_host, "localhost", *trusted)))
        secure = os.environ.get("WEB_SECURE_COOKIE", "0")
        if secure not in {"0", "1"}:
            raise ValueError("WEB_SECURE_COOKIE must be 0 or 1.")
        location = data_dir if data_dir is not None else Path(os.environ.get("WEB_DATA_DIR", "data"))
        return cls((ROOT / location).resolve(), str(address), port, trusted, secure == "1")

    @property
    def database(self) -> Path:
        """Return the application SQLite path under the configured data directory."""
        return self.data_dir / f"{DATABASE_NAME}.sqlite3"

    @property
    def url(self) -> str:
        """Return a browser URL for the configured listener."""
        host = self.host
        if ip_address(host).is_unspecified:
            host = "127.0.0.1" if ":" not in host else "::1"
        authority = f"[{host}]" if ":" in host else host
        return f"http://{authority}:{self.port}/"
