# Replace SQLite with a relational adapter

Start at `domain.AnalyticsRepository`. Implement its typed read, import, undo and sample-reset methods in a new infrastructure module and choose the adapter in `bootstrap`. Keep the snapshot contract intact and inject the new adapter into `AnalyticsService`.

1. Provision the database and least-privilege roles. Define a private configuration boundary for credentials, TLS, connection lifetime, timeouts and failure reporting.
2. Translate and version schema and indexes for the target engine. Use a backend-specific migration ledger and tested backup/rollback procedure. Verify identity generation and uniqueness, date/UTC storage, integer money and FK contracts.
3. Match queries using SQLAlchemy Core and explicitly review dialect behavior for literal case-insensitive asset search, inclusive dates, and sort tie-breakers. Change UTC text storage to timezone-aware columns if appropriate and normalize returned values to aware UTC datetimes.
4. Choose and prove transaction snapshot semantics. For PostgreSQL, validate repeatable reads and write conflicts. For SQL Server, verify the configured snapshot isolation options with concurrent writers. Map cancellation and timeouts into the worker contract.
5. Run repository tests on the actual server with the exact fixture and compare results to SQLite, including nulls, DST offsets, pagination, concurrent import, recovery and performance. Only then switch composition. The delivered adapter targets SQLite.
