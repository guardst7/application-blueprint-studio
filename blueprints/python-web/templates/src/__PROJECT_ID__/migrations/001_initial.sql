CREATE TABLE records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL CHECK(length(title) BETWEEN 1 AND 120),
    notes TEXT NOT NULL CHECK(length(notes) <= 4000),
    created_at TEXT NOT NULL
) STRICT;
CREATE TABLE application_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL) STRICT;
