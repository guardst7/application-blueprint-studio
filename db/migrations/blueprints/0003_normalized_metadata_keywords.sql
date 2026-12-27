-- Normalize reusable keywords while preserving each existing keyword assignment.
DROP INDEX blueprint_metadata_keyword_idx;
ALTER TABLE blueprint_metadata_keywords RENAME TO blueprint_metadata_keyword_assignments_legacy;
CREATE TABLE metadata_keywords (
    keyword_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL COLLATE NOCASE UNIQUE
        CHECK(length(trim(name))>0 AND name=trim(name))
) STRICT;
CREATE TABLE blueprint_metadata_keywords (
    blueprint_key TEXT NOT NULL REFERENCES blueprint_metadata(blueprint_key) ON DELETE CASCADE,
    keyword_id INTEGER NOT NULL REFERENCES metadata_keywords(keyword_id) ON DELETE CASCADE,
    PRIMARY KEY(blueprint_key, keyword_id)
) STRICT;
CREATE INDEX blueprint_metadata_keyword_idx ON blueprint_metadata_keywords(keyword_id, blueprint_key);
INSERT INTO metadata_keywords(name)
SELECT MIN(trim(keyword)) FROM blueprint_metadata_keyword_assignments_legacy
GROUP BY trim(keyword) COLLATE NOCASE;
INSERT INTO blueprint_metadata_keywords(blueprint_key,keyword_id)
SELECT old.blueprint_key,lookup.keyword_id
FROM blueprint_metadata_keyword_assignments_legacy AS old
JOIN metadata_keywords AS lookup ON lookup.name=trim(old.keyword) COLLATE NOCASE;
DROP TABLE blueprint_metadata_keyword_assignments_legacy;
