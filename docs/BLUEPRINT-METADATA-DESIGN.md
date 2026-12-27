# Application Blueprint Studio — Blueprint Metadata
## Feature design and implementation plan

## 1. Objective

Extend Application Blueprint Studio so that imported blueprints have editable, searchable descriptive metadata stored in its existing database.

When an owner requests an application without identifying a particular blueprint, an LLM can use Application Blueprint Studio to discover available blueprints and determine which is appropriate for the requested application. The selected blueprint's generation instructions and prerequisites provide additional context for its use.

The owner can add, view, modify, and remove metadata through either the existing GUI or CLI. Existing imported blueprints must be populated with accurate metadata as part of this feature.

## 2. Scope

- Database storage and migration for blueprint metadata.
- Management of metadata through the GUI and CLI.
- Searching and filtering the blueprint catalog using metadata, including CLI access for an LLM.
- Populating metadata for existing blueprints.
- Verification and documentation of the metadata functionality.

This feature does not change blueprint packages, project generation behavior, or the existing import and generation workflows. It does not introduce an LLM integration, an automated blueprint-selection engine, or additional blueprint lifecycle administration.

## 3. Metadata specification

| Field | Data type | Cardinality | Purpose |
|---|---|---|---|
| Name | Free text | One | Human-readable blueprint name. |
| Description | Free text | One | Describes the blueprint, its capabilities, and the applications it is suitable for. |
| Category | Selectable category | Zero or one | Identifies the type of application the blueprint supports. |
| Stack technologies | Selectable technologies | Zero or more | Identifies languages, frameworks, libraries, databases, and other relevant technologies associated with the blueprint. |
| Generation instructions | Free text | One | Provides blueprint-specific instructions to an LLM when generating an application using the blueprint. |
| Keywords / tags | Free-text values | Zero or more | Provides additional descriptive terms that assist blueprint discovery. |
| Supported platforms | Selectable platforms | Zero or more | Identifies the platforms on which applications generated from the blueprint can operate. |
| Prerequisites / requirements | Free text | One | Describes verified runtime, dependency, tooling, or other requirements for using the blueprint or its generated projects. |

Free-text fields can be empty when there is no value to record. An owner may remove an association or clear a descriptive field without removing the blueprint itself.

### 3.1 Categories

Initial categories:

- Desktop App
- Mobile App
- Web App
- Web/PWA App

These are initial catalog values, not a fixed enumeration. The owner can add, rename, or remove category values. A blueprint may be assigned one category or left uncategorized.

### 3.2 Stack technologies

Example values include Python, Tkinter, Flask, Waitress, Jinja2, JavaScript, HTML, CSS, and SQLite.

A blueprint may be associated with any number of technologies. Technology values can be maintained independently of blueprint associations. The examples are not a requirement to assign every listed technology to an existing blueprint.

### 3.3 Supported platforms

Example values include Windows, Linux, macOS, Android, iOS, and Web Browser. A blueprint may support multiple platforms. Available platform values can be maintained as needed.

### 3.4 Keywords / tags

Keywords are individually maintained free-text values, such as `CRUD`, `data-driven`, `inventory`, or `offline`. Multiple keywords may be associated with each blueprint. Only assign keywords that accurately characterize a blueprint.

### 3.5 Descriptive text

Name and description are editable catalog metadata. Generation instructions and prerequisites are editable multiline text. They describe how to use the blueprint and what is needed to use it, respectively; they do not change project generation logic.

## 4. Database design

Use the existing blueprint database and blueprint identifier. Inspect the current database schema before implementing the migration and reuse existing equivalent fields where suitable. Do not introduce duplicate authoritative fields.

The following is the proposed logical data model. Table and column identifiers are illustrative; align physical names with the existing schema and conventions.

| Logical entity | Contents / relationship |
|---|---|
| Blueprint | Existing blueprint record and identifier; name, description, generation instructions, prerequisites/requirements. |
| Category | Category identifier and display name. |
| Stack Technology | Technology identifier and display name. |
| Supported Platform | Platform identifier and display name. |
| Blueprint Category | One optional category reference per blueprint, implemented as a nullable reference on the blueprint or its metadata record. |
| Blueprint Technology | Association between a blueprint and a technology; many-to-many. |
| Blueprint Platform | Association between a blueprint and a platform; many-to-many. |
| Blueprint Keyword | Blueprint identifier and individual free-text keyword; one-to-many. |

Use referential integrity for relationships and prevent duplicate associations. Catalog labels should be distinguishable without requiring duplicate entries that differ only by case. Store descriptive text as text, not as structured executable instructions.

The proposed model does not require a new database. If the existing schema separates core blueprint identity from editable metadata, maintain that separation using the existing identifier.

### 4.1 Metadata removal

- Clearing a text field affects only that field.
- Removing a category, technology, platform, or keyword from a blueprint affects only that assignment.
- Removing a shared category, technology, or platform value from the catalog also removes its associations with blueprints. The affected blueprints remain available.
- Renaming a shared catalog value updates its displayed name wherever associated.
- These operations do not change the blueprint's package, identity, or generated projects.

### 4.2 Migration

Use the existing database migration mechanism to add the fields, lookup data, and associations. Preserve existing blueprint records, identifiers, content, and usable metadata. Existing records must remain discoverable and usable after the upgrade.

Populate the initial category values. Populate applicable technologies and platforms from the actual existing blueprints during backfill. Re-running migration or backfill must not create duplicate records or overwrite owner-edited metadata.

## 5. GUI design

Extend the existing blueprint management interface rather than creating an unrelated application or workflow.

Provide an editable metadata view for each selected blueprint containing:

