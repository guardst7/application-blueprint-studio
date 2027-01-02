"""Validate individual palette packages and manage snapshots in blueprints.db."""

from __future__ import annotations

import json
from pathlib import Path
import re
import sqlite3

from .domain import StudioError, canonical, digest, strict_json, utc_now
from .filesystem import checked_path, portable
from .packages import Entry, directory_entries
from .repositories import Database

PALETTE_ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")
ROLE = re.compile(r"[a-zA-Z][a-zA-Z0-9_-]{0,79}\Z")
HEX = re.compile(r"#[a-fA-F0-9]{6}\Z")
PREVIEW_IMAGES = {".png", ".gif", ".ppm", ".pgm", ".jpg", ".jpeg", ".webp", ".avif"}
PREVIEW_TEXT = {".md", ".txt", ".rst"}


def _entries(entries: list[Entry]) -> tuple[dict, str]:
    """Validate the token file and complete portable inventory by exact content."""
    indexed = {}
    for entry in entries:
        key = portable(entry.path)
        if key in indexed:
            raise StudioError(2, "palette-path", "Palette entry paths must be unique ignoring case.")
        indexed[key] = entry
    token_entry = indexed.get("tokens.json")
    if not token_entry or token_entry.path != "tokens.json" or token_entry.content is None:
        raise StudioError(2, "palette-tokens", "Select an individual palette directory containing tokens.json.")
    tokens = strict_json(token_entry.content, source="tokens.json", maximum=65_536)
    if not isinstance(tokens, dict) or not isinstance(tokens.get("name"), str) or not tokens["name"].strip():
        raise StudioError(2, "palette-name", "Provide a nonempty palette name in tokens.json.")
    for key in ("variant", "colorSpace"):
        if key in tokens and (not isinstance(tokens[key], str) or not tokens[key].strip()):
            raise StudioError(2, "palette-metadata", f"Palette {key} must be a nonempty string.")
    colors = tokens.get("colors")
    if not isinstance(colors, dict) or not colors:
        raise StudioError(2, "palette-colors", "Provide a nonempty colors object in tokens.json.")
    for role, color in colors.items():
        if not ROLE.fullmatch(role) or not isinstance(color, str) or not HEX.fullmatch(color):
            raise StudioError(2, "palette-color", f"Invalid palette role or six-digit hex color for {role[:80]!r}.")
    inventory = [entry.inventory() for entry in sorted(entries, key=lambda entry: entry.path)]
    return tokens, digest(canonical(inventory))


def _read(source: Path) -> tuple[list[Entry], dict, str]:
    try:
        source = checked_path(source.absolute())
        if not source.is_dir():
            raise StudioError(2, "palette-source", "Select an individual palette directory.")
        entries = directory_entries(source)
    except OSError as exc:
        raise StudioError(2, "palette-source", f"Unable to read palette directory {source}.") from exc
    tokens, checksum = _entries(entries)
    return entries, tokens, checksum


def _luminance(color: str) -> float:
    rgb = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4 for channel in rgb]
    return sum(channel * weight for channel, weight in zip(linear, (0.2126, 0.7152, 0.0722)))


def contrast_ratio(first: str, second: str) -> float:
    """Return the WCAG contrast ratio for two six-digit sRGB colors."""
    low, high = sorted((_luminance(first), _luminance(second)))
    return (high + 0.05) / (low + 0.05)


def incompatibility(capability: dict, tokens: dict) -> str | None:
    """Explain the first color-space, required-role, or text-contrast mismatch."""
    if tokens.get("colorSpace", "sRGB").casefold() != "srgb":
        return "requires sRGB colors"
    colors = tokens["colors"]
    if missing := sorted(set(capability["required_roles"]) - colors.keys()):
        return f"missing roles: {', '.join(missing)}"
    for first, second in capability.get("contrast_pairs", []):
        if contrast_ratio(colors[first], colors[second]) < 4.5:
            return f"{first} and {second} need a contrast ratio of at least 4.5:1"
    return None


def _record(row: sqlite3.Row) -> dict:
    result = dict(row)
    result["tokens"] = json.loads(result.pop("tokens_json"))
    return result


