# Developer handoff

Start with `README.md`, `DESIGN.md` and [the UI design guide](docs/UI-DESIGN.md). The source launch and packaged smoke commands take disposable data directories. The project owns its SQLite file and does not require a separate database server. Extend sample behavior in `store.py`, compose app pages and actions in `app.py`, and publish a documented migration when persisted data changes.

Use [the migration guide](docs/MIGRATIONS.md) when changing a persisted schema. If your project includes Relationships, its guide describes the archive and CSV policies.
