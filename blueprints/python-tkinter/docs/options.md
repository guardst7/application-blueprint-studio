# Blueprint options

`initial_theme` remains accepted for older setups. The palette integration determines appearance in 1.3.0. `include_demo_data` accepts a Boolean. Its default is `false`. When enabled, a labeled demonstration record is inserted only on first use and the generated project includes `docs/DEMO-DATA.md`.

`include_relational_example` is a Boolean with default `false`. Enable it to add the Relationships page, its independent SQLite store, its tests, and `docs/RELATIONSHIPS.md`. The example starts empty and works with any theme and either demo-data setting. See `examples/relational.json` for a complete setup.

The starter does not require networking, templates, a shared database or a cloud service to run. Generation checks compile and test the project without a display. Native verification requires a real desktop, reviewed local PyInstaller tooling, and sufficient disk space for an ephemeral standalone build. See the [verification guide](verification.md) for the native hard-link prerequisite.
