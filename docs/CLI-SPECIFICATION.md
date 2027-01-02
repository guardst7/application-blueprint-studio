# Headless CLI contract (v1 planned)

Executable name `abs-studio`; source equivalent `python -m application_blueprint_studio`. Explicit `gui` launches Tk. All other commands headless, even without DISPLAY. Use argparse; global `--data-dir PATH`, `--json` and `--version`. All file destinations must be explicit or derived from validated setup. JSON mode never prompts. Standard output one JSON object; diagnostics to stderr (or bounded result diagnostics). Human mode may format same result; destructive/executable operations require explicit flags in both modes.

| Command after abs-studio | Purpose |
|---|---|
| gui | desktop interface |
| doctor | check Python/Tk/SQLite, dirs, database state, external tools; no mutation |
| blueprint list | available versions, digest, compatibility and lifecycle |
| blueprint metadata show --id KEY | all editable discovery fields for one blueprint |
| blueprint metadata update --id KEY [--name TEXT] [--description TEXT] [--category NAME] [--technology NAME] [--platform NAME] [--keyword TEXT] [--generation-instructions TEXT] [--prerequisites TEXT] | update supplied values; repeat technology/platform/keyword options for multiple values |
| blueprint metadata clear --id KEY --field FIELD | clear selected text fields or associations without deleting the blueprint |
| blueprint metadata search [--query TEXT] [--category NAME] [--technology NAME] [--platform NAME] [--keyword TEXT] | combine case-insensitive text search and exact filters, returning full metadata |
| blueprint metadata catalog --kind category|technology|platform|keyword [--operation list|add|rename|remove] [--name NAME] [--new-name NAME] | maintain shared lookup values |
| blueprint metadata associate --id KEY --kind technology|platform|keyword --name LABEL [--remove] | add or remove one lookup assignment; `--keyword` in metadata update also creates or reuses a keyword |
| blueprint show --id KEY --version VER [--files] | metadata/inventory; no content load for inventory |
| blueprint inspect --id KEY --version VER --path REL | selected file preview/metadata, bounded |
| blueprint validate --source PATH | validate directory/ZIP without installation/execution |
| blueprint import --source PATH [--expected-digest SHA256] [--metadata-resolution CHOICE] [--expected-metadata-review REVIEW] | atomic installation with optional resolution of discovery metadata differences |
| blueprint export --id KEY --version VER --output PATH [--format directory|zip] | detached portable export, no overwrite |
| blueprint compare --id KEY --from VER --to VER | file inventory differences; optional selected text diff |
| blueprint verify --id KEY --version VER --allow-execute | generate sample cases and run authorized verification on current host; record evidence |
| blueprint certify --id KEY --version VER --confirm | certify only full passing platform/policy evidence; operator identity required (explicit or validated configured identity) |
| blueprint activate --id KEY --version VER --confirm | select certified version; rollback is same command selecting older certified version |
| blueprint deactivate --id KEY --confirm | clear active version |
| blueprint delete --id KEY --version VER --confirm | delete inactive version after confirmation |
| palette list | list installed IDs and token metadata |
| palette search --query TEXT | search palette IDs, metadata, role names and hex values |
| palette show --id ID | show complete token metadata and asset inventory |
| palette import --source DIR | validate and import one package directory |
| palette update --id ID --source DIR | replace one package while retaining its ID |
| palette remove --id ID --confirm | remove an installed palette and its assets |
| project plan --config PATH [--palette ID ...] [--default-palette ID] | validate, resolve and preview outputs and prerequisites |
| project create --config PATH [--palette ID ...] [--default-palette ID] --allow-execute | stage and check the project, then publish or return a review |
| project publish --job ID --review DIGEST --confirm | accept the reported check warnings and publish the reviewed stage |
| project cancel --job ID --review DIGEST --confirm | cancel the reviewed generation and remove its owned stage |
| history list [--status STATUS] | recent generation jobs |
| history show --job ID | job details and evidence |
| database backup --database application|blueprints --output PATH | consistent backup to new path |
| database restore --database application|blueprints --source PATH --confirm | verified authorized recovery, maintenance lock |
| database check --database application|blueprints | identity, migrations, integrity, FKs, library checksums |
| database initialize --database application|blueprints --confirm | explicitly create missing DB; no overwrite |

`--allow-execute` authorizes reviewed required commands in selected blueprint (not arbitrary extra steps, network, installs or remote Git). CLI preflight fails if command missing/incompatible. `--confirm` authorizes named operation; never use implicit yes in JSON mode. Git init/commit only from explicit true values; no global config or remote. No command silently migrates or restores an incompatible DB; ordinary supported numbered migration can occur only with documented maintenance policy/backup and notification, not changing project files.

