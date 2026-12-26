# License and redistribution inventory

The ABS repository and first blueprint had no owner-approved publication license at the implementation baseline. The first blueprint includes a rights-holder review notice. A generated project's selected license applies only to material the selecting party has authority to license. Distribution of ABS and its bundled components requires review of the actual native archive and its accompanying notices.

| Component | Scope | License information to verify with the delivered material |
|---|---|---|
| CPython and standard library | Source prerequisite and standalone runtime | PSF and component-specific notices in the shipped Python license |
| SQLite | Standalone runtime through the host Python distribution | Upstream public-domain declaration and any distributor notice |
| Tcl and Tk | Native GUI runtime | Tcl/Tk distribution license notices for the actual host build |
| `jsonschema`, `jsonschema-specifications`, `attrs`, `referencing`, `rpds-py` | ABS runtime | MIT metadata and included notices for the pinned wheels |
| `Jinja2`, `MarkupSafe` | ABS runtime | BSD notices included with the pinned wheels |
| `typing-extensions` | Runtime on supported Python versions below 3.13 | PSF license metadata and its wheel notice |
| `PyInstaller` and `pyinstaller-hooks-contrib` | Build tools, bootloader and runtime hooks where present | GPL terms with PyInstaller's distribution exception and hook-specific terms as defined in the installed licenses |
| `altgraph`, `packaging`, `pefile`, `pywin32-ctypes`, `setuptools`, `wheel` | Native build tooling | Build evidence records the observed version, metadata and notice paths |
| Original Tkinter reference | Blueprint source | Project-owner review notice and selected generated project terms |

`scripts/build_abs.py` copies installed wheel notices and available native runtime notices. `build-evidence.json` lists any missing native notice files for the actual archive. Review missing entries and the wheel metadata before publication. Native Linux components vary by distribution and must be reviewed from the Linux build host. No licensing conclusion for the overall distribution is inferred from this inventory.

The Apache-2.0 license template is sourced from the reviewed `packaging` wheel copy of the Apache text. The GPL-3.0-only template uses the pinned SPDX license-list text. MIT and proprietary sources are in the blueprint's `licenses/` directory. These are offline build inputs.

[Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0.txt) · [SPDX GPL-3.0-only text](https://github.com/spdx/license-list-data/blob/v3.27.0/text/GPL-3.0-only.txt) · [SQLite copyright](https://www.sqlite.org/copyright.html) · [Tcl 8.6.15 license notice](https://github.com/tcltk/tcl/blob/core-8-6-15/license.terms)
