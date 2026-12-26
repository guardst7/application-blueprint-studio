# Python Tkinter Desktop blueprint

Version 1.0.1 targets Windows and Linux and uses Python 3.12+, Tcl/Tk and SQLite 3.38+. Generated projects include `launch-windows.bat` and executable `launch-linux.sh` at their root. Both use the existing source entry point and prefer the project's `.venv`. The source reference runs independently from `reference/`. The build script parameterizes its project identity, startup theme, demo data and project license. It validates the exact package contract and publishes an importable ZIP.

The default sample starts with a system theme and an empty record library. The variant starts in dark mode, inserts a labeled demo record once and includes a demo data guide. Both exercise the same mandatory application functionality.

Run `python scripts/build_blueprint.py --output PATH_TO_NEW_ARCHIVE.zip` from ABS after configuring its source environment. Review `examples/` and exact commands with `blueprint verify --plan`. Import preserves the archive as an immutable snapshot. Certification requires actual passing Windows and Linux evidence and separate owner approval.
