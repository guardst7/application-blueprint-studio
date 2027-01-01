# PWA – Interactive Workspace 1.1.0

This contract-v1 blueprint builds a static workspace with overview, data management, controls, settings and about pages. Its browser runtime uses HTML, CSS, JavaScript modules, native dialogs, localStorage and a service worker. Develop on Windows or Linux using Node.js 22+ on PATH. The generation check builds the release in memory and runs the Node test suite without writing to the staged project.

Build and import the ZIP from the ABS checkout:

```powershell
$env:PYTHONPATH = 'src'
.venv\Scripts\python.exe scripts/build_pwa_blueprint.py --output artifacts/blueprints/pwa-interactive-workspace-1.1.0.zip
.venv\Scripts\python.exe -m application_blueprint_studio --data-dir db blueprint import --source artifacts/blueprints/pwa-interactive-workspace-1.1.0.zip
```

Choose the imported version in New Project or pin `blueprint_version` in a CLI setup. Use [the setup example](examples/default.json) with an existing writable absolute repository parent. All eight library discovery fields are supplied at package root. The options schema is empty. The standard project name, slug, description and version set the app identity, branding and About content. The selected project license renders into the generated project.

[Palette inventory](templates/docs/PALETTES.md) · [Generated developer guide](templates/docs/DESIGN.md) · [Generated operations guide](templates/docs/OPERATIONS.md)
