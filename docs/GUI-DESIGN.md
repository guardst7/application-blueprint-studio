# GUI design — Tkinter / ttk

## Principles
Practical desktop workspace, native controls and responsive/resizable layouts. No browser dependency, no decorative controls without behavior. Reuse common component styles, menus, keyboard shortcuts, accessible labels, status text, visible focus, scrollable content and sensible DPI support. English interface. Support light/dark/system preference; system detection is best effort with explicit fallback. GUI never runs SQL, long build work or blocking process waits on Tk main thread.

## Navigation
- Home: New Project, recent generation outcomes, blueprint library availability; if no installed blueprint, actionable import instruction.
- New Project: multi-step wizard (below).
- Blueprint Library: list identity/version, status, platform, compatibility; filter/search; default version and certification/evidence; file tree/lazy content preview; compare; import/export; verify/certify/activate/deactivate/delete.
- Setup Profiles: reusable non-secret setup metadata, open/save/export/delete with confirmation.
- Generation History: filters, job details, result, diagnostic output, project location, copy exact command/provenance; show unavailable path rather than recreate.
- Settings: data/project paths, style, explicit limits and verification options, backup/restore; no changes silently affect existing projects.
- Help/About: version, licenses, runtime info, developer docs, copy diagnostics without secrets.

## Wizard
| Step | Data/actions |
|---|---|
| 1 Blueprint | List certified compatible versions, default active; display unavailable/backlog separately via docs, not selectable. |
| 2 Project | Name, slug, compatible language identifier, author, description, version, SPDX license choice, existing approved repository parent; validate as typed. |
| 3 Platform / features | Target platforms from manifest, schema-driven controls for options; show dependency and constraints; mandatory features displayed as fixed. |
| 4 Review | Exact destination, selected version/digest, resolved settings, planned files/verification, Git options, prerequisites, warnings. Save JSON/profile and exact CLI command. Dry-run performs no writes beyond explicitly saving profile. |
| 5 Generate | Explicit authorization; async progress and cancel until publication; show current operation and stable error, optional redacted log. |
| 6 Result | Ready only if checks pass; open generated folder or copy command; if blocked/failed explain fix/retry and disposition of owned stage. |

Both GUI and CLI use the same schema/default rules, plan and services. No per-blueprint hardcoded controls: generic supported JSON Schema subset maps string/text, enum/select, boolean/checkbox, integer/number numeric input, arrays of enum/multi-select, nested object/group (specification). Unsupported forms may use validated JSON editor only if documented; never quietly ignore constraints.

## Library workflows
Import opens directory/archive picker, shows preflight errors and summary before commit. Preview new identity/version/digest and file count; import does not execute code, certify or activate. Export chooses new path, no overwrite; optional archive. Compare shows added/deleted/modified kind/hash/mode, text diff on selected file. Verify shows exact blueprint, trusted commands and host, authorization, timeouts, platform coverage. Certification shows unmet requirements and blocks approval until all passed. Activate is distinct explicit action. Delete only inactive version; display consequence (history retains identity but cannot regenerate removed content), require backup recommendation and confirmation.

## Threading and recovery
One Tk main thread; worker per active task (or bounded worker queue), separate DB connections; deliver structured messages through queue and root.after; disable conflicting actions while writing, let reads operate when safe. Cancellation token, bounded child-process shutdown and no destructive cleanup of unowned directories. Main window close with active work requests orderly cancel or keeps running. On restart reconcile jobs and offer stage diagnostics. If library DB is missing/invalid, normal navigation and recovery work; no generation. Settings/history unavailable when operational store fails, but provide read-only degraded help/recovery without modifying original.
