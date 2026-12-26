# Application Blueprint Studio
## UI/UX Redesign and Startup Experience — Feature Enhancement Design

| Document field | Value |
|---|---|
| Feature | UI/UX redesign and startup experience |
| Date | 2026-12-26 |
| Status | Proposed design, for owner review and implementation |
| Scope | Existing Windows and Linux desktop application |

## 1. Purpose

Make Application Blueprint Studio an intuitive, polished, professional desktop application focused on creating applications from reusable blueprints.

The current landing screen exposes database initialization and recovery alongside ordinary user tasks. It requires the user to understand internal storage administration before using the application. The visual presentation, organization, terminology, and interaction flow also need improvement.

This enhancement addresses those problems as a coherent redesign, rather than a collection of cosmetic changes.

## 2. Objectives

- A fresh installation opens into a usable workspace without manual database initialization.
- The home screen clearly communicates the primary actions: create a project, access existing projects, and browse or import blueprints.
- Every functional screen follows a consistent visual and interaction standard.
- Administrative operations are available but separated from ordinary project workflows.
- Existing application capabilities, data, and blueprint architecture are preserved.
- The application remains a native desktop application compatible with its existing Windows and Linux launchers.

## 3. Scope and constraints

### 3.1 In scope

- Automatic first-run database initialization and safe startup handling.
- Main window, navigation, workspace, screen layouts, dialogs, feedback, and visual polish.
- Project creation and management, Blueprint Library, Setup Profiles, Generation History, Settings, and Help presentation.
- Relocation of database management, backup, restore, and diagnostic functions already supported by the application.
- Light and dark theme support with a consistent appearance.
- Regression testing and updates to relevant design and user documentation.

### 3.2 Out of scope

- Replacing the existing desktop technology stack or introducing a web application.
- Consolidating the two databases, changing their ownership of data, or redesigning the database schemas.
- Changing the blueprint package format, validation contract, import/export semantics, versioning model, or generation engine.
- Changing existing project definition or setup profile contracts.
- Adding an installer, new external services, telemetry, authentication, or unrelated features.
- Rewriting working domain logic solely to accommodate a visual change.
- Automatically importing a blueprint, creating a project, or generating files without a user action.
- Destructive data repair, reset, or replacement without deliberate user authorization.

Retain existing application capabilities and safety controls. Where an existing capability or contract differs from the assumptions in this document, inspect the actual implementation and resolve the discrepancy before changing behavior. Do not invent a new capability merely to fill a proposed screen.

## 4. Architecture and data ownership

The existing persistence design is retained.

| Component | Responsibility |
|---|---|
| `application.db` | Application-managed operational data, such as settings, projects, setup profiles and generation history. Preserve the actual existing schema and responsibilities. |
| `blueprints.db` | Application-managed runtime blueprint library, including imported blueprint content and its existing version and validation metadata. Preserve the actual existing schema and responsibilities. |
| Portable blueprint packages | Distributable source artifacts that may be maintained outside either runtime database and imported into the Blueprint Library. |

The portable package is an import source, not a second live runtime library. Once imported, the application continues to use the database-managed blueprint through the existing services. Import and export continue to use the existing supported format and validations.

The redesign must use existing business services, repositories, validation rules, and generation contracts wherever possible. Presentation code must not duplicate database or generation logic.

## 5. Application startup and database lifecycle

### 5.1 Normal startup

Database initialization is an application responsibility, not a normal user action.

At startup, before presenting the ordinary workspace, the application shall:

1. Resolve the existing configured application data directory using the current platform-specific rules.
2. Determine the state of the required databases using the existing lifecycle and integrity facilities.
3. On a positively identified first run, initialize the required missing databases using the current supported initialization procedure and packaged database resources.
4. Open and validate existing databases without replacing their content.
5. Apply required, supported migrations safely, using the existing migration infrastructure and appropriate transactional or backup safeguards.
6. Open the workspace when required services are ready.

This behavior belongs in the application's startup path, not solely in a launcher script. Both the Windows and Linux launchers must benefit from the same behavior. Normal startup must not require administrator privileges or a manual database command under an ordinarily writable user data directory.

If startup takes perceptible time, show brief, meaningful progress without requiring clicks.

### 5.2 Startup states

