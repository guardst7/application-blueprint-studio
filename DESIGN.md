# Design — Application Blueprint Studio
Design baseline v1.0 | 2026-12-26

## 1. Architectural objectives
ABS is a deterministic project generator and blueprint manager, not a code editor, IDE or AI orchestrator. The Python application has no dependency on any installed blueprint. The generated project has no runtime dependency on ABS. The installed blueprint library is the sole authoritative representation of its packages. Database backup, detached import/export and optional external Git are explicit operations, not synchronization.

## 2. Logical architecture
```mermaid
flowchart TD
    GUI[Tkinter / ttk GUI] --> S[Application services]
    CLI[Headless CLI] --> S
    S --> V[Contract validation / planning]
    S --> G[Generation / verification coordinator]
    S --> R[Repository interfaces]
    R --> A[(application.db)]
    R --> B[(blueprints.db)]
    V --> G
    G --> F[Controlled staging / publisher]
    G --> P[Process runner / Git adapter]
    P --> T[Explicitly authorized native tools]
    F --> O[Independent generated repository]
```
All I/O flows through explicit interfaces. No widget, CLI parser or blueprint contains SQL or owns business rules. GUI event handlers dispatch service requests and worker threads communicate via queues; use a separate SQLite connection per worker. CLI uses the same services synchronously. Never import tkinter in CLI/core code.

The shared palette service owns package validation and database transactions. The generator resolves selected palette IDs in one read snapshot and emits portable token JSON and provenance using the declarative manifest capability. Framework-specific styles, runtime controls and preferences are part of the generated application. See the [palette authoring standard](docs/blueprint-development/PALETTE-AUTHORING-STANDARD.md).

## 3. Suggested source layout (not the generated template layout)
```text
src/application_blueprint_studio/
    __main__.py           # entrypoint; lazily dispatch GUI/CLI
    domain/               # immutable dataclasses, enums, validation errors
    application/          # use cases, ports, policy decisions
    repositories/         # SQLite implementations, migrations, backup
    blueprints/           # safe archive/directory I/O, contract validation
    generation/           # planning, rendering, staging, publication
    verification/         # runner, result/evidence aggregation
    infrastructure/       # paths, platform, subprocess, Git, logging
    cli/
    gui/                  # views, wizard, view models, queue adapter
    resources/            # own UI resources; never blueprint implementations
tests/{unit,integration,contract,security,smoke}/
docs/
db/                       # design-provided DB seeds/migrations/rebuild tools
prompts/
```
Use pyproject.toml and a src layout. Python 3.12 baseline, verify installed Python/Tk/SQLite versions on both platforms; require SQLite 3.38+ (STRICT tables and JSON). Standard library wherever adequate (sqlite3, tkinter/ttk, pathlib, zipfile, hashlib, logging, argparse, subprocess, threading, queue, unittest). Proposed small dependencies jsonschema (Draft 2020-12) and Jinja2 (restricted, strict rendering); verify actual versions/licenses before accepting them. Packaging candidate PyInstaller; treat as build-time dependency, not runtime prerequisite. No blanket dependency downloads during generation.

## 4. Domain interfaces
- BlueprintRepository: list identities, list immutable versions, fetch manifest/schema/index, fetch one entry, stream entries, import validated package atomically, verify package, record verification, certify, activate/deactivate, delete inactive version, backup/restore.
- ApplicationRepository: preferences, setup profiles, operation/job and event history, interrupted-job recovery; no FK across database files.
- BlueprintValidator: parse strict JSON, contract fields, JSON Schema, compatible engine, paths/byte limits, file rules, supported platforms and command recipes, normalized inventory and checksums. Pure validation where practicable.
- ProjectPlanner: resolve defaults explicitly; reject conflicts; validate setup; produce deterministic list of output paths/actions, allowed destination, selected exact version digest, prerequisites, verification plan and Git actions. No filesystem modifications in plan.
- GenerationService: stage, render, copy, safe publish, record evidence, failure recovery, cancellation; consume exact immutable package not a changing active pointer.
- VerificationService: preflight and execute authorized, bounded steps; capture command args, environment versions, times, status and redacted output; certify only complete policy matrix.
- OS adapters: path safety and exclusive publish, app-data location, subprocess process-tree control, runtime tests and Git.

Expose typed return structures and stable error categories rather than arbitrary exception strings. All domains know IDs, invariants and outcomes; SQL implementation details remain below repository layer.

## 5. Persistence and integrity
Two independent database files. See docs/DATABASE-DESIGN.md and db/. No references to live library records that application history needs to resolve; retain historical identity/version/package digest. Library version IDs are internal; portable identity is key + semantic version + digest. Every version stores its own complete entry records including raw source/assets and control files. No dedup, delta chains or external authoritative files. Directory and file inventories are queryable without BLOB data. Installed manifest/schema are exact entry bytes; identity columns are validated derived indexes, not independent editable metadata. Content is immutable after sealing; only lifecycle records (verification, certification and activation) can change. No active version accepted without complete evidence and owner activation.

