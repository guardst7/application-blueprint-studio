# Source and engineering documentation standard
Applies to ABS and initial generated blueprint. English, accurate, maintainable documentation is part of implementation, not cleanup.

## Python
Module docstring states purpose, ownership, boundaries and important invariants. Public APIs/classes/methods have type hints and docstrings (choose uniform Google or NumPy style; use Google style initially) documenting parameters including units/valid ranges, returned types, exceptions, side effects, thread/transaction behavior, and examples where helpful. Private complex logic must also be documented. Use short inline comments explaining why, tricky sequencing, data invariants, security checks and algorithms, not restating syntax. For SQLite describe ownership/transactions/constraints; for CLI specify exit codes and JSON shape; for UI explain thread ownership and event flow. Keep docs/tests in same change as behavior; no fabricated examples or stale generated docs.

Provide navigable API docs (Sphinx or equivalent; evaluate licensing/dependency and keep build-time only) and architecture docs, module map, data dictionary, developer guide, build/test/debug procedures, operator troubleshooting and migration/ADR history. Generated templates include substantive README, AGENTS, DESIGN, TASK, HANDOFF, license and changelog. Module/function comments should enable junior developer and LLM maintenance. Do not create decorative boilerplate headings with no useful content.

## Blueprint development
Document exact manifest and setup fields, explicit allowed render contexts, prerequisites, supported platform/feature combinations, verification recipes, examples, limits and acceptance evidence. Update schemas, contract version and examples together. Maintain ROADMAP and acceptance checklist. New template work uses the developer guide and reusable prompt; add contract tests proving automatic discovery.

## Review
Check all public API docs match signature and behavior; test examples, commands and links; run doc build without warnings where practicable; report missing/blocked verification honestly. Do not change runtime behavior merely to simplify docs. Apply language-specific documentation standards when future blueprints are authorized (JSDoc, .NET XML etc.; not initial implementation).
