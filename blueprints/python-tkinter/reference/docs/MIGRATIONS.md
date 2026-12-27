# Evolve the records database

`store.py` applies numbered migrations before opening the desktop. SQLite's `application_id` identifies the database and `user_version` records the last successful migration. Migration 001 creates the original records and preferences tables. Migration 002 adds `updated_at` and backfills it from `created_at`. New profiles run both steps in order. Existing profiles run only pending steps.

## Add migration 003

1. Close the app and back up `records.sqlite3` before testing against existing data. Keep the backup outside the app's data folder.
2. Add `_migration_003(connection, _theme)` and register it as key `3` in `_MIGRATIONS`. Raise `SCHEMA` to `3`. Keep the previous steps available for older installations.
3. Use `connection.execute()` for each DDL or data statement, with bound parameters for data values. Backfill existing rows before tightening constraints. Keep commits, rollbacks, `executescript()` and `user_version` writes out of the step. The runner holds a single `BEGIN IMMEDIATE` transaction across all pending steps and their version stamps. Under Python's default SQLite transaction mode, `executescript()` can commit a pending transaction before running the script.
4. Add a fixture that creates the last released schema and inserts representative records and settings. Reopen it through `Store` and check the new version, migrated data and integrity. Also verify a fresh profile and a second startup.
5. Force a real failure after an early DDL or data statement and verify that the original schema, version and data survive. `test_failed_v2_migration_rolls_back_schema_and_data` shows how to use a SQLite trigger to reject the backfill after the column addition. It checks the original bytes and integrity, then proves the upgrade can be retried.

Run `python scripts/headless_check.py`. After a failed upgrade, keep the original file and fix the reported cause before retrying. Restore a copy of the pre-upgrade backup if you must run an older app that cannot read the newer schema.
