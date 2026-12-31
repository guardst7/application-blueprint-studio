# Project handoff

Start with the commands in README. The [design guide](docs/DESIGN.md) maps each pattern to its implementation. [Operations](docs/OPERATIONS.md) covers serving, install help, offline testing and updates. Inspect `.abs-provenance.json` for the generating blueprint version and digest.

The demo data and settings live in the current browser profile. They are initialized on first access for the app’s slug and URL. Keep that same slug and deployment URL to preserve data and installation identity during updates.
