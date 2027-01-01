# Release 1 verification record

The authoritative acceptance criteria are in [Testing](TESTING.md) and the [blueprint acceptance checklist](blueprint-development/BLUEPRINT-ACCEPTANCE-CHECKLIST.md). This document records observed results and outstanding native checks for the implementation branch.

The [unified palette integration record](../TASK.md#unified-color-palette-integration) covers the palette library upgrade and the current Tkinter, Web and PWA package releases. The focused runtime matrix generates each blueprint with zero, one and multiple palettes and validates the generated applications on the available host.

## Windows evidence

Windows 11 AMD64, Python 3.13.3, Tcl/Tk 8.6.15, SQLite 3.49.1 and PyInstaller 6.16.0 were used for the native checks.

| Gate | Outcome and command |
|---|---|
| Delivered SQLite seeds | PASS. `python db/verify_databases.py` ran both supplied designs on disposable copies. |
| Headless CLI and runtime | PASS. `python -m unittest discover -s tests -v` passed 22 tests covering SQLite migrations, restore, immutable packages, rendering, authorization, concurrent publication, recovery, local Git, process cleanup and CLI result codes. |
| Native ABS desktop | PASS. `python tests/native_gui.py` exercised actual Tcl/Tk navigation, empty-library recovery, lazy file previews, schema-driven discovery, setup/profile persistence, equal GUI and CLI plans, generation, history and resizing. Dialog responses were supplied in the test. |
| Windows standalone ABS and installed wheel | PASS. `python scripts/build_abs.py --output dist/windows/abs-studio-1.0.0-verified` built a wheel and ran the packaged CLI and all seven packaged GUI views against absent and corrupt libraries. A fresh installation of the wheel successfully initialized a database from bundled SQL and validated the exact blueprint through the bundled contract schemas. |
| Independent Tkinter reference | PASS. From `blueprints/python-tkinter/reference/`, `python scripts/headless_check.py` ran five tests and `python scripts/smoke_gui.py` opened the reference and exercised the native forms and theme settings. |
| Exact blueprint on Windows | PASS. `blueprint verify --id python-tkinter --version 1.0.0 --allow-execute` rendered each sample twice, checked its detached ZIP round trip and passed compile/tests, source GUI and standalone GUI checks for both samples. The report contains completed subprocess evidence and exact versions. |
| Native Linux and certification | BLOCKED. This host has no Linux runtime or desktop. Windows evidence covers Windows only. Owner review, certification and activation are pending. |

[Windows blueprint verification report](../artifacts/evidence/python-tkinter-1.0.0-windows.json) · [Windows ABS build evidence and licenses](../artifacts/evidence/abs-1.0.0-windows-build.json)

The blueprint is `python-tkinter` version `1.0.0`, package digest `2b95f8d6a73b0a3fa0f144b8a78df485a4fdffcf1ea27f4b5cbb8c856505e101`. The ZIP file SHA-256 is `7bed0249341d4b29bb0cdee385de0711643fa7e662047d7ed6659ca2c78031cb`. Rebuilding on the same Windows host produced the same ZIP bytes. The disposable native library had verification ID `1`, no certificate, and no active pointer when queried after verification.

The verified Windows ABS archive is `dist/windows/abs-studio-1.0.0-verified/abs-studio-1.0.0-windows.zip`, SHA-256 `34a61eb4bc110878373efcfd184950475a4bcfadd7f411464ae73ccd875aa580`. The wheel is `dist/windows/abs-studio-1.0.0-verified/wheel/application_blueprint_studio-1.0.0-py3-none-any.whl`, SHA-256 `17c8a552981d209e99ec9c5e61cfebcfec36a7ff824286cd65fc6b47edfe7610`. The archive contains the native component and installed wheel notices captured by the build. Public distribution and the license for original ABS and blueprint material remain owner decisions.

An earlier Windows packaging attempt failed because the command sandbox prevented Tcl from opening its bundled script files. A later native run also found that the sandbox-created ZIP had restricted permissions. Rebuilding identical bytes and running the native check in the approved environment resolved both obstacles. Those failed attempts do not supply passing evidence.

## Native Linux procedure

Prepare a Linux wheelhouse and environment using [Development](DEVELOPMENT.md). Use a real Linux desktop session with Tcl/Tk, SQLite and the pinned build tools. Run the seed verifier, headless suite and native GUI suite with that host's Python.

```bash
export PYTHONPATH="$PWD/src"
python db/verify_databases.py
env -u DISPLAY -u WAYLAND_DISPLAY python -m application_blueprint_studio --json doctor
python -m unittest discover -s tests -v
python tests/native_gui.py
python scripts/build_abs.py --output dist/linux/abs-studio-1.0.0
data_dir="$(mktemp -d -t abs-linux-evidence-XXXXXXXX)"
python -m application_blueprint_studio --data-dir "$data_dir" --json database initialize --database application --confirm
python -m application_blueprint_studio --data-dir "$data_dir" --json database initialize --database blueprints --confirm
python -m application_blueprint_studio --data-dir "$data_dir" --json blueprint import --source artifacts/blueprints/python-tkinter-1.0.0.zip
python -m application_blueprint_studio --data-dir "$data_dir" --json blueprint verify --id python-tkinter --version 1.0.0 --plan
python -m application_blueprint_studio --data-dir "$data_dir" --json blueprint verify --id python-tkinter --version 1.0.0 --allow-execute
python -m application_blueprint_studio --data-dir "$data_dir" --json blueprint evidence-export --verification-id 1 --output python-tkinter-1.0.0-linux.json
```

Use the returned verification ID if the library already contains runs. Keep Linux build evidence and the native evidence envelope with the exact package digest. Windows evidence may not satisfy a Linux gate. The owner reviews the external report before evidence import into the authoritative library. Certification and activation are separate operations. Neither occurs automatically.
