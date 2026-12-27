# Blueprint options

`initial_theme` accepts `system`, `light` or `dark`. The shared styles use the same ttk layout in every mode. System reads the window color exposed by Tk on Windows when the app starts or a user applies the setting. Other window systems use the light fallback. `include_demo_data` accepts a Boolean. Its default is `false`. When enabled, a labeled demonstration record is inserted only on first use and the generated project includes `docs/DEMO-DATA.md`.

`include_relational_example` is a Boolean with default `false`. Enable it to add the Relationships page, its independent SQLite store, its tests, and `docs/RELATIONSHIPS.md`. The example starts empty and works with any theme and either demo-data setting. See `examples/relational.json` for a complete setup.

The starter does not require networking, templates, a shared database or a cloud service to run. Generation checks compile and test the project without a display. Native verification requires a real desktop, reviewed local PyInstaller tooling, and sufficient disk space for an ephemeral standalone build. See the [verification guide](verification.md) for the native hard-link prerequisite.
