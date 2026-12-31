# Project instructions

Read [design](docs/DESIGN.md), [operations](docs/OPERATIONS.md), [the task tracker](TASK.md) and [handoff](HANDOFF.md). Keep the app static, independent and usable offline. Use the existing native controls, theme roles, scoped persistence and explicit module imports. Follow the examples in `app/` before adding abstractions.

Put public release files under `app/`. Keep build tooling and tests outside that directory. Render user data as text and do not store sensitive material in this example store. Preserve the app slug, deployment path and storage keys across compatible releases. Never clear all local storage or delete another app’s caches. Test browser behavior after service worker or responsive UI changes. Run the documented build and test commands and record concrete evidence in TASK and HANDOFF.
