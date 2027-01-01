# Blueprint acceptance checklist
For each item, record PASS/FAIL/BLOCKED/NOT APPLICABLE (only when justified and not mandatory), evidence, platform, version/digest, policy version. Never mark certified while required item is blocked.

- [ ] Approved scope, independently functional reference app, complete English guide and license inventory.
- [ ] Manifest/options schema strict validation; correct identity/version/contract, clear defaults and target prerequisites.
- [ ] Every file/dir portable, no secrets, unsafe links, caches, unsupported path names or unresolved variables.
- [ ] Import atomic; duplicate version blocked; immutable stored bytes; checked digest; export/reimport equivalent portable entries.
- [ ] Tree/file inventory and compare work without writing temporary blueprint to disk (selected preview may read BLOB).
- [ ] New blueprint appears in CLI and generic wizard from manifest without engine special case.
- [ ] Default and representative option variant generate identical expected structure, safe literal substitutions and deterministic tracked bytes.
- [ ] Build/import/compile checks and unit/integration tests pass for every required host; actual native UI and package checks where applicable.
- [ ] Required functionality independently exercised; no placeholder/no-op controls; successful restart and data persistence.
- [ ] Missing SDK/blocked check, invalid options, dependency incompatibility, timeout and cancellation failures honest and recoverable.
- [ ] Generated app works after ABS/library removed; generated data separate; no runtime dependence.
- [ ] Applicable UI blueprints pass the [palette authoring verification](PALETTE-AUTHORING-STANDARD.md#verification).
- [ ] Existing ABS and other blueprint regression tests pass. App starts with all installed blueprints absent/invalid.
- [ ] Per-platform verification evidence tied to exact hash/policy, owner certification authorization, separate activation. Release notes and verified archive ready.
