CREATE TABLE color_palettes (
    palette_id TEXT PRIMARY KEY,
    tokens_json TEXT NOT NULL CHECK (json_valid(tokens_json)),
    package_sha256 TEXT NOT NULL UNIQUE CHECK (length(package_sha256) = 64),
    imported_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
) STRICT;

CREATE TABLE color_palette_entries (
    palette_id TEXT NOT NULL REFERENCES color_palettes(palette_id) ON DELETE CASCADE,
    path TEXT NOT NULL,
    path_key TEXT NOT NULL,
    content BLOB,
    portable_mode INTEGER CHECK (portable_mode BETWEEN 0 AND 511),
    PRIMARY KEY (palette_id, path_key)
) STRICT;
