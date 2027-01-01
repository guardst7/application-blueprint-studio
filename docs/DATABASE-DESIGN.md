# Database design
SQLite is owner-selected; see ADR-001. Initial physical design supplied in db/migrations. Two databases have independent identities, migrations, ownership and restore procedures. Use standard sqlite3 and a dedicated repository layer; do not add ORM or second provider without demonstrated need.

## Physical ownership

Blueprints schema v4 adds `color_palettes` (stable ID, canonical token JSON, package checksum and timestamps) and `color_palette_entries` (portable paths, modes and exact asset bytes). Entry rows cascade only when their parent palette is removed. Imports and replacements commit as a single transaction. The full database check validates token bytes, paths and package checksums. The existing migration command preserves a pre-v4 backup. Palette snapshots in existing projects and historical jobs have no database foreign key.
| Database | Tables and ownership |
|---|---|
| application.db | schema_migrations; application_settings (JSON value); setup_profiles (portable setup JSON); generation_jobs (historical exact version/digest, resolved setup, paths, status/result); generation_events (bounded diagnostic events associated with job) |
| blueprints.db | schema_migrations; blueprints (stable slug); blueprint_versions (identity, semantic label, sealed immutable digest); blueprint_entries (individual regular file or directory rows, exact BLOB, byte count, hash, mode); blueprint_verifications (per-host/policy, evidence); blueprint_certifications (one current certificate per version); certification_evidence (same-version passing runs); blueprint_active_versions (one certified active version per blueprint); editable discovery metadata and normalized category, technology, platform, and keyword catalogs/associations |

```mermaid
erDiagram
    blueprints ||--o{ blueprint_versions : contains
    blueprint_versions ||--o{ blueprint_entries : contains
    blueprint_versions ||--o{ blueprint_verifications : verifies
    blueprint_versions ||--o| blueprint_certifications : certifies
    blueprint_certifications ||--o{ certification_evidence : cites
    blueprint_verifications ||--o{ certification_evidence : supports
    blueprints ||--o| blueprint_active_versions : selects
    blueprint_versions ||--o| blueprint_active_versions : active
    blueprints ||--o| blueprint_metadata : describes
    metadata_categories ||--o{ blueprint_metadata : categorizes
    blueprint_metadata ||--o{ blueprint_metadata_technologies : uses
    metadata_technologies ||--o{ blueprint_metadata_technologies : names
    blueprint_metadata ||--o{ blueprint_metadata_platforms : supports
    metadata_platforms ||--o{ blueprint_metadata_platforms : names
    blueprint_metadata ||--o{ blueprint_metadata_keywords : tags
    metadata_keywords ||--o{ blueprint_metadata_keywords : names
    generation_jobs ||--o{ generation_events : logs
```

No foreign key crosses databases; historical blueprint reference snapshots use key, version label and digest, never a mutable local integer from other DB. Restore any library independently; history remains true and may indicate original version unavailable. No persistent filesystem mirror. Raw manifest and schema are stored exactly once in entries, not repeated as editable JSON in DB. Indexed identity/version must match manifest at import and during integrity verification; lifecycle metadata is separate. All entries belong to exactly one version. Directory entries represent empty directories as well as parents. All content bytes are independent per version—no dedup, shared hashes or deltas.

## Constraints and limitations
Schema uses STRICT tables, foreign keys, uniqueness, CHECKs and immutability triggers. Set PRAGMA foreign_keys=ON on *every* connection and assert it. Reject wrong application_id/user_version, unsupported SQLite features and modified migration hashes. Constraints protect structural relationships; SQL alone does not prove valid manifest semantics, byte hash correctness, casefold normalization, directory tree shape, complete platform evidence, or safe extraction. Repository validates those invariants, sealed versions and digest before use. Do not permit raw SQL editing through UI. A deliberate external database administrator can bypass application rules; no claim of tamper resistance.

