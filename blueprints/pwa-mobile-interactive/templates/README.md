# {{ project.name | html_text }}

{{ project.description | html_text }}

Install Node.js 22 or newer. Run `launch-windows.bat` on Windows or `./launch-linux.sh` on Linux and open the localhost URL printed by the launcher. The launchers accept a port and an optional preview mount. No npm install or ABS process is needed.

Run `node --test tests/application.test.mjs` for tests. Run `node build/build.mjs /` for an origin-root production build or specify the exact repository or nested mount with a trailing slash. Publish the printed release directory on HTTPS.

See [Design](docs/DESIGN.md), [Operations](docs/OPERATIONS.md), [Palettes](docs/PALETTES.md), and [Licenses](docs/LICENSES.md).