- Name: single-line text input.
- Description: multiline text input.
- Category: single-select control with an unassigned option.
- Stack technologies: multi-select or add/remove list.
- Generation instructions: multiline text input.
- Keywords / tags: add/edit/remove individual text values.
- Supported platforms: multi-select or add/remove list.
- Prerequisites / requirements: multiline text input.

Provide simple save and cancel actions. Make category, technology, and platform catalog maintenance accessible from the GUI so that the owner can add, rename, and remove available values.

Extend the existing blueprint list with metadata search and filters. Display the blueprint name, category, and relevant summary information in the results; allow opening a result to view or edit its full metadata.

Follow existing GUI conventions and keep normal blueprint import and project generation unchanged.

## 6. CLI design

Extend the existing CLI using its established naming, arguments, help, output, and error-handling conventions.

| Operation | Functionality |
|---|---|
| View metadata | Display all eight fields for an identified blueprint. |
| Add or update metadata | Set or change text fields and category; add or change technologies, keywords, and platforms. |
| Remove metadata | Clear selected text fields or remove selected associations. |
| Maintain metadata values | List, add, rename, and remove categories, technologies, and platforms. |
| Search or list blueprints | Find blueprints through metadata search and filters; return matching blueprint identifiers and metadata. |

Support the CLI's existing machine-readable output option for metadata queries and search results so an LLM can consume them reliably. Successful updates must be persisted; invalid identifiers or values must be reported clearly.

Exact command names and options should be chosen after reviewing the existing CLI, not by creating a parallel command structure.

## 7. Blueprint discovery

Provide a simple metadata query capability:

- Free-text search across names, descriptions, and keywords.
- Filters for category, stack technologies, supported platforms, and keywords.
- Return matching blueprint identifiers and descriptive metadata.
- Make full metadata, including generation instructions and prerequisites, available for each result.

A straightforward implementation is case-insensitive partial text matching combined with the supplied structured filters. Where multiple filters are supplied, apply them together. This is a proposed query design, not a requirement for an advanced ranking or semantic search feature.

An LLM can use this functionality when the owner has not specified a blueprint. For example, when asked to create a Python desktop application, it can query for the Desktop App category and Python technology, review the matching results, and retrieve the chosen blueprint's generation instructions and prerequisites.

The search capability provides the information needed for blueprint selection; it does not itself need to interpret a natural-language request or automatically choose a blueprint.

## 8. Backfill existing blueprints

Populate all eight metadata fields as applicable for every blueprint currently imported in Application Blueprint Studio. This includes the existing Python Tkinter desktop blueprint and Python web application blueprint, plus any other imported blueprints discovered in the database.

For each blueprint:

1. Inspect its package, documentation, configuration, dependencies, and launch instructions.
2. Determine an accurate descriptive name, description, and category.
3. Identify the technologies actually used and supported platforms.
4. Assign useful keywords based on its capabilities.
5. Write generation instructions describing how the blueprint is intended to be used.
6. Record confirmed prerequisites and requirements.
7. Persist the metadata in the existing database.
8. Verify that it is visible through the GUI and CLI and discoverable using appropriate queries.

Do not infer support for platforms, technologies, or capabilities from the blueprint name alone. If information cannot be established, leave it unassigned or clearly document the uncertainty instead of fabricating a value.

Preserve existing meaningful metadata and owner edits. Backfill must not require owners to re-import existing blueprints.

## 9. Implementation plan

Complete the following work in order, using the existing project conventions and keeping changes limited to this feature.

| Step | Work | Completion evidence |
|---|---|---|
| 1 | Inspect schema, metadata already present, imported blueprints, GUI, and CLI. | Existing structures identified; migration and integration points established. |
| 2 | Implement database migration and metadata persistence/query operations. | Existing database upgrades without loss; new fields and relationships support CRUD. |
| 3 | Add CLI metadata management, catalog maintenance, and discovery. | CLI operations work with persistent data and existing machine-readable output. |
| 4 | Extend the GUI with metadata editing, catalog maintenance, and discovery. | All fields and associations are editable and searchable through the existing interface. |
| 5 | Backfill metadata for every existing imported blueprint. | Accurate metadata persisted; existing desktop and web blueprints are discoverable. |
| 6 | Run focused tests and existing regression tests; update GUI/CLI usage documentation and relevant database documentation. | Acceptance criteria verified and any remaining problems or unavailable environment checks reported. |

## 10. Acceptance criteria

- All eight agreed metadata fields are supported in the database.
- The owner can view, add, modify, and remove metadata through the GUI and CLI, including managing available categories, technologies, and platforms.
- A blueprint can have one category, multiple technologies, multiple supported platforms, and multiple keywords; descriptive fields can be edited or cleared.
- Metadata persists after restarting the application, and changes made through one interface are visible through the other.
- Metadata search and filtering return the correct blueprints, including when fields are empty or no match exists.
- CLI query results expose blueprint identifiers and all metadata needed for an LLM to evaluate candidate blueprints.
- Removing metadata or a catalog association does not delete the blueprint.
- An existing populated database can be upgraded without losing blueprint records, packages, or existing meaningful metadata.
- Every existing imported blueprint is inspected and backfilled; missing or unverified facts are identified honestly.
- Existing blueprint import and project generation continue working.
- Relevant tests and usage documentation are updated.

## 11. Design boundary

This is the feature-level design based on the agreed requirements. The current repository and database have not been inspected for this document; exact physical schema names, migration version, GUI placement, and CLI syntax must be resolved against the implementation during Step 1. The proposed relationship model and straightforward query behavior are implementation design choices, not additional owner requirements.
