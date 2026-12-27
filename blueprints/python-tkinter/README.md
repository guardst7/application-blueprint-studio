# Python Tkinter Desktop blueprint

Version 1.2.0 targets Windows and Linux and uses Python 3.12+, Tcl/Tk and SQLite 3.38+. Generated projects include `launch-windows.bat` and executable `launch-linux.sh` at their root. Both use the source entry point and prefer the project's `.venv`. The source reference runs independently from `reference/`. The build script parameterizes its project identity, startup theme, optional examples and project license. It validates the exact package contract and publishes an importable ZIP.

The default sample starts with a system theme and an empty record library. The demo sample starts in dark mode, inserts a labeled record once and includes a demo data guide. The relational sample adds an empty Collections and Items workspace with a foreign-key picker, searchable and sortable tables, archive and restore, and CSV export. Its [option](docs/options.md) defaults to off.

The sample's Home, Data and Settings pages demonstrate how to compose shared Tk widgets with app-owned content. Generated projects include a customization guide at `docs/UI-DESIGN.md`. Use the [UI evaluation guide](docs/ui-evaluation.md) when reviewing the default sample, demo variant or a customized app.

Run `python scripts/build_blueprint.py --output PATH_TO_NEW_ARCHIVE.zip` from ABS after configuring its source environment. Review `examples/` and exact commands with `blueprint verify --plan`. Import preserves the archive as an immutable snapshot. Certification requires actual passing Windows and Linux evidence and separate owner approval.

Generated projects include `docs/MIGRATIONS.md` for evolving SQLite data. See [verification and hard-link host restrictions](docs/verification.md) if the no-overwrite export check fails on your host.
