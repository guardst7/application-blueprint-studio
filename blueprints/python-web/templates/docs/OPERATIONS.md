# Configuration and data

| Setting | How to configure |
|---|---|
| Data directory | `--data-dir PATH` or `WEB_DATA_DIR`. Relative paths are resolved from the project root. Defaults to `data/`. |
| Listen host | `--host ADDRESS` or `WEB_HOST`. Provide an IPv4 or IPv6 address. Defaults to `127.0.0.1`. |
| Listen port | `--port PORT` or `WEB_PORT`. Valid range is 1024–65535. |
| Trusted hosts | `WEB_TRUSTED_HOSTS` is a comma-separated list of exact host names or IP addresses used in browser URLs. Use brackets around IPv6 host literals. The loopback listener and localhost are trusted on local binds. |
| Session cookie | `WEB_SECURE_COOKIE=1` requires HTTPS for the cookie. Keep the default `0` for local HTTP. |
| Browser | Pass `--no-browser` to leave the server running in the terminal without opening a browser. |

Command-line arguments take precedence over environment settings. If the port is occupied, stop the conflicting service or rerun with `--port 8020`. Startup errors appear in the terminal. The app rotates `application.log` in its configured data folder.

Non-loopback use requires `--allow-network` and an explicit `WEB_TRUSTED_HOSTS` list. Before letting other devices reach the app, configure network access controls and HTTPS as appropriate. The starter has no user authentication or authorization. Its default session key is randomly generated per database and stored in that database. Restrict access to the data directory and backups. Cookie signing does not encrypt session data.

## SQLite migrations and backup

The factory initializes an empty database and applies numbered SQL migrations in order before Waitress starts. Migration 001 creates the records and settings tables. Migration 002 adds and backfills the edited timestamp. Each connection enables foreign keys. The migration runner holds an immediate write transaction until all pending changes succeed. It rejects a database with an unrelated identity or unsupported version.

Before changing the schema, close the app and copy its SQLite file to a private backup destination. Add the next numbered SQL file under `migrations/` in the application package. End each statement with a semicolon on its own statement line. Keep transaction control, journal changes and version stamps in the migration runner. Test a fresh database, an actual previous-version database, and a failure after an early statement. If an upgrade fails, correct the migration and retry using the preserved database.

Only the default `data/` directory is ignored as a whole. Keep any custom data directory, database and logs out of commits.
