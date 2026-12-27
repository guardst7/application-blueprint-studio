# Design

`app.py` owns the sample pages, display state and action callbacks. `desktop.py` owns reusable widgets, themes and dialogs. `store.py` owns record validation, SQL, version migration and the JSON interchange format. `config.py` is the source of name, version, initial theme and demo settings. See [the UI design guide](docs/UI-DESIGN.md) for each component's inputs and customization points.

The setup values initialize a new database once. User preferences and demo record edits survive subsequent starts. The schema's application ID detects unrelated files. Version two adds the update timestamp while preserving version-one data. A single transaction protects record batches and migrates a database before any normal reads.

See [Evolve the records database](docs/MIGRATIONS.md) for the numbered migration sequence and rollback procedure. When included, `relational.py` composes the shared widgets for the Relationships page and `relational_store.py` owns its separate SQLite file and CSV format.

The diagnostics viewer reports runtime versions and bounded structured events. Events contain action names and counts. Record text and settings from the environment stay out of logs. Tk callbacks use one desktop thread. Source and packaged entry points use the same `main()` and smoke path.