Discovery example: `abs-studio --json blueprint metadata search --query desktop --category "Desktop App" --technology Python`. The machine-readable `data.blueprints` array includes the blueprint identifier and all metadata fields, including generation instructions and prerequisites. Catalog values are available with `blueprint metadata catalog --kind keyword` (or the other three kinds); `--category`, `--technology`, `--platform`, and `--keyword` filters resolve normalized lookup labels. Individual assignments can be managed with `blueprint metadata associate`.

When a project setup omits `blueprint_version`, `project plan` and `project create` resolve the highest installed version by numeric major, minor, and patch order. A supplied version must match an installed version exactly. A supplied `expected_digest` must match the resolved package. Use the pinned setup from the reviewed plan when creating that exact project. `blueprint list` continues to report every installed version.

### Review generation checks

Planning lists commands and missing tools without starting them. Create publishes automatically if all generation checks pass. Otherwise it returns exit code 3, `status: "review-required"` and `data.verification: "review-required"`. No project has been published. Read `data.checks` for each check's `id`, `status`, output, exit code, duration and truncation flag. Warnings include a stable `reason` and a readable `message`. Statuses are `passed`, `failed`, `blocked` or `skipped`. For example, a missing executable blocks its checks, a test that exits nonzero fails, and generating for a blueprint that does not support the current host skips its checks.

Pass `data.job_id` and `data.review` unchanged when accepting or cancelling the review. The review persists across invocations and is also available under `history show --job ID`. Publishing validates the original stage and destination and reuses the recorded results. A successful publication returns `data.verification: "warnings"`, `data.published: true` and `data.accepted_checks` containing the accepted IDs and statuses. A successful `project cancel` returns zero with `status: "cancelled"`. A changed or occupied destination and a modified staged tree prevent publication.

```text
abs-studio --json project create --config setup.json --allow-execute
abs-studio --json project publish --job JOB_ID --review REVIEW_DIGEST --confirm
```

## Review metadata during import

Run the ordinary import command for a package directory or ZIP.

```text
abs-studio blueprint import --source ./package.zip
abs-studio --json blueprint import --source ./package.zip
```

Both forms install the version immediately when there is no metadata conflict. If a supplied value differs for an installed blueprint, the command exits with code 4 and diagnostic `metadata-conflict`. The library and catalogs stay unchanged. Human output prints the comparison to stderr. JSON output places it at `data.metadata_comparison` and reports `status: "failed"`.

The comparison includes `blueprint_id`, `blueprint_name`, `version`, package `digest`, `changed_fields`, a `review` token, and `fields`. Each of the eight named field entries includes its `existing` and effective `incoming` value and a `status` of `changed`, `unchanged`, or `omitted`. An omitted value shows the existing value on both sides. A supplied catalog field also includes `added` and `removed` arrays with the names affected. Text, JSON `null`, and arrays retain their types.

After reviewing a conflict, run the same command with one explicit resolution. Substitute the reported `review` value for `REVIEW_TOKEN`.

```text
abs-studio blueprint import --source ./package.zip --metadata-resolution keep-existing --expected-metadata-review REVIEW_TOKEN
abs-studio --json blueprint import --source ./package.zip --metadata-resolution overwrite --expected-metadata-review REVIEW_TOKEN
```

Choose `keep-existing` to preserve the installed metadata or `overwrite` to apply the supplied values. Omitted fields remain as they were. To cancel a conflict, end the operation without retrying. For an automated review flow, read `data.metadata_comparison.review` and pass it unchanged after the caller selects a resolution. This optional pin checks both the package and installed values under the same write transaction used for import. If the comparison changed, exit code 4 and diagnostic `metadata-review-changed` require another review. An explicit resolution supplied without a token applies to the values present when that command runs.

## Machine response
All headless commands in JSON mode emit one object:
```json
{"contract_version":1,"command":"project plan","status":"succeeded","code":0,"message":"Plan validated","operation_id":null,"data":{},"diagnostics":[]}
```
Status values include succeeded, failed, blocked, cancelled, interrupted and review-required. Diagnostics include severity, code and message, with an optional field, path or check_id. They exclude secrets. The plan includes the exact version and digest, resolved non-secret setup, destination, ordered actions and prerequisites. The create result includes the job ID, destination, verification status and check results. The JSON code equals the process exit code.

| Exit | Meaning |
|---|---|
| 0 | requested operation completed (for create: published and required host checks passed) |
| 2 | malformed input, schema/argument/path validation |
| 3 | unsupported or incompatible operation, blocked verification, or generation check review required |
| 4 | metadata conflict or stale comparison, existing destination/version, busy/locked library |
| 5 | database/integrity/internal I/O failure |
| 6 | execution/build/test failed |
| 7 | cancelled/interrupted (no successful publication claimed) |
| 8 | authorization missing |

Example: `abs-studio --json project create --config setup.json --allow-execute`. LLM reads result, does not infer success from partial output. Before retrying, consult plan/history and repair error; never automatically overwrite.