## 6. Workflows
### Import
Preflight read-only source; reject unsupported entry types, malicious paths, case collisions, huge/unreasonable archives and invalid/unknown contract. Verify package structure; enumerate snapshot once and hash exact bytes. Begin library transaction; insert identity if absent, unsealed version, all entries; verify contents and canonical package digest; seal; commit. Failure rolls back all. Import never activates or executes scripts. Reject version conflicts; never overwrite existing version even if label matches. An identical reimport may be reported as already present but must not mutate it.

### Verify and activate
Generate disposable sample cases via the same planner and renderer using an explicitly selected unverified version in test mode only. Tests run in isolated subprocesses after authorization. Record individual evidence for each required platform and policy; no certificate based on one platform only. Certification requires passed checks and owner approval to certify; a distinct explicit activation selects default. Never silently activate an import. Revocation/deletion, if needed, first deactivate; remove certificate and its evidence links explicitly; underlying valid verification records retained until version deletion. Re-certification requires policy-compatible new evidence. Use owner-visible reason and record operation history. Normal generation uses certified compatible version, active by default; explicit inactive certified version allowed. Check integrity and prerequisites at generation time.

### Generate
1. Resolve setup to exact version; validate destination and prerequisites; display/return plan without writes until generation is authorized.
2. Insert operational job, create unique sibling staging directory under approved parent. Snapshot read transaction provides consistent package. Validate each entry hash/digest before rendering. Destination must not exist; reject traversal, symlinks/reparse escapes, source/library overlap, unsafe/reserved names and all output collisions.
3. Render declared UTF-8 templates only; copy others byte-for-byte. Include/exclude rules are declarative. Do not execute anything while materializing. Add provenance and resolved non-secret setup, baseline docs and tests from package. Preserve portable executable mode where supported.
4. Run the approved generation checks with bounded time and output. Collect each check's status and reason. Missing executables and incompatible runtimes are blocked checks. A blueprint targeting a different host can be rendered here, with its generation checks marked skipped. A failed, blocked or skipped check pauses publication for an explicit decision. The job keeps its stage and exact check report across restarts. The operation journal binds the review digest to the destination, staged file inventory and evidence. Resolve the same review in the GUI or CLI by accepting all reported warnings or cancelling the staged project.
5. Optional local Git init and commit only in staged root, respecting user settings and local identity; no global changes/hooks/remote operations. Missing identity is an actionable preflight failure if commit requested.
6. Revalidate the staged inventory and publish using a same-filesystem no-replace directory rename (Windows no-clobber rename; Linux no-replace primitive such as renameat2 RENAME_NOREPLACE). Acceptance of check warnings applies to that inventory and the recorded results. It cannot bypass path, integrity or no-overwrite guarantees. Record the accepted check IDs and statuses in the publication result. Disk/database cannot share a transaction. Use the job and stage journals to reconcile a rename followed by a database failure. Cancellation is effective before publication.

### Export / compare / backup
Export to new destination, with drop-in directory or standard ZIP. Validate safe names/hashes before materialization; write temp archive and publish no-clobber. Compare path/kind/hash/mode inventories and fetch changed text on demand; no full extraction needed. Preserve raw files incl hidden ones, empty dirs, bytes, line endings; support only portable regular entries and documented mode semantics. See blueprint specification for export fidelity. SQLite backups use online backup API; never blindly copy active WAL DBs. Restore verified candidate under exclusive app/CLI maintenance lock; no partial replacement of both databases. A backup is separate archival material, not live parallel data.

## 7. Interfaces and concrete designs
- docs/GUI-DESIGN.md: desktop screens, wizard, progress and recovery.
- docs/CLI-SPECIFICATION.md: commands, authorization, response contract.
- docs/blueprint-development/BLUEPRINT-SPECIFICATION.md: declarative package contract, rendering and hash rules.
- docs/schemas/: JSON contracts consumed by both interfaces.
- docs/blueprint-development/BLUEPRINT-DEVELOPER-GUIDE.md: initial Tkinter requirements; future blueprint procedure.
- docs/SECURITY.md: threat model and boundaries.
- docs/TESTING.md: acceptance and verification.

## 8. Deployment and change
Source and standalone packages for Windows/Linux; build separately per OS and smoke-test installed artifact. Use platform data directory for writable databases, not executable installation directory. Project db/ files are pristine design-time seeds; migration SQL/rebuilder is source of truth for schema, not a live development database. Source runs may use an explicit --data-dir pointing to a disposable path; never silently modify provided seeds. Release packaging may bundle schema SQL (preferred), no production blueprint necessary for application startup. Initial blueprint release is separately importable/certifiable from a reviewed source package in development. App can launch even on a bad/missing library and expose recovery. See docs/OPERATIONS.md.

## 9. Deliberate design choices
Single-library source of truth, independent operational database; strict SQL and no ORM; JSON schema and restricted template interpreter; separate build subprocesses; no-replace publish; lazy blueprint discovery. Details are proposals within approved objectives; validate prerequisites and document any material necessary adjustment before proceeding. No change to owner decisions by default.