| Condition | Required behavior |
|---|---|
| Confirmed fresh data directory | Automatically create and initialize the required databases; proceed to the workspace. |
| Both databases healthy and current | Open them and proceed without initializing again. |
| Existing databases require a supported migration | Safely migrate; preserve records and report any migration failure. |
| Initialization is interrupted | Detect incomplete initialization; allow a safe, recoverable retry only when it cannot overwrite existing user data. |
| One database is unexpectedly missing | Do not silently create a replacement for previously existing data; present a clear recovery path. |
| Both databases are missing but evidence of previous use exists | Treat as a recovery condition, not a fresh installation. |
| Corrupt, incompatible, or inaccessible database | Report the actual problem, preserve existing files, offer applicable recovery options, and do not report startup success. |
| Data directory is unwritable | Explain the problem and provide an appropriate way to resolve it; do not silently redirect storage. |

First-run detection must distinguish a genuinely new installation from unexpected data loss. Reuse an established lifecycle mechanism if one exists. If no reliable detection is possible, treat ambiguous cases conservatively and resolve the design with the owner before implementing an unsafe fallback.

Initialization must be idempotent from the user's perspective: repeated launches must neither reset databases nor introduce duplicate initialized records.

### 5.3 Recovery and administration

Expose supported database administration through **Settings → Administration → Data Management**. When startup cannot reach Settings, present a dedicated recovery dialog or screen with access to the relevant recovery functionality.

Administrative actions may include database status, integrity checks, backup, restore, recovery, and explicit initialization where the existing application supports them.

- Clearly distinguish the two databases and their respective status.
- Explain the consequences of initialization, restoration, or any destructive operation before execution.
- Never overwrite existing user data as part of routine initialization.
- Require explicit confirmation for restorative or destructive actions, using existing safety mechanisms.
- Preserve access to applicable recovery actions even when ordinary database-backed screens are unavailable.
- Show meaningful success or failure feedback without exposing sensitive information.

Do not display database initialization, backup, recovery, raw database paths, or diagnostics as ordinary Home actions. A genuine startup failure may interrupt normal use with an appropriate recovery experience. Do not hide important failures.

## 6. Information architecture

Use an application shell with a persistent, clearly labeled primary navigation area and a consistent main content region.

| Destination | Primary purpose |
|---|---|
| Home | Start new work and resume recent projects. |
| Projects | View, create, open, and manage projects using existing supported actions. |
| Blueprint Library | Browse, inspect, import, and manage reusable blueprints. |
| Setup Profiles | View and manage existing generation configuration profiles. |
| Generation History | Review previous generation activity and available results. |
| Settings | Application preferences, including Administration and Data Management. |
| Help | In-application guidance and documentation access. |

New Project is a prominent action, not an additional duplicate navigation destination. Settings and Help should be visually separated from the core work destinations, for example at the bottom of the sidebar.

Use consistent terminology throughout. The existing Overview screen becomes the Home workspace. Use ordinary language for user tasks; retain technical terminology where it helps an administrative user understand an actual condition.

The navigation design is the proposed structure for this enhancement. Adjust labels only when necessary to match existing capabilities and avoid misleading users.

## 7. Screen design

### 7.1 Main window and Home workspace

The Home screen is the default landing page after successful startup. It should give the user a clear next action without needing documentation.

Illustrative structure (not a final pixel specification):

```text
┌────────────────────────────────────────────────────────────────────┐
│ Application Blueprint Studio                                      │
├───────────────────────┬────────────────────────────────────────────┤
│ Home                  │ Home                                       │
│ Projects              │                                            │
│ Blueprint Library     │ [ New Project ]    [ Browse Blueprints ]   │
│ Setup Profiles        │                                            │
│ Generation History    │ Recent Projects                  View all  │
│                       │ Project name   Blueprint      Last updated │
│                       │ ...                                        │
│                       │                                            │
│                       │ Contextual next step (only when needed)    │
│                       │                                            │
│ Settings              │                                            │
│ Help                  │                                            │
└───────────────────────┴────────────────────────────────────────────┘
```

Requirements:

- Prominent New Project and Blueprint Library actions.
- A recent-project list using real persisted data when available.
- A helpful empty state if no projects exist.
- If the blueprint library is empty, provide an actionable Import Blueprint link or button that opens the existing import workflow.
- Prevent project creation from reaching an invalid dead end when a required blueprint is unavailable; explain the prerequisite and provide a direct path to resolve it.
- No fabricated projects, statistics, timestamps, or decorative dashboard widgets.
- No routine database status or maintenance controls on Home.

### 7.2 Projects

