# Agent instructions — Application Blueprint Studio

## Authority and boundaries
The project owner is the decision-making authority. Follow REQUIREMENTS.md and DESIGN.md. Read TASK.md and HANDOFF.md before work. Consult the applicable detailed contract and decision record. Resolve ordinary implementation details autonomously. If constraints conflict, a fundamental prerequisite fails, or a material architectural change is needed, stop dependent work, document evidence and seek a decision. Do not treat discussion or a roadmap as authorization. Do not silently downgrade acceptance criteria.

## Approved initial scope
Build ABS (Python, Tkinter/ttk, SQLite; Windows and Linux; GUI plus headless CLI), its independent generation engine, library management and one complete Python Tkinter/ttk desktop blueprint. The PWA and all other frameworks are backlog only. No AI provider, MCP server, cloud service, authentication system, distributed workflow, updater, plugin marketplace, deduplication or application-template self-hosting in release 1. The application is never generated from, imports code from, or installs dependencies of a blueprint into its own environment.

## PWA blueprint authoring
Before creating or modifying a PWA blueprint, read and follow the [PWA blueprint authoring standard](docs/blueprint-development/BLUEPRINT-DEVELOPER-GUIDE.md#pwa-blueprint-authoring-standard).

Before creating or modifying a UI-capable blueprint, follow the [palette authoring standard](docs/blueprint-development/PALETTE-AUTHORING-STANDARD.md).

## Engineering discipline
- Inspect the actual working tree and existing Git state before making changes. Never destroy unrelated user modifications. No automatic remote, push, merge, rebase, force, broad reset or deletion; require separate owner authorization.
- Establish an independent local repository if absent and confirm the intended directory and branch; record baseline. Use an isolated feature branch where allowed. Commit coherent, tested chunks; do not modify existing history. Keep generated projects outside ABS source.
- Implement the documented interfaces; keep GUI, CLI, domain, repositories, generation, verification and OS/process infrastructure separated. Reuse conventional tools rather than inventing version control or parsing systems. Use dependency lock or reproducible constraints; review actual licenses and support. Minimize third-party dependencies; justify changes in an ADR.
- Store authoritative installed blueprint content only in blueprints.db. No synchronized persistent filesystem mirror. Each sealed version has independent complete content. No shared content store/dedup. Exported working copies are detached; import as new version. Hashes are for integrity/comparison.
- Treat imported packages, setup metadata and generated code as untrusted until authorized. Never execute blueprint code in the core process. See docs/SECURITY.md for path validation, subprocess and authorization requirements.
- Do not use runtime databases as source-control history. Track schema, fixture source, documentation, scripts and verified seed artifacts/rebuild recipe; exclude live data, logs and credentials. Do not commit secrets.
- Preserve existing behavior when extending blueprints; rerun full regression suite. Add a new blueprint through the declarative contract, not special cases in core for every stack.
- All tests must produce actual reproducible evidence. No mocked tests as sole proof of native/runtime behavior. Report blocked/unavailable checks as such; no fabricated success.

## Documentation and progress
Apply docs/DOCUMENTATION-STANDARD.md to ABS and generated apps. Update design and relevant ADR only when approved changes require it. Record status, changed files, test commands/results, limitations and next steps in TASK.md and HANDOFF.md. For nontrivial functions explain contracts, units, errors and side effects. Keep user-facing errors actionable. Prefer English documentation and comments.

## Completion
Use docs/TESTING.md and the blueprint acceptance checklist. Deliver launch/build instructions, actual artifacts, test report, licenses, and owner-review evidence. No unverified release labeled production-ready. Deliver remaining gaps separately with their consequences. Do not shift routine implementation work back to the owner.
