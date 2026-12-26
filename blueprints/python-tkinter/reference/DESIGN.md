# Design

`app.py` owns Tk display state and dispatches actions. `desktop.py` owns reusable widgets, themes and the record form. `store.py` owns all SQL, version migration and the JSON interchange format. `config.py` is the source of name, version, initial theme and demo settings.

The setup values initialize a new database once. User preferences and demo record edits survive subsequent starts. The schema's application ID detects unrelated files. Version two adds the update timestamp while preserving version-one data. A single transaction protects record batches and migrates a database before any normal reads.

The diagnostics viewer reports runtime versions and bounded structured events. Events contain action names and counts. Record text and settings from the environment stay out of logs. Tk callbacks use one desktop thread. Source and packaged entry points use the same `main()` and smoke path.
