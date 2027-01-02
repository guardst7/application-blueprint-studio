# Python Interactive Analytics Studio Web 1.0.1 verification

**PARTIAL.** Windows runtime evidence is recorded below. Native Linux and CPython 3.12 runtime evidence are pending. The package's release certification and activation are pending those checks and owner review.

| Identity | Value |
| --- | --- |
| Package contract | ABS v1 |
| Package digest | `b9d6389629a79b0d12486a4980e351e176b6b4b55d4810b4e2be181ac6d6fa6f` |
| ZIP SHA-256 | `47b6065331307813bccb15430757710712bd199e35f4a46b61c4bca6aeff4a3b` |
| Entries | 68, including synthesized parent directories |
| Windows runtime | Windows 11 build 26300, CPython 3.13.3, SQLite 3.49.1, Flask 3.1.3, Waitress 3.0.2 |
| Baseline | `fa08d8b` on `main` |

## Acceptance results

| Gate | Status | Evidence |
| --- | --- | --- |
| Scope, manifest, metadata, options, licenses and source portability | PASS | ABS validated contract 1 and both example setups. The invalid port was rejected. The package ships application source, documentation, a license inventory, and a sample CSV. |
| Installation, inventory, immutable round trip | PASS | Ordinary CLI import and file inventory in a disposable library. The sealed ZIP export and an independent rebuild were byte-identical to the published archive. Duplicate import returned `version-exists`. The checkout library now includes sealed 1.0.1. Its export matched the ZIP. All 15 baseline versions, 850 package entries, and five palettes matched the pre-import backup. The application database matched its baseline SHA-256. |
| Discovery and generation | PASS on Windows | ABS CLI published default and configured setups with zero, one and multiple palettes. The native Tk wizard discovered the package, pinned its digest and published a project with a passing generation check. |
| Independent runtime and data lifecycle | PASS on Windows | The generated batch launcher loaded a fresh data directory after offline installation of pinned wheels. Six Flask/SQLite tests covered the nine pages and chart catalog, real filter and export reconciliation, record detail, invalid requests, import conflicts, restart, reset and undo. |
| Generated web UI and palettes | PASS on Windows | Brave 159.1.101.68 exercised all 24 examples, point and range selection, CSV import/export and undo, and desktop and narrow widths. Verified zero, single and multiple palettes, applied colors, switching, reload, stale-ID fallback and sibling mount isolation. |
| Existing ABS and database checks | PASS on Windows | All 44 regressions, native Tk GUI and palette workflows, and both database seed checks passed. |
| Linux launcher | Partial | Git Bash parsed the generated shell launcher with `bash -n`. Native Linux execution is unavailable on this Windows host. |
| Cross-platform certification and activation | BLOCKED | Native Linux and the CPython 3.12 runtime are unverified. |

## Windows browser captures

- [Overview at 1440 × 900](overview-windows.png)
- [Narrow overview at 390 × 844](overview-390-windows.png)
- [Forest Mint Dark at 115% display scale](overview-dark-windows.png)

## Release correction

The first Windows visual review of 1.0.0 found monochrome chart marks with the Forest Mint Dark palette. In 1.0.1 the adapter chooses five distinct colors with at least 3:1 contrast on the surface. The generated suite covers custom surfaces and invalid optional roles, and an additional check covered all 256 neutral sRGB surfaces. The sealed 1.0.0 archive remains available in the library history.

## Reproduce

Run from the ABS checkout with its Python environment. Use a new temporary verification root outside the checkout.

```powershell
$env:PYTHONPATH = 'src;tests'
python blueprints/python-interactive-analytics-studio-web/build_package.py --output PATH_TO_NEW_ZIP
python blueprints/python-interactive-analytics-studio-web/verify_package.py --root NEW_TEMP_ROOT
python -m unittest discover -s tests -v
python tests/native_gui.py
python tests/native_palettes.py
python db/verify_databases.py
```

Follow the generated README to provision `NEW_TEMP_ROOT/analytics-web-zero/.venv` from pinned wheels. Run the generated environment's Python with `-I -B scripts/check.py --web` from that project. From the checkout, invoke the generated batch with `--port 51857 --no-browser --data-dir TEMP_DATA`, where `TEMP_DATA` is a new directory. The browser verifier expects an untouched disposable dataset. Install Playwright separately in an environment with the app's pinned dependencies, then run:

```powershell
python blueprints/python-interactive-analytics-studio-web/verify_browser.py --browser PATH_TO_CHROMIUM_BROWSER --url http://127.0.0.1:51857/ --projects NEW_TEMP_ROOT --evidence OUTPUT_DIRECTORY
```

[Import ZIP](../../blueprints/python-interactive-analytics-studio-web-1.0.1.zip) · [Generated design](../../../blueprints/python-interactive-analytics-studio-web/templates/DESIGN.md)
