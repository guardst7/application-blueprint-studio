# Application Blueprint Studio

**Design baseline 1.0 — 2026-12-26**  
**Status:** Design package; no application implementation or real blueprint is supplied yet.

Application Blueprint Studio (ABS) creates functional, standardized starter applications from independently versioned blueprints. It is a Python/Tkinter/ttk desktop utility with an equivalent headless CLI and SQLite persistence. It contains no AI runtime dependency. An LLM may prepare setup JSON and invoke the CLI; a human uses the same engine through a wizard.

## Install this design package

Extract the supplied ZIP **contents** into `C:\Repos\application-blueprint-studio\`. Preserve directories. The project root must directly contain this README, AGENTS.md and the directories db, docs and prompts. Do not overwrite existing files without comparing them first. Nothing has been written to your Windows machine by the design author.

| Location | Contents |
|---|---|
| Root | Governance, requirements, design, planned tasks, roadmap, handoff |
| docs/ | Detailed architecture, GUI, CLI, security, tests, standards, operation and machine-readable contract schemas |
| docs/architecture/decisions/ | Decision records with alternatives, rationale and reopen conditions |
| docs/blueprint-development/ | Blueprint development contract, step-by-step guide and acceptance checklist |
| db/ | Both initialized v1 SQLite databases, migration SQL, rebuild and verification scripts |
| prompts/ | Codex implementation prompt and reusable blueprint addition prompt |

Run the following from the project root using Python 3.12 or a compatible supported Python installation:
```powershell
python db/verify_databases.py
```
It tests temporary copies without changing the delivered database files. See db/README.md for rebuilding. The databases contain only schema and migration bookkeeping; **no functional blueprint has yet been installed**.

## Development entry points (planned, not yet implemented)

- Read AGENTS.md, REQUIREMENTS.md, DESIGN.md and TASK.md.
- Read the detailed contracts and database notes named in DESIGN.md.
- Submit prompts/INITIAL-IMPLEMENTATION.md to Codex after placing the package in the repository.
- The initial release is Python Tkinter/ttk only. The PWA and other blueprints are roadmap items.
- The application itself must build and run independently with an empty or unavailable blueprint library.

## Status reporting

Do not describe this package as a completed executable. The included database validation is limited to SQLite schema and representative database operations, not end-to-end application or Windows runtime tests. The design specifies how the implementation will be accepted.
