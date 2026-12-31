"""Editable blueprint discovery metadata backed by the library database."""

from __future__ import annotations

import sqlite3

from .domain import StudioError
from .repositories import Database

TEXT_FIELDS = {"name", "description", "generation_instructions", "prerequisites"}
METADATA_FIELDS = {
    "name": "Name", "description": "Description", "category": "Category",
    "technologies": "Technologies", "platforms": "Platforms", "keywords": "Keywords",
    "generation_instructions": "Generation instructions", "prerequisites": "Prerequisites",
}
ASSOCIATIONS = {"technologies": "technology", "platforms": "platform", "keywords": "keyword"}
CATALOG_FIELDS = {"category": "category", **ASSOCIATIONS}
CATALOGS = {
    "category": ("metadata_categories", "category_id", None),
    "technology": ("metadata_technologies", "technology_id", "blueprint_metadata_technologies"),
    "platform": ("metadata_platforms", "platform_id", "blueprint_metadata_platforms"),
    "keyword": ("metadata_keywords", "keyword_id", "blueprint_metadata_keywords"),
}
ASCII_LOWER = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")


def package_metadata(values: object) -> dict:
    """Validate a portable metadata object and trim its catalog labels."""
    if not isinstance(values, dict) or values.keys() - METADATA_FIELDS.keys():
        raise StudioError(2, "metadata-fields", "blueprint-metadata.json must be an object with supported metadata fields.")

    def label(value: object, field: str) -> str:
        if not isinstance(value, str) or not value.strip() or "\x00" in value:
            raise StudioError(2, "metadata-catalog-name", f"{field} must use nonempty catalog names without NUL characters.",
                              field=field)
        return value.strip()

    result = dict(values)
    for field, value in values.items():
        if field in TEXT_FIELDS:
            if not isinstance(value, str):
                raise StudioError(2, "metadata-text", f"{field} must be text.", field=field)
        elif field == "category":
            if value is not None:
                result[field] = label(value, field)
        else:
            if not isinstance(value, list):
                raise StudioError(2, "metadata-association", f"{field} must be an array of catalog names.", field=field)
            result[field] = [label(item, field) for item in value]
    return result


def _catalog_value(connection: sqlite3.Connection, kind: str, name: str, *, create: bool = False) -> sqlite3.Row | None:
    """Resolve a trimmed label with SQLite's catalog collation, optionally inserting it."""
    table, id_column, _ = CATALOGS[kind]
    if create:
        connection.execute(f"INSERT INTO {table}(name) VALUES (?) ON CONFLICT(name) DO NOTHING", (name,))
    return connection.execute(f"SELECT {id_column},name FROM {table} WHERE name=?", (name,)).fetchone()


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
        for field, kind in ASSOCIATIONS.items():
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
        if not isinstance(values, dict) or values.keys() - METADATA_FIELDS.keys():
            raise StudioError(2, "metadata-fields", "Use supported metadata fields only.")
        with self.database.connect(write=True) as connection:
            self._require_blueprint(connection, key)
            connection.execute("INSERT INTO blueprint_metadata(blueprint_key,name) VALUES (?,?) ON CONFLICT DO NOTHING", (key, key))
            self.write_fields(connection, key, values)
            return self._read(connection, key)

    @staticmethod
    def write_fields(connection: sqlite3.Connection, key: str, values: dict, *, from_package: bool = False) -> None:
        """Apply supplied fields to an existing metadata row in the caller's write transaction.

        Validated package values may create any catalog entry and repeat equivalent names.
        """
        for field in TEXT_FIELDS & values.keys():
            if not isinstance(values[field], str):
                raise StudioError(2, "metadata-text", f"{field} must be text.")
            connection.execute(f"UPDATE blueprint_metadata SET {field}=? WHERE blueprint_key=?", (values[field], key))
        if "category" in values:
            category = values["category"]
            category_id = None
            if category:
                row = _catalog_value(connection, "category", category.strip(), create=from_package)
                if not row:
                    raise StudioError(2, "metadata-category", "Choose an existing category or maintain the category catalog first.")
                category_id = row[0]
            connection.execute("UPDATE blueprint_metadata SET category_id=? WHERE blueprint_key=?", (category_id, key))
        for field, kind in ASSOCIATIONS.items():
            if field not in values:
                continue
            _, _, relation = CATALOGS[kind]
            names = values[field]
            if not isinstance(names, list) or any(not isinstance(name, str) for name in names):
                raise StudioError(2, "metadata-association", f"{field} must be a list of catalog names.")
            connection.execute(f"DELETE FROM {relation} WHERE blueprint_key=?", (key,))
            duplicate = " ON CONFLICT DO NOTHING" if from_package else ""
            for name in dict.fromkeys(names):
                if kind == "keyword" and not name.strip():
                    raise StudioError(2, "metadata-keywords", "Keywords must be nonempty text values.")
                row = _catalog_value(connection, kind, name.strip(), create=from_package or kind == "keyword")
                if not row:
                    raise StudioError(2, "metadata-catalog-value", f"Unknown {field[:-1]} value: {name}.")
                connection.execute(f"INSERT INTO {relation} VALUES (?,?){duplicate}", (key, row[0]))

    @staticmethod
    def compare_package(connection: sqlite3.Connection, key: str, values: dict) -> dict:
        """Compare supplied values with one installed metadata snapshot without writing."""
        current = MetadataRepository._read(connection, key)
        fields = {}
        for field in METADATA_FIELDS:
            existing = current[field]
            incoming = values.get(field, existing)
            details = {}
            if field in CATALOG_FIELDS and field in values:
                kind = CATALOG_FIELDS[field]
                single = field == "category"
                names = ([incoming] if incoming is not None else []) if single else incoming
                # SQLite's built-in NOCASE folds ASCII letters only.
                resolved = {}
                for name in names:
                    identity = name.translate(ASCII_LOWER)
                    if identity not in resolved:
                        row = _catalog_value(connection, kind, name)
                        resolved[identity] = row["name"] if row else name
                labels = [resolved[identity] for identity in sorted(resolved)]
                before = ([existing] if existing is not None else []) if single else existing
                before_set, after_set = set(before), set(labels)
                details = {"added": [name for name in labels if name not in before_set],
                           "removed": [name for name in before if name not in after_set]}
                incoming = next(iter(labels), None) if single else labels
            status = "omitted" if field not in values else "changed" if existing != incoming else "unchanged"
            fields[field] = {"existing": existing, "incoming": incoming, "status": status, **details}
        return fields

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