- Present projects in a readable list or table using existing meaningful project metadata.
- Keep New Project readily accessible.
- Make opening and resuming existing projects straightforward.
- Expose only supported project actions.
- Provide clear selection, empty-state, validation, and failure feedback.
- Confirm destructive actions where applicable.

### 7.3 New Project workflow

Organize the existing project creation form into a logical progression. Prefer one clear form if it fits comfortably; use a short guided sequence only when the actual existing configuration is complex enough to warrant it.

The workflow should allow the user to:

1. Select an available blueprint and, where required, its supported version.
2. Enter required project information.
3. Choose the appropriate setup profile and destination where the existing contract requires them.
4. Review relevant configuration and validation feedback.
5. Create or save the project using the existing operation.
6. Explicitly initiate generation when appropriate using the existing generation workflow.

Respect the application's existing distinction between saving a project and generating output. Do not combine these actions or change generation semantics without owner approval.

Use intelligible field labels, required-field indicators, meaningful defaults already supported by the application, and inline validation. Preserve entered values when validation fails or the user returns to an earlier step.

### 7.4 Blueprint Library

- Present the imported library as a catalog of available blueprints.
- Show existing meaningful information: name, description, version, and available verification or validation status.
- Make Import Blueprint easy to locate.
- Use a clear file/package selection dialog consistent with the existing supported import format.
- Explain validation failures and duplicate/version conflicts using the existing rules and actual results.
- Provide access to supported blueprint details, versions, export and management actions.
- After a successful import, refresh the library and make the imported blueprint available to applicable project workflows.

An empty library should explain that the user needs to import a portable blueprint package and offer the import action immediately. It should not ask the user to initialize a healthy database.

### 7.5 Setup Profiles

- Clearly distinguish profiles from blueprints and projects.
- Display existing profile information and supported actions.
- Use organized forms with meaningful field grouping and validation.
- Preserve current profile data and semantics.

### 7.6 Generation History

- Use a readable list or table with the status and metadata already available.
- Provide details for the selected generation record where supported.
- Distinguish success, pending, failure and other existing states using text as well as color.
- Show actionable error messages and access to existing output/result information.
- Do not claim that generation succeeded when the underlying operation failed.

### 7.7 Settings, Administration, and Help

Separate ordinary preferences from administrative data management.

- General preferences: existing supported application settings and theme selection.
- Administration → Data Management: supported database administrative functions.
- Other existing diagnostics or maintenance actions: place them under Administration where appropriate.
- Help: concise guidance for importing blueprints, creating projects, generating applications, and using recovery when required.

Do not add placeholder controls for settings or functions that do not exist.

## 8. Visual and interaction design standard

### 8.1 Design direction

Use a restrained, modern desktop aesthetic emphasizing clarity, legibility, and predictable interaction. The application should look intentional and finished rather than like a collection of default toolkit widgets.

Keep the existing desktop framework. Build reusable presentation styles and components within it; do not introduce a new UI framework merely for appearance.

### 8.2 Visual system

- Establish a small shared palette of neutral backgrounds, foregrounds, borders, an accent color, and semantic success/warning/error colors.
- Use one consistent system-compatible font family and a limited typographic scale: application title, screen title, section title, body, and secondary text.
- Use a consistent spacing system, aligned fields, comfortable margins, and deliberate grouping.
- Give primary actions clear emphasis; distinguish secondary, destructive, and disabled actions.
- Use a coherent set of icons only when they improve recognition; retain text labels for important actions.
- Favor clean lists, tables, and forms over excessive cards and large decorative headings.
- Apply the same design tokens and component styles across all screens and dialogs.
- Support coherent light and dark themes; preserve readable contrast, selection, disabled, focus, and error states in both.
- Avoid low-contrast text, excessive accent colors, oversized whitespace, gratuitous badges, and decoration without a functional purpose.

Exact colors, font sizes, and dimensions are implementation design choices within these constraints, subject to visual review. Provide consistent shared definitions rather than per-screen ad hoc styling.

### 8.3 Layout and usability

- Support the normal window sizing, resizing, and display scaling behavior of Windows and Linux; content must remain accessible at supported window sizes.
- Ensure forms can scroll when necessary, while preserving access to necessary actions.
- Support standard keyboard navigation, visible focus, sensible tab order, and accessible labels.
- Provide meaningful dialog titles, clear confirmations, and specific validation messages.
- Keep the interface responsive during longer operations using the existing safe execution model. Avoid freezing the UI; show progress or busy states where needed, and prevent accidental duplicate submissions.
- Use consistent feedback for successful actions and errors; do not overwhelm the user with unnecessary notifications.
- Use the existing native file selection and platform behavior where suitable.

