# {{ project.name | html_text }}

{{ project.description | html_text }}

Requires Node.js 22+ on PATH to build, test or run locally. Open the URL printed by the launcher in a modern browser. No npm installation is required.

| Task | Command from the project root |
| --- | --- |
| Start on Windows | `launch-windows.bat` from Command Prompt or `.\launch-windows.bat` from PowerShell |
| Start on Linux | `./launch-linux.sh` or `sh launch-linux.sh` |
| Start from Node | `node build/serve.mjs` |
| Try a subdirectory locally | `node build/serve.mjs 8080 /preview/workspace/` |
| Build | `node build/build.mjs` |
| Test | `node --test tests/workspace.test.mjs` |

The launcher builds and serves on loopback. Open `http://127.0.0.1:8080/` by default. Deploy the contents of the printed `dist/<release>/` directory to a static host. Read [operations](docs/OPERATIONS.md) for MIME types, secure contexts, caching and release rollout.

The app includes Workspace, Data management, Controls, Settings and About. See [development patterns](docs/DESIGN.md), [color schemes](docs/PALETTES.md) and [agent instructions](AGENTS.md).
