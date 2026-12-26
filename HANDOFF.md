# Handoff

The Python Tkinter Desktop launcher correction ships in `artifacts/blueprints/python-tkinter-1.0.1.zip`. Import and select version `1.0.1` for both launchers. The existing generated project has the same launchers in its local commit `939e5d3`. See `TASK.md` for the Windows verification and the outstanding native Linux check.

## Current state
Release 1 work is on local branch `release-1-implementation` from clean `main` at `a0ebd02`. The SQLite checkpoint is `da1441f`, the package/library checkpoint is `9eb5263`, and generation, verification and CLI are in `85f81f2`. The desktop, independent starter and native distribution scripts extend those checkpoints. Both seed checks and 22 runtime tests pass on Windows. The desktop integration script exercised real Tk controls and the GUI and CLI produced the same pinned plan.

The importable `python-tkinter` version `1.0.0` is in `artifacts/blueprints/python-tkinter-1.0.0.zip`, with digest `2b95f8d6a73b0a3fa0f144b8a78df485a4fdffcf1ea27f4b5cbb8c856505e101`. Both generated samples passed native Windows source and standalone checks. The exact evidence is `artifacts/evidence/python-tkinter-1.0.0-windows.json`. ABS also passed packaged Windows startup with absent and corrupt libraries. The tested ABS archive and wheel are under `dist/windows/abs-studio-1.0.0-verified`. Runtime databases, virtual environments and native binary outputs remain outside Git history.

## Next session
See `TASK.md` for the Windows evidence and `docs/RELEASE-VERIFICATION.md` for the native Linux commands. Linux remains mandatory and needs an available Linux desktop with Tcl/Tk and a separate native build environment. The production blueprint has no certificate or active pointer. After all platform evidence is accepted, the owner reviews the release and authorizes certification and activation separately.

The source launchers use the documented project `.venv` and the existing GUI command. This Windows checkout has an ignored `.venv` provisioned from the pinned offline wheelhouse. The exact project-root batch launcher opened and closed successfully with disposable data. T12 is partial. The Linux executable mode is recorded in the Git index, and the native Linux launcher checklist in `TASK.md` remains pending. The launcher changes are uncommitted on `release-1-implementation`.

The UI/UX enhancement code is committed at `ce1cd82` (`Implement desktop UI and startup redesign`). First launch initializes both independent SQLite databases through the application startup lifecycle and records whether that setup is incomplete or established. Missing data from an established installation opens recovery rather than silently initializing a replacement. Main navigation now includes Home and Projects; New Project remains the existing wizard action. Administration is under Settings and the primary Home view contains no database operations. The existing generated-job model backs project listings; no project table or new persistence contract was added. See the UI/UX evidence section in `TASK.md`. Windows startup and native GUI were visually reviewed with a disposable data directory. Linux desktop verification, durable screenshot files, and owner visual approval remain open.

On `main`, product workflow correction is implemented in the current worktree: docs/examples/license files and certification samples are optional, imported versions can generate without certification or activation, package import commits immediately after validation, and governance buttons are removed from the ordinary library view. The main sidebar now has five destinations. Full Windows suite (26), native GUI integration, and seed database checks pass. Linux remains unverified; changes are not yet committed.

Selecting `blueprints/python-tkinter` in the desktop folder picker asks whether to add Python Tkinter Desktop to the library. The library shows it is available for New Project after import. The builder can produce a portable folder with `--format directory`, and the importer reports the specific missing package entry. See `docs/DEVELOPMENT.md` for the build command and `TASK.md` for Windows verification.

## Decision boundaries
Owner selected two databases, complete independent snapshot storage without deduplication, import/export, initial Tkinter-only scope, optional local Git init/commit, source and standalone Windows/Linux distribution. Internal contract shapes, dependency candidates, migration mechanics and documented security limits are design proposals to implement/verify without material divergence. If an interface cannot deliver the required result, stop dependent work; report evidence and alternatives.

## Update after each milestone
Record branch/commit, scope, completed requirements, concrete tests and failures, remaining risks, database migration status and next steps. Never record credentials, secrets or unsupported claims.