## 9. Implementation approach

Implement the enhancement in the existing repository as one coherent, bounded change.

1. Inspect project instructions, current screens, startup flow, lifecycle services, data paths, schemas, launchers and test coverage. Record the baseline and identify actual supported operations.
2. Capture existing functional behavior and establish regression tests where needed, especially startup and database safety.
3. Implement the safe automatic initialization/startup path using existing data lifecycle operations.
4. Establish a shared presentation style system and redesign the application shell.
5. Rework each functional screen, including real empty states and consistent dialogs.
6. Relocate existing administrative controls and ensure a recovery path remains available if startup fails.
7. Update Help and relevant project documentation to reflect the redesigned workflows.
8. Run existing tests and targeted enhancement tests, then visually review the running application.
9. Document verification results, screenshots, deviations, and any outstanding platform verification.

Preserve existing user data and unrelated repository changes. Do not use real user databases for destructive tests. Use isolated temporary data directories and disposable test projects. Avoid unrelated refactors and unnecessary dependencies.

## 10. Acceptance criteria

| ID | Verification |
|---|---|
| AC-01 | Launch against a confirmed clean data directory; both required databases initialize automatically and Home opens without manual database actions. |
| AC-02 | Relaunch against the same directory; existing databases are reused, imported blueprints and project data persist, and no duplicate initialization occurs. |
| AC-03 | Simulate an unexpected missing database or prior-use evidence; no existing data is overwritten or silently replaced and an appropriate recovery experience appears. |
| AC-04 | Simulate corrupt, incompatible, unwritable, and interrupted startup conditions as applicable; preserve existing data and provide truthful, actionable feedback. |
| AC-05 | Exercise supported migration behavior in isolated data; existing records remain intact and failures are handled safely. |
| AC-06 | Home prominently exposes project creation and Blueprint Library access; ordinary database administration is absent. Empty states provide relevant actions. |
| AC-07 | Navigation reaches all existing functional areas. No previously supported workflow is lost or replaced with a nonfunctional placeholder. |
| AC-08 | Import a valid portable blueprint and confirm that it is persisted in the runtime library and remains available after restart. Exercise existing invalid and duplicate/version-conflict handling. |
| AC-09 | Create a project using an imported blueprint, select applicable profile/settings, and complete the existing generation workflow. Verify results and history against the prior behavior. |
| AC-10 | Existing backup, recovery, restore, and integrity operations remain accessible under Administration or the startup recovery experience, where applicable, and retain their safety controls. |
| AC-11 | Review every screen and dialog in light and dark themes; confirm readable text, consistent styles, no unintended clipping, usable resizing, keyboard navigation, and visible feedback. |
| AC-12 | Verify normal launch and representative workflows on Windows and Linux using the existing launchers. If a native platform cannot be tested, explicitly mark its verification outstanding rather than asserting success. |
| AC-13 | Existing automated regression tests and new targeted tests pass, or any failure is explicitly reported with its cause and impact. |
| AC-14 | Owner reviews actual screenshots or the running application and approves the visual and usability result. Automated tests alone do not constitute visual approval. |

## 11. Completion evidence

Provide:

- Summary of changes and any deviations from this design.
- Automated test results and the scenarios exercised.
- Before/after screenshots of the main workspace and screenshots of each redesigned functional area, relevant dialogs, empty states, and recovery states.
- Windows and Linux verification results, clearly distinguishing verified from unverified.
- Confirmation that the database architecture, data ownership, and existing blueprint/generation contracts were preserved, with any exceptions identified.
- Updated relevant project documentation.

The enhancement is ready for owner acceptance only when the workflows are operational and the visual review is complete. Any unresolved data-safety issue is a blocker.

## 12. Design assumptions requiring baseline confirmation

This document is based on the agreed enhancement discussion, not a new audit of the repository. The exact database lifecycle implementation, schema details, screen capabilities, existing theme support, and platform test environment must be confirmed during implementation. The conceptual layout and navigation labels are design proposals, not claims about current source code.

Do not use this verification step as justification to expand the feature. Escalate only material discrepancies or decisions that would change agreed architecture, data safety, existing functionality, or scope.
