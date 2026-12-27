# Application Blueprint Studio — Normalized Blueprint Metadata Lookup Data

## Feature design and implementation plan

### 1. Objective

Refine the existing Blueprint Metadata feature so that reusable classification values are stored as normalized lookup records in the existing blueprint database and selected through appropriate GUI controls.

This improves consistency when metadata is maintained and when an LLM searches for a suitable blueprint. The owner must be able to manage the lookup values and their blueprint associations through the existing GUI and CLI.

This document is a follow-up to `BLUEPRINT-METADATA-DESIGN.md`. It changes the organization and presentation of classification metadata, not the original purpose or overall scope of blueprint metadata.

### 2. Required data organization

| Field | Storage approach | Reason |
|---|---|---|
| Name | Free text | Blueprint-specific name |
| Category | Lookup table | Controlled classification |
| Technologies | Lookup table + associations | Multiple technologies per blueprint |
| Platforms | Lookup table + associations | Multiple supported platforms |
| Keywords / Tags | Lookup table + associations | Flexible vocabulary, reusable tags |
| Description | Free text | Descriptive information |
| Generation Instructions | Free text | Instructions for the LLM |
| Prerequisites / Requirements | Free text | Requirements and dependencies |

A blueprint may have zero or one category and zero or more technologies, platforms, and keywords. Preserve the original four free-text fields and their current contents.

### 3. Existing implementation and scope of changes

The preceding implementation report states that migration v2 added metadata and category, technology, and platform catalogs to `blueprints.db`, separate from immutable blueprint content. It also reports that both existing blueprints have populated metadata.

The current physical schema and GUI implementation have not been independently inspected for this design. A text field in the GUI does not establish that the database is denormalized.

Before making changes:

- Inspect the current schema, migrations, metadata persistence and query code, GUI controls, CLI commands, and existing populated database.
- Determine which lookup tables and relationships already exist and which changes are necessary.
- Reuse existing normalized data structures and catalog maintenance functionality wherever they meet the requirements.
- Implement only the missing normalization and user-interface behavior.

Do not recreate working metadata infrastructure or rewrite existing tables solely to match the illustrative names in this document.

### 4. Logical database design

All metadata, lookup records, and associations reside in the existing `blueprints.db`. Retain the existing blueprint identifier and separation between editable metadata and immutable blueprint contents.

| Logical entity | Data and relationship |
|---|---|
| Blueprint Metadata | Existing blueprint reference; name, description, generation instructions, prerequisites, and optional category reference |
| Category | Category identifier and display name |
| Technology | Technology identifier and display name |
| Platform | Platform identifier and display name |
| Keyword | Keyword identifier and display name |
| Blueprint Technology | Blueprint reference and technology reference |
| Blueprint Platform | Blueprint reference and platform reference |
| Blueprint Keyword | Blueprint reference and keyword reference |

The table and column names above are illustrative. Use the existing schema conventions and retain equivalent structures already implemented.

#### Relationships

- **Category:** One category can classify many blueprints; each blueprint can reference at most one category.
- **Technology:** Many-to-many between blueprints and technologies.
- **Platform:** Many-to-many between blueprints and platforms.
- **Keyword:** Many-to-many between blueprints and keywords.

Store associations using identifiers and foreign keys, not comma-separated lists or repeated free-text classification values. Use unique constraints or equivalent keys to prevent duplicate associations. Enforce referential integrity.

Catalog labels are owner-editable text, distinguished from free-text fields on each blueprint. A value such as Python should exist as a single technology record referenced by every applicable blueprint. Prevent accidental duplicate labels caused by case or surrounding whitespace without removing valid distinct terms.

#### Example

Illustrative metadata for a Python desktop blueprint:

| Catalog | Associated lookup entries |
|---|---|
| Category | Desktop App |
| Technologies | Python, Tkinter, SQLite |
| Platforms | Windows, Linux |
| Keywords | CRUD, data-driven |

A Python web blueprint may reference the same Python, SQLite, or CRUD records where applicable. These are examples; preserve verified values already assigned in the actual database.

### 5. GUI design

Refine the existing blueprint metadata editor and discovery filters. Preserve the current overall application layout and workflow.

#### Blueprint metadata editor

| Field | GUI control |
|---|---|
| Name | Single-line text input |
| Category | Read-only single-select dropdown populated from the category catalog; allow unassigned |
| Technologies | Multi-select or available/assigned list populated from the technology catalog |
| Platforms | Multi-select or available/assigned list populated from the platform catalog |
| Keywords / Tags | Multi-select or available/assigned list populated from the keyword catalog, with the ability to add a new keyword |
| Description | Multiline text input |
| Generation Instructions | Multiline text input |
| Prerequisites / Requirements | Multiline text input |

Technologies, platforms, and keywords must be individually selectable and removable. Provide a simple way to find a value in a growing catalog. The owner must not need to type or edit a comma-separated list of lookup values to assign them to a blueprint.

Use controls suitable for the application's existing Tkinter GUI. Reuse working save/cancel behavior.

#### Lookup catalog maintenance

Extend or reuse the existing catalog maintenance interface. Make the following four catalogs accessible:

- Categories
- Technologies
- Platforms
- Keywords / Tags

For each catalog, the owner can list, add, rename, and remove values. Refresh selection controls when the catalog changes.

Keywords remain flexible: the owner can create a new reusable keyword from free text rather than being limited to a predefined vocabulary. The resulting value is a keyword record in the database, not text stored independently on every associated blueprint.

#### Discovery filters

