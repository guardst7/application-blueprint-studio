ALTER TABLE records ADD COLUMN updated_at TEXT NOT NULL DEFAULT '';
UPDATE records SET updated_at = created_at;
