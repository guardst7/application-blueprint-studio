# Requirements — Application Blueprint Studio
Version 1.0 | Initial release scope

## Objective and approved decisions
Create a deterministic, local-first system that produces functional, consistent starting projects so software developers and LLMs need not repeatedly build routine infrastructure. The owner controls project destinations, feature choices, Git operations and release activation. Python/Tkinter/ttk and SQLite are selected, along with independent application/library databases; the first and only release-1 blueprint is Python Tkinter/ttk. All future blueprints are retained in ROADMAP.md.

**Terminology:** A blueprint is an installed, immutable, complete versioned package; an exported working copy is editable and disconnected; a setup is a portable JSON request; a generated project is independent; verification records evidence; certification establishes required policy evidence; activation selects a version for ordinary generation.

## Functional requirements
| ID | Requirement and acceptance intent |
|---|---|
| FR-01 | Desktop GUI works on Windows and Linux; open overview, wizard, library, profiles, history, settings and help. Missing/bad library opens a recovery state rather than crashing. |
| FR-02 | Headless CLI provides equivalent generation/library functions and machine-readable results, without Tk import/display or interactive prompts in JSON mode. |
| FR-03 | Import a directory or ZIP package, validate metadata/paths/content, and commit all entries atomically as a complete immutable version. Reject duplicate version, invalid content, incompatible contract and unsafe paths; leave previously installed data unchanged. No hook execution during import. |
| FR-04 | List blueprints and versions, show metadata and file inventories without retrieving all BLOBs; inspect selected text/binary metadata, export, compare, validate and verify. |
| FR-05 | Export complete portable content to a new directory or ZIP; unchanged round-trip preserves supported entries and bytes. Exported changes never alter installed data; reimport as a new version. |
| FR-06 | Record exact per-version verification evidence; activate only a certified, compatible version after explicit authorization. Keep old versions; rollback selects an earlier certified version. Deactivate/delete are explicit and disallow active version deletion. |
| FR-07 | Wizard selects active blueprint (or explicitly selected certified version), gathers common and blueprint-specific metadata, validates choices, previews path/features and plan; supports load/save JSON and profiles. No arbitrary execution from form metadata. |
| FR-08 | Generate into a new project beneath an approved repository parent. Preflight environment and paths, stage and render/copy deterministically, then report each generation check. Publish with no overwrite after checks pass or after the user explicitly accepts check warnings for that staged project. Report incomplete verification truthfully. |
| FR-09 | Optional local Git initialization and initial commit are opt-in; inspect generated repository only; no remote changes/push absent separately authorized action (remote creation/push are out of release-1 scope). |
| FR-10 | Preserve exact blueprint identity/version/digest, resolved non-secret setup, generation results and history; generated project records provenance but has no ABS runtime dependency. |
| FR-11 | Manage backups/restores for each database independently; validate restore before replacement. Provide explicit recovery and empty-library initialization. |
| FR-12 | Display/report warnings, progress, cancellation, failed/blocked verification and failures with actionable diagnostic and bounded logs. Long operations must not block GUI event loop. |
| FR-13 | Database and file import/export APIs support human and LLM workflows without direct SQL manipulation or needing a separate source Git repository. |
| FR-14 | Discover additional blueprint types from their declarative manifest and schema, not hard-coded GUI/CLI choices. Provide extension guide, example, schema, checklist, reusable prompt and automated contract checks. |
| FR-15 | Initial blueprint contains a functional desktop shell, navigation, themes, persistent settings, SQLite data and migrations, logging and error handling, About/diagnostics, reusable components, import/export infrastructure, tests, documentation, packaging scripts and governance docs. See blueprint guide for concrete behavior. |
| FR-16 | Build and distribute ABS from source and standalone packages independently of templates. Package distribution is platform-specific. No separate database service. |
| FR-17 | Import, inspect, search, replace and remove individual color palettes through the GUI and CLI. Store complete packages in the blueprint library. Generate with zero, one or multiple compatible palettes, including an explicit default and persisted runtime switching for multiple selections. Generated projects contain their own palette definitions. |

## Nonfunctional requirements
| ID | Requirement |
|---|---|
| NFR-01 | Reliability: transactions, foreign keys, schema checks, immutable snapshots, file/package checksums, backup and recovery, no deduplication or durable external content mirror. |
| NFR-02 | Security: trusted-owner execution authorization; no shell string execution or dynamic template module imports; bounded resources, safe paths, no secrets in outputs; disclose OS permission limits. |
| NFR-03 | Maintainability: modular core, provider-neutral repository boundary, normalized straightforward schemas, no ORM unless separately justified, no speculative database providers. English documentation for humans and LLMs. |
| NFR-04 | Portability: supported local Windows/Linux filesystems; portable names and bytes. No database on network shares in initial release; no direct cross-host simultaneous access. |
| NFR-05 | Determinism: same version and equivalent resolved setup produce same tracked starter file bytes except explicitly recorded non-content operational timestamps; no inference, remote lookup or nondeterministic templating. |
| NFR-06 | Usability: keyboard navigation, clear progress, labels/errors beside invalid fields, sensible defaults, resizable layout; progress cancellation where safe. |
| NFR-07 | Observability: structured, bounded, redacted logs, stable result codes, traceable operation IDs and verification outputs. |
| NFR-08 | Compatibility: versioned database schemas, setup/manifest contracts, blueprint release IDs, explicit capability/prerequisite checks. Unsupported versions rejected safely. |
| NFR-09 | Installation and legal: minimal dependencies, no paid runtime requirement, dependency and asset license inventory; reproducible platform builds tested before publication. |
| NFR-10 | Quality: automated unit/integration/negative/regression tests and native runtime smoke tests on Windows and Linux; evidence for each required acceptance gate; no claim of certification for skipped/blocked checks. |

## Out of scope
Remote multi-user databases, automatic upgrades to already-generated projects, background autonomous AI orchestration, Git-as-database, template marketplace, arbitrary plugin code loading, deduplication, custom full source-control system, cloud sync and initial non-Tkinter production blueprints.

See docs/TESTING.md for requirements traceability and release gates. Exact UI styling, packaging tool versions and stack-specific capabilities beyond the first blueprint are implementation details subject to compatibility and license evidence.
