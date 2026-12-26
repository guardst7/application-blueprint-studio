# ADR-001: Select SQLite
Status: Accepted by owner (2026-12-26). Evaluation basis: qualitative architectural discussion, not measured benchmark or exhaustive license audit.

Context: Portable single-user Windows/Linux application maintaining relationships among blueprints, immutable versions, individual files, configurations, verification and activation; ACID transactions, direct inventory queries, low setup/maintenance, local binary storage, no storage minimization priority.

| Alternative | Reason considered | Disposition |
|---|---|---|
| SQLite | Embedded relational, BLOBs/constraints, mature Python integration, no DB service | selected |
| Firebird Embedded | Another transactional embedded relational DB, concurrency options | extra runtime, driver and packaging complexity without compelling need |
| PostgreSQL | Strong server relational controls/concurrency | no current multi-user service requirement; future candidate |
| MariaDB / SQL Server | Conventional server RDBMS | deployment/service and edition/licensing overhead; no current advantage |
| DuckDB | Embedded relational analytical workload | analytics/concurrency model not a compelling fit for transactional library |
| MongoDB/document DB | Package-like documents | relational FK and file granularity requirements favor relational; service/licensing concerns |
| LMDB/RocksDB/key-value | Efficient binary record access | need custom relational constraints/indexing and version logic |
| ZODB/object store | Python object persistence | object coupling and queries/migration less suited to explicit relational model |
| Filesystem/Git | Native source diffs/version control | viable but owner prefers database-managed integrity and independent exports, no required external Git repository |

Decision: SQLite, straightforward relational model. Store full files in individual records, no dedup or archive-only opaque storage. Reopen if real measured concurrent-write demands, multi-host central service, durability/security or operational size/performance exceeds local model despite tuning. Isolate repository implementation to enable migration but do not implement speculative providers. Official reference starting points for implementation validation: https://www.sqlite.org/whentouse.html, https://www.sqlite.org/foreignkeys.html, https://www.sqlite.org/backup.html, https://www.sqlite.org/stricttables.html. Alternative vendor docs may be consulted for future reevaluation. No comparative benchmark conducted.