- File path keys: NFC + Unicode casefold (path validation specifies portable naming); uniqueness is DB-enforced on supplied keys. Directory and file share namespace.
- SHA-256 of raw bytes; checked before export/generation. Version digest per blueprint specification; no hash-based sharing.
- No edit of sealed entries or content/version identity. Whole inactive version may be deleted after explicit confirmation. Deactivate and delete certificate (cascades evidence links), then delete version (cascades entries/runs) in one transaction. Active pointer prevents accidental version/certificate removal. Cert evidence may not be altered during activation. Repository disallows modifying certification evidence except through the explicit lifecycle. DB does not enforce all platform requirements; certification service does.
- Verification records distinguish passed, failed, blocked, cancelled. Report per check with versions, inputs, exit code and evidence paths/content; never accept success on skipped required checks. Policy version changes can require recertification.
- Dates UTC ISO-8601; DB stores text, services enforce validated timestamp format. Semantic versions validated in application; do not compare lexicographically. Operational JSON has schema and redaction rules.

## Queries and operations
File inventory (no content BLOB):
```sql
SELECT relative_path, entry_kind, file_size, sha256, portable_mode
FROM blueprint_entries WHERE version_id = ? ORDER BY relative_path;
```
Fetch one file by version and relative_path. Compare two inventories by path, kind, hash and mode; identify additions/removals/content or mode changes; compute textual diff on demand and label binary changes. Do not claim rename detection as certain. Parameterize all values; whitelist sort choices. Avoid SELECT * on BLOB tables. Stream import/read in bounded chunks where possible; keep declared file/package size limits; default individual file 32 MiB, total uncompressed package 256 MiB, 20,000 entries; configurable with an explicitly approved policy.

## Transactions and concurrency
Local filesystem only. One connection per thread/process; busy_timeout starting at 5 seconds, finite retry on lock before operation begins, clear BUSY error. WAL mode for normal working copies after compatibility check; delivered seeds closed in DELETE mode. Use short read/write transactions; library import validates/stages first then BEGIN IMMEDIATE, inserts, seals and commits. No subprocess or user interaction inside write transaction. A consistent read snapshot supplies selected package; release before long operations after materializing verified staging. Jobs update in separate transactions (filesystem is not part of SQLite transaction); journal stage/publish/recovery in operational DB. Never synchronize live DBs by file copy or cloud sync. Migration/restore obtains process-wide OS file lock across GUI/CLI; normal access holds shared maintenance lock. Validate lock behavior on Windows/Linux. A lock is not a security boundary.

## Migrations and identity
application_id 0x41425341 (application); 0x41425342 (blueprints). user_version matches the latest numbered migration and schema_migrations version/name/applied_at/sql_sha256 must agree. Verify script checksums; immutable numbered migrations (never edit a shipped migration), apply each in transaction with pre-migration SQLite backup, run foreign_key_check/integrity_check, record new version and checksum, update user_version, commit. If migration fails, rollback and retain backup; never auto-downgrade, destructive reinitialize, or overwrite unfamiliar files. Test upgrade from previous versions using backup fixtures. Future backend would implement same domain repository and migrate data with checksums; no current PostgreSQL adapter.

Blueprint discovery metadata is stored in blueprints.db, keyed by stable blueprint key and separate from immutable package entries. Categories, technologies, platforms, and keywords use case-insensitive unique catalog names; all multi-value associations are identifier-based and unique per blueprint. Removing catalog values cascades only their metadata associations. Migration v2 backfills metadata and migration v3 normalizes existing keyword assignments without re-importing package snapshots.

## Backup, restore, data directory
Use sqlite3.Connection.backup() into new file; close and check identity, versions, integrity, FKs, and library content hashes. Restore with authorized maintenance lock/no other clients; first protect current DB, validate candidate, close handles/checkpoint sidecars, then replace via safe local filesystem operation and reopen. A corrupt/missing library must not stop GUI from opening recovery screens or operational DB use. A corrupt operational DB offers explicit recovery with temporary in-memory/degraded UI if needed, never silently rewrite history. No cross-DB transaction needed for library alone. Backup/restore operations require explicit paths and must not overwrite unrelated destinations.

## Delivered artifacts
Both initialized v1 databases are intentionally empty except migration records. They contain no application settings, production blueprint, verification or generation history. db/init_databases.py is a rebuild utility; db/verify_databases.py verifies structure/selected constraints on temporary copies. Runtime migration and services remain implementation tasks.
