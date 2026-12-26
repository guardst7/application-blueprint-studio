# Project instructions

Keep UI, local persistence and deployment scripts independent. Run `python scripts/headless_check.py` after changing the model or interchange code. Run `python scripts/smoke_gui.py` in a native desktop session for changes to navigation, theme or widget behavior. Package on the intended target and verify with an isolated data directory.

Use parameterized SQL and preserve import atomicity. Add numbered migrations for schema changes and test upgrading a real earlier database. Never track runtime SQLite files, logs, environment values or production record exports. Record new decisions and evidence in `TASK.md` and `HANDOFF.md`.
