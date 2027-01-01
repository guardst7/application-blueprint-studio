# Python Interactive Analytics Studio

Version 1.0.0 generates a standalone Tk desktop application with nine operations workspaces, the 24 entries listed in the design's component table, SQLite, coordinated filters and a gallery. The package uses ABS contract v1 and its standard palette capability. [Generated documentation](templates/README.md) · [Component catalog](templates/docs/COMPONENT-CATALOG.md)

Use ABS **Blueprint Library → Import Blueprint…** with the versioned ZIP. This folder is the authoring source for that archive. In **New Project**, select **Python Interactive Analytics Studio** and provide project identity and destination. The options object is empty. Supply zero, one or multiple compatible palette snapshots using the standard palette selector. The generation check compiles source without dependencies or network. Run the generated project's dependency setup and tests separately.

From the ABS root, set `PYTHONPATH=src` and run `python blueprints/python-interactive-analytics-studio/build_package.py --output artifacts/blueprints/python-interactive-analytics-studio-1.0.0.zip`. Use an unused output path. The builder validates the package, records its digest and confirms the ZIP round-trip. The generated project runs independently of ABS.
