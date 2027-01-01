# Blueprint changelog

## 1.1.0

Apply the generated palette bundle. Projects with multiple imported palettes can switch palettes and persist the selection. Projects with zero or one use a fixed palette.

## 1.0.2

Builds declare an explicit manifest ID derived from the project slug and canonical deployment path. The ID matches the previous launch URL identity at that path and stays fixed when the launch URL changes.

## 1.0.1

Cold offline links to pages such as `#settings` now load the cached application shell and open the requested page. The service worker ignores the fragment when looking up the shell.

## 1.0.0

Introduces the workspace, record management and control examples, six switchable themes, portable static builds and scope-specific offline installation and updates.
