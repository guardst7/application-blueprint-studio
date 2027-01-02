# Verification and release acceptance
Test actual implementation, not merely asserted behavior. Record commands, exit codes, versions, OS, artifacts, input/output checksums and status. Required tests cannot be skipped or faked. Use standard unittest or approved equivalent. Test in disposable directories/databases, never owner projects. Automated deterministic checks precede AI review.

| Gate | Test evidence | Requirements |
|---|---|---|
| Core startup / isolation | CLI on Linux no DISPLAY; GUI desktop; import no Tk in CLI; empty, missing, corrupt library; wrong DB identity; source/packaged startup with library removed | FR-01,02,11,16 NFR-01,04 |
| DB lifecycle | foreign keys enabled all connections; strict/JSON, invalid FK and duplicate paths; interrupted import rollback; immutable entries; same-version certification; active deletion blocked; migration upgrade/failure; lock/busy; backup/restore while safe; no cross-DB sync | FR-03,06,10,11 NFR-01,08 |
| Package contract | schema validation and unknown fields, unsupported contract, default resolution, safe paths, byte limits, raw binary/UTF-8/CRLF/hidden files and empty dirs; export/import hash round-trip; no BLOB retrieval in list; compare rename vs changes | FR-03,04,05,14 NFR-01,05 |
| Rendering / project generation | deterministic tracked files, validation and conditional rules, missing tools, separate check outcomes, explicit review and cancellation through GUI and CLI, preservation across recovery, stale review/stage rejection, no overwrite, crash after publish recovery | FR-07,08,10 NFR-02,05,07 |
| Authorization/security | ZIP traversal/drive/UNC/ADS/device/reparse/symlink, malicious archives, size quotas, malformed JSON, no shell, unapproved execution, timeout/tree cleanup, redaction, no auto net/install, Git author missing, no remote | FR-03,09,12 NFR-02 |
| CLI contract | JSON parsable single result, stable exit codes incl errors, all operations headless; CLI/GUI equivalent plan/defaults; no mutation on plan | FR-02,07,14 NFR-05,07 |
| GUI | native Windows and Linux launches, wizard back/next/load/save/profile validation; library tree/preview/compare; progress/worker cancellation; confirmation and recovery; resize, keyboard focus, readable themes; no GUI freeze | FR-01,04,07,11,12 NFR-06 |
| First blueprint | generate with actual default + variant; compile/tests, settings restart, SQLite migration+CRUD, import/export + invalid transaction, navigation/themes, log viewer, About, diagnostics, app independent after ABS absent; source launch and packaged smoke on Windows and Linux | FR-15,16 NFR-03,04,09,10 |
| Extension | synthetic manifest/fixtures discover in wizard/CLI; parameterized output verified without touching core; developer walkthrough completeness; do not add second production blueprint | FR-14 NFR-03 |
| Distribution | reproducible dependency inputs, license scan/inventory, native build and package smoke, no database server, docs commands checked; source and packaged runs | FR-16 NFR-04,09,10 |

## Database verification delivered
db/verify_databases.py opens copies, checks integrity, foreign keys, IDs, migration checksums, selected constraints, binary retrieval and rollback. This is schema smoke validation only, not all gates above. Runtime tests must add negative cases and actual round trips with application APIs.

## Test organization and reporting
unit: domain/schema/planning/hash/canonicalization; integration: real SQLite/transactions/import/export/generation, safe process and OS adapters; contract: fixtures and CLI; security: traversal/permissions/injection/resource limits; smoke: native Tk, packaged executables and generated application. Tests must pass before merging owner-approved changes. CI may use headless GUI substitutes only for supplemental tests; native display and package smoke remain required. Use fixtures with no actual credentials. Test logs should be bounded and redact sensitive environment data. 
Report each ID as PASS, FAIL, BLOCKED or justified N/A; required native checks cannot be N/A. Capture failed checks and remediation. Certify installed package on exact digest/policy only with complete native evidence. Successful generation checks establish starter ready in that host, not universal cross-platform behavior. Owner performs final acceptance separately from test status.
