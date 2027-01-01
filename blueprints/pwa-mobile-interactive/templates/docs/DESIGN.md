# Application design

A tool or session group controls the compact navigation inside the bench. Wider displays reveal all views and a side panel. The main stage redraws in place when the active tool inputs change. Curve Plot and Area Grid expose independent input descriptors and pure calculations. The result area has a text equivalent independently of the SVG.

The reusable layout patterns are drawn from Chord Room. The interface, icons, demonstration features and application modules were authored for this starter.

## Modules and local data

`application.mjs` owns the view and event bindings. `shell.mjs` binds the ABS palette adapter, application preferences, and PWA shell. `scope.mjs`, `pwa.mjs`, and `build/` own deployment identity, installation, offline resources, and updates.

The session document uses format `abs-mobile-tools`, version 1. It holds an active tool ID, each tool?s normalized inputs, and up to 40 snapshots storing their tool ID, inputs, and Unix milliseconds. Loading a snapshot restores its configuration. Curve Plot samples a quadratic from ?1 to 1. Area Grid multiplies columns by rows and draws cells to scale. Chart guides are an application preference. A confirmed import replaces both tools? settings and history together.

Data and preferences use separate localStorage keys scoped by the stable slug and full deployment root URL. Writes are synchronous and update the in-memory model only after successful persistence. JSON transfer is unencrypted and stays on the device. Browser settings, eviction, or a port or mount change can make data unavailable. Use one editing tab at a time because concurrent tabs keep separate in-memory copies. Export backups before clearing browser data or moving to another deployment.
