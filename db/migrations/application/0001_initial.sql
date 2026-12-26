-- Application Blueprint Studio: operational database, schema v1.
-- Run in a transaction with PRAGMA foreign_keys=ON (before BEGIN).
CREATE TABLE schema_migrations (
    version INTEGER PRIMARY KEY CHECK (version > 0),
    name TEXT NOT NULL CHECK (length(name)>0),
    applied_at TEXT NOT NULL,
    sql_sha256 TEXT NOT NULL CHECK (length(sql_sha256)=64 AND sql_sha256 NOT GLOB '*[^0-9a-f]*')
) STRICT;
CREATE TABLE application_settings (
    setting_key TEXT PRIMARY KEY CHECK (length(setting_key)>0),
    value_json TEXT NOT NULL CHECK (json_valid(value_json)),
    updated_at TEXT NOT NULL
) STRICT;
CREATE TABLE setup_profiles (
    profile_id INTEGER PRIMARY KEY,
    profile_name TEXT NOT NULL UNIQUE CHECK (length(trim(profile_name))>0),
    setup_json TEXT NOT NULL CHECK (json_valid(setup_json) AND json_type(setup_json)='object'),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
) STRICT;
-- Blueprint identity and digest are historical snapshots, not cross-database foreign keys.
CREATE TABLE generation_jobs (
    job_id TEXT PRIMARY KEY CHECK (length(job_id)>0),
    blueprint_key TEXT NOT NULL CHECK (length(blueprint_key)>0),
    blueprint_version TEXT NOT NULL CHECK (length(blueprint_version)>0),
    blueprint_digest TEXT NOT NULL CHECK (length(blueprint_digest)=64 AND blueprint_digest NOT GLOB '*[^0-9a-f]*'),
    setup_json TEXT NOT NULL CHECK (json_valid(setup_json) AND json_type(setup_json)='object'),
    destination_path TEXT NOT NULL CHECK (length(destination_path)>0),
    staging_path TEXT,
    status TEXT NOT NULL CHECK (status IN ('planned','generating','verifying','publishing','succeeded','failed','cancelled','interrupted')),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    finished_at TEXT,
    result_json TEXT CHECK (result_json IS NULL OR json_valid(result_json)),
    CHECK ((status IN ('succeeded','failed','cancelled','interrupted') AND finished_at IS NOT NULL)
        OR (status IN ('planned','generating','verifying','publishing') AND finished_at IS NULL))
) STRICT;
CREATE INDEX idx_generation_jobs_created ON generation_jobs(created_at);
CREATE INDEX idx_generation_jobs_status ON generation_jobs(status);
CREATE TABLE generation_events (
    event_id INTEGER PRIMARY KEY,
    job_id TEXT NOT NULL REFERENCES generation_jobs(job_id) ON DELETE CASCADE,
    occurred_at TEXT NOT NULL,
    level TEXT NOT NULL CHECK (level IN ('DEBUG','INFO','WARNING','ERROR')),
    event_code TEXT NOT NULL CHECK (length(event_code)>0),
    message TEXT NOT NULL,
    detail_json TEXT CHECK (detail_json IS NULL OR json_valid(detail_json))
) STRICT;
CREATE INDEX idx_generation_events_job ON generation_events(job_id,event_id);
