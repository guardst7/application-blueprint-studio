# Python Web Application

This blueprint generates an independent Python 3.12+ application with Flask, Jinja2, Waitress and SQLite. A local records library demonstrates validated forms, full CRUD, a reusable layout and responsive pages with configurable color palettes. SQLite data persists in the generated project by default. Once the project environment is set up, runtime uses local assets and has no dependency on Application Blueprint Studio.

## Import and generate

1. In Studio, import `artifacts/blueprints/python-web-1.1.1.zip`.
2. In **New Project**, select **Python Web Application 1.1.1**. Enter the project name and choose a new project destination.
3. Set the database base name and default port if needed. The defaults are `records` and `8000`.
4. Generate and follow the generated README to create `.venv`, install the pinned requirements, and run the appropriate launcher.

The default example uses the blueprint defaults. The configured example exercises non-ASCII metadata, escaped markup, a different package name, database name and port.

Build a new archive from the Studio checkout with its source environment and `python scripts/build_web_blueprint.py --output PATH_TO_NEW_ZIP`. Import the ZIP through the normal Studio contract.

## Checks in the normal workflow

Studio validates the package during import and runs standard-library compilation and persistence tests when it generates a project. The generated app also includes developer tests for Flask routes and a loopback Waitress listener. Run them with `python scripts/check.py --web` from the generated project's virtual environment when working on the app.

See the generated `docs/DESIGN.md`, `docs/OPERATIONS.md` and `docs/LICENSES.md` for layer boundaries, settings, migration instructions and dependency licenses.