class PaletteLibrary:
    """Shared import, inspection and atomic replacement service for GUI and CLI."""

    def __init__(self, database: Database) -> None:
        self.database = database

    @staticmethod
    def _get(connection: sqlite3.Connection, palette_id: str) -> dict:
        row = connection.execute("SELECT * FROM color_palettes WHERE palette_id=?", (palette_id,)).fetchone()
        if row is None:
            raise StudioError(2, "palette-unavailable", f"Palette {palette_id!r} is not installed.")
        return _record(row)

    def save(self, source: Path, palette_id: str | None = None) -> dict:
        """Import a new folder ID or replace an existing ID and all assets in one transaction."""
        replacing = palette_id is not None
        palette_id = source.name if palette_id is None else palette_id
        if len(palette_id) > 63 or not PALETTE_ID.fullmatch(palette_id):
            raise StudioError(2, "palette-id", "Use a lowercase hyphenated palette folder name of at most 63 characters.")
        entries, tokens, checksum = _read(source)
        with self.database.connect(write=True) as connection:
            duplicate = connection.execute(
                "SELECT palette_id FROM color_palettes WHERE package_sha256=? OR (palette_id=? AND ?=0)",
                (checksum, palette_id, replacing),
            ).fetchone()
            if duplicate:
                raise StudioError(4, "palette-duplicate", f"Palette already imported as {duplicate['palette_id']!r}.")
            now = utc_now()
            raw = canonical(tokens).decode("utf-8")
            if replacing:
                self._get(connection, palette_id)
                connection.execute("UPDATE color_palettes SET tokens_json=?, package_sha256=?, updated_at=? WHERE palette_id=?",
                                   (raw, checksum, now, palette_id))
                connection.execute("DELETE FROM color_palette_entries WHERE palette_id=?", (palette_id,))
            else:
                connection.execute("INSERT INTO color_palettes VALUES (?, ?, ?, ?, ?)", (palette_id, raw, checksum, now, now))
            connection.executemany("INSERT INTO color_palette_entries VALUES (?, ?, ?, ?, ?)",
                                   ((palette_id, e.path, portable(e.path), e.content, e.mode) for e in entries))
            return self._get(connection, palette_id)

    def list(self, query: str = "") -> list[dict]:
        """List searchable metadata and roles without retrieving asset bytes."""
        words = query.casefold().split()
        with self.database.connect() as connection:
            rows = [_record(row) for row in connection.execute("SELECT * FROM color_palettes ORDER BY palette_id")]
        return [row for row in rows if all(word in (row["palette_id"] + " " + json.dumps(
            row["tokens"], ensure_ascii=False)).casefold() for word in words)]

    def show(self, palette_id: str) -> dict:
        """Return complete token metadata and the stored asset inventory."""
        with self.database.connect() as connection:
            result = self._get(connection, palette_id)
            result["entries"] = [dict(row) for row in connection.execute(
                """SELECT path, content IS NULL AS directory, coalesce(length(content), 0) AS size
                   FROM color_palette_entries WHERE palette_id=? ORDER BY path""", (palette_id,))]
            return result

    def asset(self, palette_id: str, path: str) -> bytes:
        """Read the exact bytes of a named palette asset."""
        with self.database.connect() as connection:
            self._get(connection, palette_id)
            row = connection.execute("SELECT content FROM color_palette_entries WHERE palette_id=? AND path=?",
                                     (palette_id, path)).fetchone()
            if row is None or row["content"] is None:
                raise StudioError(2, "palette-asset", f"Palette asset {path!r} is unavailable.")
            return row["content"]

    def remove(self, palette_id: str) -> dict:
        """Remove an installed palette and its assets with one write transaction."""
        with self.database.connect(write=True) as connection:
            self._get(connection, palette_id)
            connection.execute("DELETE FROM color_palettes WHERE palette_id=?", (palette_id,))
        return {"palette_id": palette_id}

    def resolve(self, capability: dict | None, ids: list[str], default: str | None) -> dict:
        """Resolve one read snapshot for a generation plan, including package identities."""
        if not capability and (ids or default):
            raise StudioError(2, "palette-unsupported", "This blueprint version does not support imported palettes.")
        if default is not None and default not in ids:
            raise StudioError(2, "palette-default", "The default palette must be one of the selected palettes.")
        if len(ids) > 1 and default is None:
            raise StudioError(2, "palette-default", "Choose a default when selecting multiple palettes.")
        result = {"default": default or (ids[0] if ids else None), "palettes": []}
        if ids:
            with self.database.connect() as connection:
                for palette_id in ids:
                    row = self._get(connection, palette_id)
                    if detail := incompatibility(capability, row["tokens"]):
                        raise StudioError(2, "palette-incompatible", f"Palette {palette_id!r} is incompatible ({detail}).")
                    result["palettes"].append({"id": palette_id, "digest": row["package_sha256"], "tokens": row["tokens"]})
        return result


def check_palettes(connection: sqlite3.Connection) -> None:
    """Verify stored token bytes and package digests during full database checks."""
    if connection.execute("PRAGMA user_version").fetchone()[0] < 4:
        return
    for row in connection.execute("SELECT * FROM color_palettes"):
        entries = []
        try:
            for item in connection.execute(
                "SELECT path,content,portable_mode,path_key FROM color_palette_entries WHERE palette_id=?",
                (row["palette_id"],),
            ):
                if portable(item["path"]) != item["path_key"]:
                    raise ValueError("path mismatch")
                entries.append(Entry(*item[:3]))
            tokens, checksum = _entries(entries)
            if checksum != row["package_sha256"] or canonical(tokens).decode("utf-8") != row["tokens_json"]:
                raise ValueError("digest or metadata mismatch")
        except (StudioError, ValueError) as exc:
            raise StudioError(5, "palette-integrity", f"Stored palette {row['palette_id']!r} failed integrity checks.") from exc
