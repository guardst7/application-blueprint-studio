# Mobile PWA design notes

## Basic Mobile

Say-It-Here at `47914c9` organizes its small-screen utility around a compact masthead, persistent page choices, task-specific panels, and modal editing and history. Its CSS uses a sticky mobile navigation, safe-area padding, short-screen wrapping, and wider task columns. Its forms use native controls, keyboard entry, and focusable dialogs. The source separates phrase and session data from output and installation concerns. Those boundaries informed the starter’s records module, card layout, and grouped settings.

Take-My-Meds at `8565f3a` puts persistent touch navigation at the bottom of a constrained content area. Its list cards stack their actions on narrow screens. Native forms, filter controls, confirmation dialogs, and settings cards govern editing and import. Its IndexedDB and validated backup flow informed the starter’s restore sequence. The starter uses one bounded localStorage document for records. Its data volume and synchronous update flow fit that storage mechanism.

Both reference repositories separate static builds and service-worker resources from their business models. Their Node tests cover domain and web behavior. Basic Mobile adopts the compact utility structure, safe-area handling, and a persistent bottom bar. Home gives counts and recent records. Records offers search, completion filters and CRUD. Settings groups data transfer, appearance and application status. Desktop expands settings into columns and caps the content width. The starter uses generic titles, notes, and completion status.

## Interactive Mobile

Chord Room at `6f0c01e` places its navigation within the workbench above the active tool. Its source exposes grouped choices at narrow widths and direct tool tabs on larger screens. A primary graphical stage leads each tool. Controls and related readings follow the display, with a separate support area beside it on wider layouts. The responsive stylesheet also adjusts dense graphical views for portrait. It uses labelled browser controls, dialogs, accessible graphical context, on-device session state and independent modules. Its static build includes a manifest, worker and standalone icons, with Node tests for tool behavior.

Interactive Mobile applies that organization to Curve Plot and Area Grid. Tool descriptors keep control domains and calculations independent. The DOM redraws the SVG and text result in place. At narrow widths, Tools and Session group the four destinations. On desktop, the destinations are direct buttons and session actions sit beside the instrument. History stores input snapshots and lets the user reopen one directly in its source tool. The application uses generic mathematical operations for its demonstrations.

## Shared implementation

Both blueprints include their own copies of the ABS PWA builder, deployment namespace, service-worker lifecycle, launcher and palette adapter. They use relative asset URLs, explicit manifest identity, content-verified release caches, versioned localStorage documents, and validated JSON replacement with confirmation. The Interactive Mobile chart checks the contrast of optional graph inks against its surface. The basic cards and tool bench share semantic styling conventions, with separate navigation and layout rules.

The existing Interactive Workspace blueprint was the technical reference for ABS packaging and PWA lifecycle. It exposes multiple workspace pages and persistent panels. The new record utility uses a utility bar and one page stack. The new tool bench switches instruments within its main stage and keeps a compact session summary beside or beneath it.
