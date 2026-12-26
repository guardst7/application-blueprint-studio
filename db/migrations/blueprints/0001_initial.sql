-- Application Blueprint Studio: authoritative installed blueprint library, schema v1.
-- Run in a transaction with PRAGMA foreign_keys=ON (before BEGIN).
CREATE TABLE schema_migrations (
    version INTEGER PRIMARY KEY CHECK (version > 0),
    name TEXT NOT NULL CHECK (length(name)>0),
    applied_at TEXT NOT NULL,
    sql_sha256 TEXT NOT NULL CHECK (length(sql_sha256)=64 AND sql_sha256 NOT GLOB '*[^0-9a-f]*')
) STRICT;
CREATE TABLE blueprints (
    blueprint_key TEXT PRIMARY KEY CHECK (length(blueprint_key)>0 AND blueprint_key NOT GLOB '*[^a-z0-9-]*'),
    created_at TEXT NOT NULL
) STRICT;
CREATE TABLE blueprint_versions (
    version_id INTEGER PRIMARY KEY,
    blueprint_key TEXT NOT NULL REFERENCES blueprints(blueprint_key) ON DELETE RESTRICT,
    version_label TEXT NOT NULL CHECK (length(version_label)>0),
    imported_at TEXT NOT NULL,
    package_sha256 TEXT CHECK (package_sha256 IS NULL OR (length(package_sha256)=64 AND package_sha256 NOT GLOB '*[^0-9a-f]*')),
    sealed INTEGER NOT NULL DEFAULT 0 CHECK (sealed IN (0,1)),
    UNIQUE (blueprint_key,version_label),
    UNIQUE (blueprint_key,version_id),
    CHECK ((sealed=0 AND package_sha256 IS NULL) OR (sealed=1 AND package_sha256 IS NOT NULL))
) STRICT;
-- All package content, including manifest/schema/docs/verification recipes.
-- Path key is normalized NFC + casefold by the importer; do not derive it using SQLite NOCASE.
CREATE TABLE blueprint_entries (
    entry_id INTEGER PRIMARY KEY,
    version_id INTEGER NOT NULL REFERENCES blueprint_versions(version_id) ON DELETE CASCADE,
    relative_path TEXT NOT NULL CHECK (length(relative_path)>0 AND substr(relative_path,1,1)<>'/' AND substr(relative_path,-1)<>'/' AND instr(relative_path,char(92))=0 AND instr(relative_path,char(0))=0 AND instr(relative_path,':')=0 AND instr('/'||relative_path||'/','/../')=0 AND instr('/'||relative_path||'/','/./')=0 AND instr(relative_path,'//')=0),
    path_key TEXT NOT NULL CHECK (length(path_key)>0),
    entry_kind TEXT NOT NULL CHECK (entry_kind IN ('file','directory')),
    content BLOB,
    file_size INTEGER NOT NULL CHECK (file_size>=0),
    sha256 TEXT,
    portable_mode INTEGER CHECK (portable_mode IS NULL OR portable_mode BETWEEN 0 AND 511),
    UNIQUE (version_id,relative_path),
    UNIQUE (version_id,path_key),
    CHECK ((entry_kind='file' AND content IS NOT NULL AND file_size=length(content) AND sha256 IS NOT NULL AND length(sha256)=64 AND sha256 NOT GLOB '*[^0-9a-f]*')
           OR (entry_kind='directory' AND content IS NULL AND file_size=0 AND sha256 IS NULL))
) STRICT;
CREATE INDEX idx_blueprint_entries_listing ON blueprint_entries(version_id,relative_path,entry_kind,file_size,sha256);
-- No content sharing across versions. Sealed snapshots cannot be modified.
CREATE TRIGGER trg_version_must_start_unsealed BEFORE INSERT ON blueprint_versions
WHEN NEW.sealed<>0 BEGIN SELECT RAISE(ABORT,'version must start unsealed'); END;
CREATE TRIGGER trg_version_immutable BEFORE UPDATE ON blueprint_versions
WHEN OLD.sealed=1 BEGIN SELECT RAISE(ABORT,'sealed version is immutable'); END;
CREATE TRIGGER trg_version_identity_immutable BEFORE UPDATE ON blueprint_versions
WHEN NEW.version_id<>OLD.version_id OR NEW.blueprint_key<>OLD.blueprint_key OR NEW.version_label<>OLD.version_label OR NEW.imported_at<>OLD.imported_at
BEGIN SELECT RAISE(ABORT,'version identity is immutable'); END;
CREATE TRIGGER trg_version_seal_requires_controls BEFORE UPDATE OF sealed ON blueprint_versions
WHEN NEW.sealed=1 AND (
    NOT EXISTS (SELECT 1 FROM blueprint_entries WHERE version_id=OLD.version_id AND relative_path='blueprint.json' AND entry_kind='file') OR
    NOT EXISTS (SELECT 1 FROM blueprint_entries WHERE version_id=OLD.version_id AND relative_path='schema.json' AND entry_kind='file') OR
    NOT EXISTS (SELECT 1 FROM blueprint_entries WHERE version_id=OLD.version_id AND relative_path='templates' AND entry_kind='directory')
)
BEGIN SELECT RAISE(ABORT,'required blueprint entries missing'); END;
CREATE TRIGGER trg_entry_no_insert_sealed BEFORE INSERT ON blueprint_entries
WHEN (SELECT sealed FROM blueprint_versions WHERE version_id=NEW.version_id)=1
BEGIN SELECT RAISE(ABORT,'sealed version contents are immutable'); END;
CREATE TRIGGER trg_entry_no_update_sealed BEFORE UPDATE ON blueprint_entries
WHEN (SELECT sealed FROM blueprint_versions WHERE version_id=OLD.version_id)=1 OR (SELECT sealed FROM blueprint_versions WHERE version_id=NEW.version_id)=1
BEGIN SELECT RAISE(ABORT,'sealed version contents are immutable'); END;
-- Cascaded DELETE after parent removal is allowed; direct DELETE from a sealed snapshot is not.
CREATE TRIGGER trg_entry_no_delete_sealed BEFORE DELETE ON blueprint_entries
WHEN (SELECT sealed FROM blueprint_versions WHERE version_id=OLD.version_id)=1
BEGIN SELECT RAISE(ABORT,'delete the whole inactive version, not an individual entry'); END;
CREATE TABLE blueprint_verifications (
    verification_id INTEGER PRIMARY KEY,
    version_id INTEGER NOT NULL REFERENCES blueprint_versions(version_id) ON DELETE CASCADE,
    target_platform TEXT NOT NULL CHECK (length(target_platform)>0),
    environment_json TEXT NOT NULL CHECK (json_valid(environment_json) AND json_type(environment_json)='object'),
    policy_version TEXT NOT NULL CHECK (length(policy_version)>0),
    started_at TEXT NOT NULL,
    finished_at TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('passed','failed','blocked','cancelled')),
    report_json TEXT NOT NULL CHECK (json_valid(report_json) AND json_type(report_json)='object'),
    UNIQUE (version_id,verification_id)
) STRICT;
CREATE TRIGGER trg_verify_sealed BEFORE INSERT ON blueprint_verifications
WHEN (SELECT sealed FROM blueprint_versions WHERE version_id=NEW.version_id)<>1
BEGIN SELECT RAISE(ABORT,'verification requires sealed version'); END;
CREATE TRIGGER trg_verification_immutable BEFORE UPDATE ON blueprint_verifications
BEGIN SELECT RAISE(ABORT,'verification records are immutable'); END;
-- A certification is issued only after the application checks platform-specific evidence.
-- The application must insert evidence and certificate in one transaction.
CREATE TABLE blueprint_certifications (
    certification_id INTEGER PRIMARY KEY,
    version_id INTEGER NOT NULL UNIQUE REFERENCES blueprint_versions(version_id) ON DELETE CASCADE,
    policy_version TEXT NOT NULL CHECK (length(policy_version)>0),
    certified_at TEXT NOT NULL,
    certified_by TEXT NOT NULL CHECK (length(trim(certified_by))>0),
    UNIQUE (version_id,certification_id)
) STRICT;
CREATE TRIGGER trg_certification_sealed BEFORE INSERT ON blueprint_certifications
WHEN (SELECT sealed FROM blueprint_versions WHERE version_id=NEW.version_id)<>1
BEGIN SELECT RAISE(ABORT,'certification requires sealed version'); END;
CREATE TRIGGER trg_certification_immutable BEFORE UPDATE ON blueprint_certifications
BEGIN SELECT RAISE(ABORT,'certification records are immutable'); END;
CREATE TABLE certification_evidence (
    version_id INTEGER NOT NULL,
    certification_id INTEGER NOT NULL,
    verification_id INTEGER NOT NULL,
    PRIMARY KEY (certification_id,verification_id),
    FOREIGN KEY (version_id,certification_id) REFERENCES blueprint_certifications(version_id,certification_id) ON DELETE CASCADE,
    FOREIGN KEY (version_id,verification_id) REFERENCES blueprint_verifications(version_id,verification_id) ON DELETE RESTRICT
) STRICT;
CREATE TRIGGER trg_evidence_passed BEFORE INSERT ON certification_evidence
WHEN NOT EXISTS (
    SELECT 1 FROM blueprint_verifications v JOIN blueprint_certifications c
      ON c.version_id=v.version_id AND c.policy_version=v.policy_version
    WHERE v.verification_id=NEW.verification_id AND c.certification_id=NEW.certification_id AND v.status='passed'
)
BEGIN SELECT RAISE(ABORT,'certification evidence must be passing and match policy/version'); END;
CREATE TRIGGER trg_evidence_immutable BEFORE UPDATE ON certification_evidence
BEGIN SELECT RAISE(ABORT,'certification evidence is immutable'); END;
-- Active pointer requires same blueprint and an actual certification.
CREATE TABLE blueprint_active_versions (
    blueprint_key TEXT PRIMARY KEY,
    version_id INTEGER NOT NULL,
    certification_id INTEGER NOT NULL,
    activated_at TEXT NOT NULL,
    activated_by TEXT NOT NULL CHECK (length(trim(activated_by))>0),
    FOREIGN KEY (blueprint_key,version_id) REFERENCES blueprint_versions(blueprint_key,version_id) ON DELETE RESTRICT,
    FOREIGN KEY (version_id,certification_id) REFERENCES blueprint_certifications(version_id,certification_id) ON DELETE RESTRICT
) STRICT;
CREATE TRIGGER trg_active_insert_evidence BEFORE INSERT ON blueprint_active_versions
WHEN NOT EXISTS (SELECT 1 FROM certification_evidence WHERE certification_id=NEW.certification_id)
BEGIN SELECT RAISE(ABORT,'activation requires certification evidence'); END;
CREATE TRIGGER trg_active_update_evidence BEFORE UPDATE ON blueprint_active_versions
WHEN NOT EXISTS (SELECT 1 FROM certification_evidence WHERE certification_id=NEW.certification_id)
BEGIN SELECT RAISE(ABORT,'activation requires certification evidence'); END;
CREATE TRIGGER trg_active_evidence_delete BEFORE DELETE ON certification_evidence
WHEN EXISTS (SELECT 1 FROM blueprint_active_versions WHERE certification_id=OLD.certification_id)
BEGIN SELECT RAISE(ABORT,'deactivate version before changing certification evidence'); END;
