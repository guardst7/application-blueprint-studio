# Python Interactive Analytics Studio 1.0.1 verification

**Outcome · PARTIAL.** Windows acceptance passed. Native Linux launch is unverified.

## Release and diagnosis

The reported project at `C:\Repos\ananlytics-app-test-1` contains the 1.0.0 launcher and has no `.venv`. Both original launchers terminate when the interpreter is missing and leave dependency installation to the operator. A partially prepared environment can reach the application entry point with missing dependencies. The prior Windows launcher verifier selected a prepared interpreter and bypassed both cases. The original project was inspected read-only.

The 1.0.1 launchers create the project-local environment, validate Python, Tcl/Tk and SQLite, and install the existing pins using wheel-only pip installation. They check installed versions and load the plotting and SQLite dependencies before starting the existing entry point. Setup retries a failed install and reinstalls the pinned package set if a runtime import fails. An explicitly configured `ANALYTICS_PYTHON` continues to use the operator's prepared environment.

ABS imported the [1.0.1 release archive](../../../blueprints/python-interactive-analytics-studio-1.0.1.zip) into `db/blueprints.db` using the CLI metadata review. ABS digest `bacf45b239c4e19b300afa99d8663343259497a41e8b9a7e5e4a39b4d96c3f3c`. The sealed export was byte-identical to the archive, with SHA-256 `be491cf9de0273caa88575f57f57df64e073cf39d6c1e632204aa5e478afa9a7`.

The online pre-import backup is `.tools/analytics-1.0.1-preimport.db`. SQLite row comparison verified all 14 original version rows, 749 existing package entries, and five complete palette packages. The only existing library record changed was the analytics discovery record for setup instructions and prerequisites. Both DBs passed integrity and foreign-key checks. The tracked `db/application.db` file matched its pre-task SHA-256.

## Windows

Windows x64, CPython 3.13.3, Tk 8.6 and SQLite 3.49.1. ABS generated fresh zero-, one- and two-palette projects through `project create --allow-execute` using an online SQLite backup of the authoritative library. A separate operational database kept acceptance history out of the checkout application database. The projects were outside the checkout.

- The multi-palette project's first batch launch began without `.venv`. The launcher installed all 15 pins, then opened the native Overview with populated KPIs, charts and 8,709 rows. The window was closed with its normal close event. The data directory contained migrations 1 and 2 and saved settings with the selected light palette. [First-launch window capture](windows-first-launch.png) · [Installation log](windows-first-launch.log)
- The same launcher reopened the same SQLite project with package sources disabled. The logs contained no install step and all installed distribution metadata timestamps were unchanged.
- A separate fresh project's installation was deliberately denied access to any wheels. The launcher exited with an error before database initialization. When the wheel source was restored, the next run completed setup in that same `.venv` and opened the populated application.
- With the installed package metadata still present, removing the Matplotlib Tk backend file triggered wheel reinstallation. The restored backend loaded and the generated launcher opened the dashboard again.
- The generated project's 13 analytics tests passed. Its native Tk suite exercised chart selections, coordinated query scopes, date and site filters, Trends and Records navigation, drill-through, gallery rendering and small viewport behavior. The saved dark palette persisted across restart, and an unavailable saved ID resolved to the generated default.
- The single-palette project launched in the supplied dark palette and the zero-palette project used the built-in palette. Both native checks confirmed Settings omitted the palette chooser and that the selected palette survived restart.
- The public `--fresh` Windows verifier also passed with two additional ABS-generated projects using the configured pip index for first launch. Both passed an offline relaunch and a SQLite storage isolation check. [Windows acceptance data](windows-acceptance.json)

The existing ABS regression suite passed all 40 cases. `tests/native_gui.py`, `tests/native_palettes.py`, and `db/verify_databases.py` also passed.

The normal Windows account `seant` read and staged the source changes, archive, verification artifacts and library database in a temporary Git index. The archive inherits its destination permissions. The real index was preserved during the test.

## Linux

Git Bash parsed the generated shell script and ran it from a different working directory with a prepared Windows interpreter. The script forwarded `--help` to the generated entry point. The package round-trip verified LF line endings and mode `0755`. Native Linux environment creation, installation and GUI launch remain unverified because this host has no Linux runtime or WSL installation. CPython 3.12 execution also remains unverified.

## Reproduce

Build from the ABS root with `PYTHONPATH=src` and `python blueprints/python-interactive-analytics-studio/build_package.py --output UNUSED_ZIP`. Import the ZIP through ABS, select version 1.0.1 and generate into a new project directory. Run the generated launcher from a terminal. The first run uses pip's configured index, or the offline wheel source described in the generated README.

Use `python blueprints/python-interactive-analytics-studio/verify_windows_launchers.py --fresh GENERATED_PROJECT_A GENERATED_PROJECT_B` on two fresh projects to check initialization, offline relaunch and storage isolation. Run `.venv\Scripts\python.exe scripts\verify_demo.py --native` in a generated project for the analytics tests and native control checks. For the ABS checks, use the checkout environment with `PYTHONPATH=src;tests` and run `python -m unittest discover -s tests -v`, `python tests/native_gui.py`, `python tests/native_palettes.py` and `python db/verify_databases.py`.
