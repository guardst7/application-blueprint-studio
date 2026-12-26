# Handoff
## Current state
Release 1 work is on local branch `release-1-implementation` from clean `main` at `a0ebd02`. The SQLite checkpoint is `da1441f` and the package/library checkpoint is `9eb5263`. The next checkpoint adds pinned planning, exclusive publication and recovery, native verification and evidence transfer, certification authorization, and the headless CLI. Both supplied seeds pass the original verifier. Nineteen runtime tests pass on Windows. The independent reference app and ABS GUI are pending at this checkpoint.

## Next session
See `TASK.md` for verified commands and remaining gates. Continue with the independent Python Tkinter reference application. Linux remains mandatory and needs a native host with a Tk display and an independent build environment. The current Windows host has no WSL installation.

## Decision boundaries
Owner selected two databases, complete independent snapshot storage without deduplication, import/export, initial Tkinter-only scope, optional local Git init/commit, source and standalone Windows/Linux distribution. Internal contract shapes, dependency candidates, migration mechanics and documented security limits are design proposals to implement/verify without material divergence. If an interface cannot deliver the required result, stop dependent work; report evidence and alternatives.

## Update after each milestone
Record branch/commit, scope, completed requirements, concrete tests and failures, remaining risks, database migration status and next steps. Never record credentials, secrets or unsupported claims.
