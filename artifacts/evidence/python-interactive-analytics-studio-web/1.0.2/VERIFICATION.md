# Python Interactive Analytics Studio Web 1.0.2 startup verification

**PARTIAL.** Windows 11, CPython 3.13.3 and SQLite 3.49.1 were available. Native Linux and CPython 3.12 execution remain pending. The generated Linux shell script passed syntax checking under Git Bash on Windows.

| Identity | Value |
| --- | --- |
| Contract | ABS v1 |
| Package digest | `d638daf6f47060053a589be6cfed10e0951d095be8da123aa2213b1a9c9e8253` |
| ZIP SHA-256 | `de8135f055d33ef87b69cda6a497492c08e8ad999f445eb22aef615ce79873c7` |
| Entries | 69 |
| Browser | Brave 159.1.101.68, Chromium 159.0.8154.113 |

## Incident and repair

`C:\Repos\web-anlalytics-test-1` was generated from 1.0.1 without `.venv` or `.env`. Running its original `launch_windows.bat --no-browser` exited 1 and printed `Project Python environment missing`. The previous verification prepared `.venv` before starting the app. The launcher had no provisioning step, and the app reads its defaults, environment variables and command-line options directly.

The repair created the project's own `.venv`, installed its original pinned wheels from the local cache, and ran `pip check`. Its original launcher then served the seeded overview at port 8050 and exported 185 North-site records for December 2025. The runtime repair did not replace the project source.

## Release verification

- ABS imported and re-exported 1.0.2 byte for byte. An independent package build produced the same archive. CLI generation passed for the default and configured setups with zero, one and multiple palettes. The native ABS wizard also generated a project from the sealed digest.
- On a fresh 1.0.2 project with neither `.venv` nor `.env`, the public Windows launcher created the private environment, installed all twelve applicable pinned distributions from a local wheelhouse, served a dashboard with 8,709 observations, and exported the expected 185 records. The launcher's working directory differed from the project's folder.
- Offline restart served the same overview and CSV with an empty wheel source. After a controlled missing Flask file, the launcher produced a missing-wheel diagnostic and exited 1. Rerunning it with the wheelhouse restored the file, served the same data, and preserved the database timestamp.
- Brave loaded the generated app behind the public launcher. The browser verifier covered all 24 examples, cross-filtering, record drill-through, export, CSV import and undo, layout at 1440, 1024 and 390 pixels, and palette persistence and isolation.
- Six generated Flask/SQLite tests, all 44 ABS regression tests, and both database seed checks passed. The checkout library imported 1.0.2 afterward. Its sealed export matched the package, every preexisting library row matched the backup, and the separate application database SHA-256 matched its baseline.
- The test controller supplies the offline pip sources and uses `--no-browser` to manage its own Brave session. The launcher performs setup. Internet index availability and host browser associations were outside this run.

## Repeat the verification

Use the ABS Python environment to generate fresh projects in a disposable library and a new project parent. Use the two local wheel directories containing the pinned distributions for your host.

```powershell
python blueprints/python-interactive-analytics-studio-web/verify_package.py --root NEW_TEMP_ROOT
python blueprints/python-interactive-analytics-studio-web/verify_first_launch.py --project NEW_TEMP_ROOT/analytics-web-zero --evidence NEW_LOG_DIR --wheel-dir WEB_WHEELS --wheel-dir ANALYTICS_WHEELS
```

Run `scripts/check.py --web` with the generated project's interpreter after its first launch. The [first-launch guide](../../../../docs/blueprint-development/BLUEPRINT-DEVELOPER-GUIDE.md#verify-the-first-launch-of-generated-projects) records this workflow for future blueprint authors. [Dashboard capture](overview-windows.png) · [Import ZIP](../../../blueprints/python-interactive-analytics-studio-web-1.0.2.zip)
