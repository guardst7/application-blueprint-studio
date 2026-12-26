# Handoff
## Current state
Release 1 work is on local branch `release-1-implementation` from clean `main` at `a0ebd02`. The SQLite checkpoint is `da1441f`, the package/library checkpoint is `9eb5263`, and generation, verification and CLI are in `85f81f2`. The desktop, independent starter and native distribution scripts extend those checkpoints. Both seed checks and 22 runtime tests pass on Windows. The desktop integration script exercised real Tk controls and the GUI and CLI produced the same pinned plan.

The importable `python-tkinter` version `1.0.0` is in `artifacts/blueprints/python-tkinter-1.0.0.zip`, with digest `2b95f8d6a73b0a3fa0f144b8a78df485a4fdffcf1ea27f4b5cbb8c856505e101`. Both generated samples passed native Windows source and standalone checks. The exact evidence is `artifacts/evidence/python-tkinter-1.0.0-windows.json`. ABS also passed packaged Windows startup with absent and corrupt libraries. The tested ABS archive and wheel are under `dist/windows/abs-studio-1.0.0-verified`. Runtime databases, virtual environments and native binary outputs remain outside Git history.

## Next session
See `TASK.md` for the Windows evidence and `docs/RELEASE-VERIFICATION.md` for the native Linux commands. Linux remains mandatory and needs an available Linux desktop with Tcl/Tk and a separate native build environment. The production blueprint has no certificate or active pointer. After all platform evidence is accepted, the owner reviews the release and authorizes certification and activation separately.

## Decision boundaries
Owner selected two databases, complete independent snapshot storage without deduplication, import/export, initial Tkinter-only scope, optional local Git init/commit, source and standalone Windows/Linux distribution. Internal contract shapes, dependency candidates, migration mechanics and documented security limits are design proposals to implement/verify without material divergence. If an interface cannot deliver the required result, stop dependent work; report evidence and alternatives.

## Update after each milestone
Record branch/commit, scope, completed requirements, concrete tests and failures, remaining risks, database migration status and next steps. Never record credentials, secrets or unsupported claims.
