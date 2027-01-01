# Application design

The home overview has a recent record list and summary. A persistent bottom navigation switches between three compact utility pages. Larger displays widen the content only to the shell limit and give settings useful columns. Native dialogs handle record detail, editing, deletion confirmation, and replacement imports.

The reusable layout patterns are drawn from Say-It-Here and Take-My-Meds. The interface, icons, demonstration features and application modules were authored for this starter.

## Modules and local data

`application.mjs` owns the view and event bindings. `shell.mjs` binds the ABS palette adapter, application preferences, and PWA shell. `scope.mjs`, `pwa.mjs`, and `build/` own deployment identity, installation, offline resources, and updates.

The records document uses format `abs-mobile-records`, version 1. Each entry has a stable `id`, `title` (100 characters), `notes` (1,000 characters), boolean `done`, and `updated` as Unix milliseconds. The list is bounded to 300 records. Filtering matches title and notes case-insensitively. Home can hide completed records independently from the Records page. A validated import replaces only the records after confirmation.

Data and preferences use separate localStorage keys scoped by the stable slug and full deployment root URL. Writes are synchronous and update the in-memory model only after successful persistence. JSON transfer is unencrypted and stays on the device. Browser settings, eviction, or a port or mount change can make data unavailable. Use one editing tab at a time because concurrent tabs keep separate in-memory copies. Export backups before clearing browser data or moving to another deployment.