Use lookup-backed selections for category, technology, platform, and keyword filters. Keep the existing general free-text search capability.

The filters must query the same catalog values available in the metadata editor. Preserve established search behavior except where changes are necessary to query normalized relationships.

### 6. Catalog and association behavior

Keep lookup maintenance distinct from editing a single blueprint:

| Operation | Result |
|---|---|
| Add a lookup value | Creates an available catalog entry; it does not automatically assign it to existing blueprints. |
| Assign a lookup value | Associates the selected catalog entry with the selected blueprint. |
| Remove an assignment | Removes the relationship from that blueprint only. The lookup entry remains available. |
| Rename a lookup value | Changes its label wherever referenced; existing associations are preserved. |
| Delete a lookup value | Removes the catalog entry and its associations, without deleting any affected blueprint. |
| Clear a category assignment | Leaves the blueprint uncategorized. |

Retain the original metadata design's deletion behavior for existing catalogs and apply it consistently to keywords. In particular, removing one blueprint's keyword assignment must not delete a shared keyword from the catalog or another blueprint.

Catalog changes and association updates must persist reliably. Invalid selections, missing references, and duplicate labels must not result in inconsistent data.

### 7. CLI design

Reuse the existing metadata and catalog CLI commands rather than introducing a parallel interface.

- Provide list, add, rename, and remove operations for all four lookup catalogs, including keywords.
- Allow the owner or LLM to retrieve available lookup values.
- Support assigning and removing individual lookup associations and setting or clearing the category.
- Preserve the existing ability to view, update, and clear the four free-text fields.
- Support searching and filtering using normalized lookup values.
- Retain existing machine-readable JSON output with full metadata and blueprint identifiers. Resolve lookup references to meaningful labels in the output.
- Preserve valid existing command syntax and output contracts wherever possible. Extend existing options as needed; avoid unnecessary breaking changes.

CLI input may accept lookup names according to existing conventions. Persist resolved references, not independently repeated text. Unknown values must be reported clearly or created through the appropriate catalog maintenance operation. Adding a keyword may create or reuse its catalog entry as part of the requested operation.

Document the actual commands after reviewing the existing CLI implementation.

### 8. Database migration and existing data

The existing imported blueprints already have metadata. This feature must preserve it rather than regenerate it.

If inspection establishes that a schema change is necessary:

1. Use the existing versioned migration mechanism and backup workflow.
2. Retain existing normalized category, technology, and platform records and associations.
3. Create any missing keyword catalog and association structures.
4. Convert existing keyword values and any other denormalized classification data into lookup records and associations.
5. Reuse equivalent lookup records when multiple blueprints already share a value.
6. Preserve owner-assigned classifications, all free-text metadata, blueprint identifiers, and package contents.
7. Verify that every original assignment can be retrieved through its normalized relationship and that no orphaned or unintended duplicate relationships exist.
8. Apply the verified migration to the existing local database.

If some or all of the data is already normalized, retain it; a new migration is not required for that portion of the feature.

Test the upgrade against a copy of a populated database before applying any necessary live migration. Do not require re-importing the Python Tkinter or Python Web blueprints.

### 9. Implementation plan

| Step | Work | Completion evidence |
|---|---|---|
| 1 | Inspect existing schema, metadata records, GUI, and CLI. | Normalized components identified; actual gaps documented. |
| 2 | Implement missing lookup storage, relationships, and migration if needed. | Existing metadata preserved; normalized relationships verified. |
| 3 | Extend catalog and individual association management. | All four catalogs and associations can be maintained through existing application interfaces. |
| 4 | Replace free-text classification editing and filtering with lookup-backed controls. | GUI selections are populated from database catalogs and save individual relationships. |
| 5 | Update existing CLI queries and discovery as necessary. | Catalog operations, structured filters, and full JSON metadata output verified. |
| 6 | Run focused and regression tests; update applicable database and GUI/CLI documentation. | Acceptance criteria verified on the current Windows development host. |

Keep changes limited to actual gaps found in the current implementation.

### 10. Acceptance criteria

- Category, technology, platform, and keyword values are stored as reusable lookup records with normalized blueprint relationships.
- A blueprint supports at most one category and multiple technologies, platforms, and keywords.
- Name, description, generation instructions, and prerequisites remain editable free text.
- All four lookup catalogs can be maintained through the GUI and CLI.
- The GUI uses database-backed selections for classification assignments and filters instead of requiring free-text lists.
- Keywords can be added as new reusable values and associated with multiple blueprints.
- An association can be removed from one blueprint without affecting another blueprint.
- Renaming a shared lookup entry preserves existing relationships and updates labels in both interfaces and search results.
- Deleting a catalog entry handles its associations without deleting any blueprint.
- Duplicate catalog labels and duplicate relationships are prevented; referential integrity is maintained.
- Existing database metadata, user edits, and blueprint package contents survive any required migration.
- Both existing blueprints remain usable and discoverable after the changes.
- CLI JSON search results retain full usable metadata.
- Focused database, CLI, and native Windows GUI checks pass, along with applicable existing regression tests. Native Linux verification is not required for this task.
- Existing blueprint import and project generation continue functioning.

### 11. Scope boundary

This feature is limited to normalized lookup metadata, associated GUI controls, CLI functionality, discovery queries, and preservation of existing metadata. It does not expand blueprint import to consume bundled metadata, introduce an LLM integration, or alter blueprint package contents or project generation.

The relational structures and control choices above are the proposed design. Inspect the current implementation and retain its working components rather than unnecessarily rebuilding them.
