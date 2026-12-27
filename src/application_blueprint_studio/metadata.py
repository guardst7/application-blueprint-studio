"""Editable blueprint discovery metadata backed by the library database."""

from __future__ import annotations

import sqlite3

from .domain import StudioError
from .repositories import Database

TEXT_FIELDS = {"name", "description", "generation_instructions", "prerequisites"}
CATALOGS = {
    "category": ("metadata_categories", "category_id", None),
    "technology": ("metadata_technologies", "technology_id", "blueprint_metadata_technologies"),
    "platform": ("metadata_platforms", "platform_id", "blueprint_metadata_platforms"),
    "keyword": ("metadata_keywords", "keyword_id", "blueprint_metadata_keywords"),
}


class MetadataRepository:
    """Read and edit metadata without changing immutable blueprint versions."""

    def __init__(self, database: Database) -> None:
        self.database = database

    @staticmethod
    def _require_blueprint(connection: sqlite3.Connection, key: str) -> None:
        if not connection.execute("SELECT 1 FROM blueprints WHERE blueprint_key=?", (key,)).fetchone():
            raise StudioError(3, "blueprint-unavailable", "The blueprint identifier is not installed.")

    @staticmethod
    def _read(connection: sqlite3.Connection, key: str) -> dict:
        row = connection.execute("""SELECT m.blueprint_key AS blueprint_id,m.name,m.description,c.name AS category,
            m.generation_instructions,m.prerequisites FROM blueprint_metadata m
            LEFT JOIN metadata_categories c USING(category_id) WHERE m.blueprint_key=?""", (key,)).fetchone()
        if row is None:
            raise StudioError(3, "metadata-unavailable", "Metadata is not available for this blueprint.")
        result = dict(row)
        for field, kind in (("technologies", "technology"), ("platforms", "platform"), ("keywords", "keyword")):
            table, id_column, relation = CATALOGS[kind]
            result[field] = [item[0] for item in connection.execute(
                f"SELECT c.name FROM {relation} a JOIN {table} c USING({id_column}) "
                "WHERE a.blueprint_key=? ORDER BY c.name COLLATE NOCASE", (key,))]
        return result

    def get(self, key: str) -> dict:
        with self.database.connect() as connection:
            self._require_blueprint(connection, key)
            return self._read(connection, key)

    def list(self) -> list[dict]:
        with self.database.connect() as connection:
            return [self._read(connection, row[0]) for row in connection.execute(
                "SELECT blueprint_key FROM blueprints ORDER BY blueprint_key")]

    def update(self, key: str, values: dict) -> dict:
        """Replace supplied metadata fields; omitted fields retain their values."""
        allowed = TEXT_FIELDS | {"category", "technologies", "platforms", "keywords"}
        if not isinstance(values, dict) or set(values) - allowed:
            raise StudioError(2, "metadata-fields", "Use supported metadata fields only.")
        with self.database.connect(write=True) as connection:
            self._require_blueprint(connection, key)
            connection.execute("INSERT INTO blueprint_metadata(blueprint_key,name) VALUES (?,?) ON CONFLICT DO NOTHING", (key, key))
            for field in TEXT_FIELDS & values.keys():
                if not isinstance(values[field], str):
                    raise StudioError(2, "metadata-text", f"{field} must be text.")
                connection.execute(f"UPDATE blueprint_metadata SET {field}=? WHERE blueprint_key=?", (values[field], key))
            if "category" in values:
                category = values["category"]
                category_id = None
                if category:
                    row = connection.execute("SELECT category_id FROM metadata_categories WHERE name=?", (category.strip(),)).fetchone()
                    if not row:
                        raise StudioError(2, "metadata-category", "Choose an existing category or maintain the category catalog first.")
                    category_id = row[0]
                connection.execute("UPDATE blueprint_metadata SET category_id=? WHERE blueprint_key=?", (category_id, key))
            for field, kind in (("technologies", "technology"), ("platforms", "platform"), ("keywords", "keyword")):
                if field not in values:
                    continue
                table, id_column, relation = CATALOGS[kind]
                names = values[field]
                if not isinstance(names, list) or any(not isinstance(name, str) for name in names):
                    raise StudioError(2, "metadata-association", f"{field} must be a list of catalog names.")
                connection.execute(f"DELETE FROM {relation} WHERE blueprint_key=?", (key,))
                for name in dict.fromkeys(names):
                    if kind == "keyword":
                        label = name.strip()
                        if not label:
                            raise StudioError(2, "metadata-keywords", "Keywords must be nonempty text values.")
                        connection.execute(f"INSERT INTO {table}(name) VALUES (?) ON CONFLICT(name) DO NOTHING", (label,))
                    row = connection.execute(f"SELECT {id_column} FROM {table} WHERE name=?", (name.strip(),)).fetchone()
                    if not row:
                        raise StudioError(2, "metadata-catalog-value", f"Unknown {field[:-1]} value: {name}.")
                    connection.execute(f"INSERT INTO {relation} VALUES (?,?)", (key, row[0]))
            return self._read(connection, key)

    def remove(self, key: str, fields: list[str]) -> dict:
        """Clear selected text fields or associations while retaining the blueprint."""
        values = {}
        for field in fields:
            if field in TEXT_FIELDS:
                values[field] = ""
            elif field == "category":
                values[field] = None
            elif field in {"technologies", "platforms", "keywords"}:
                values[field] = []
            else:
                raise StudioError(2, "metadata-field", f"Unsupported metadata field: {field}.")
        return self.update(key, values)

    def associate(self, key: str, kind: str, name: str, *, add: bool = True) -> dict:
        """Add or remove one technology, platform, or keyword assignment."""
        if kind not in {"technology", "platform", "keyword"} or not isinstance(name, str) or not name.strip():
            raise StudioError(2, "metadata-association", "Choose a technology, platform, or keyword catalog value.")
        table, id_column, relation = CATALOGS[kind]
        label = name.strip()
        with self.database.connect(write=True) as connection:
            self._require_blueprint(connection, key)
            if not connection.execute("SELECT 1 FROM blueprint_metadata WHERE blueprint_key=?", (key,)).fetchone():
                raise StudioError(3, "metadata-unavailable", "Metadata is not available for this blueprint.")
            if add and kind == "keyword":
                connection.execute(f"INSERT INTO {table}(name) VALUES (?) ON CONFLICT(name) DO NOTHING", (label,))
            lookup = connection.execute(f"SELECT {id_column} FROM {table} WHERE name=?", (label,)).fetchone()
            if not lookup:
                raise StudioError(2, "metadata-catalog-value", f"Unknown {kind} value: {label}.")
            if add:
                connection.execute(f"INSERT INTO {relation}(blueprint_key,{id_column}) VALUES (?,?) ON CONFLICT DO NOTHING",
                                   (key, lookup[0]))
            else:
                connection.execute(f"DELETE FROM {relation} WHERE blueprint_key=? AND {id_column}=?", (key, lookup[0]))
        return self.get(key)

    def catalog(self, kind: str) -> list[str]:
        if kind not in CATALOGS:
            raise StudioError(2, "metadata-catalog", "Catalog must be category, technology, platform, or keyword.")
        table = CATALOGS[kind][0]
        with self.database.connect() as connection:
            return [row[0] for row in connection.execute(f"SELECT name FROM {table} ORDER BY name COLLATE NOCASE")]

    def maintain_catalog(self, kind: str, action: str, name: str, new_name: str | None = None) -> list[str]:
        if kind not in CATALOGS or action not in {"add", "rename", "remove"} or not name.strip():
            raise StudioError(2, "metadata-catalog", "Use category, technology, platform, or keyword and a valid catalog operation/name.")
        table = CATALOGS[kind][0]
        with self.database.connect(write=True) as connection:
            if action == "add":
                if connection.execute(f"SELECT 1 FROM {table} WHERE name=?", (name.strip(),)).fetchone():
                    raise StudioError(4, "metadata-catalog-exists", "That catalog value already exists (catalog names ignore case).")
                connection.execute(f"INSERT INTO {table}(name) VALUES (?)", (name.strip(),))
            elif action == "rename":
                if not new_name or not new_name.strip():
                    raise StudioError(2, "metadata-catalog-name", "A nonempty new name is required for rename.")
                if connection.execute(f"SELECT 1 FROM {table} WHERE name=? AND name<>?", (new_name.strip(), name)).fetchone():
                    raise StudioError(4, "metadata-catalog-exists", "That catalog value already exists (catalog names ignore case).")
                changed = connection.execute(f"UPDATE {table} SET name=? WHERE name=?", (new_name.strip(), name)).rowcount
                if not changed:
                    raise StudioError(2, "metadata-catalog-missing", "The catalog value does not exist.")
            else:
                changed = connection.execute(f"DELETE FROM {table} WHERE name=?", (name,)).rowcount
                if not changed:
                    raise StudioError(2, "metadata-catalog-missing", "The catalog value does not exist.")
        return self.catalog(kind)

    def search(self, query: str = "", *, category: str | None = None, technology: str | None = None,
               platform: str | None = None, keyword: str | None = None) -> list[dict]:
        """Case-insensitively search text and combine all provided exact filters."""
        with self.database.connect() as connection:
            keys = [row[0] for row in connection.execute("SELECT blueprint_key FROM blueprints ORDER BY blueprint_key")]
            results = []
            for key in keys:
                item = self._read(connection, key)
                if query and query.casefold() not in " ".join([item["name"], item["description"], *item["keywords"]]).casefold():
                    continue
                if category and (item["category"] or "").casefold() != category.casefold():
                    continue
                if technology and technology.casefold() not in {v.casefold() for v in item["technologies"]}:
                    continue
                if platform and platform.casefold() not in {v.casefold() for v in item["platforms"]}:
                    continue
                if keyword and keyword.casefold() not in {v.casefold() for v in item["keywords"]}:
                    continue
                results.append(item)
            return results
