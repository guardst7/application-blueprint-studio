# SQLite delivery and schema maintenance
Place these files under the existing project db/ directory. Both database files are initialized empty databases (schema + migration record only). They are **not** live operational databases and contain no functional Tkinter blueprint.

| File | Purpose |
|---|---|
| application.db | Operational settings/profiles/jobs/events schema |
| blueprints.db | Complete authoritative library/versions/entries/verification schema |
| migrations/application/0001_initial.sql | Application schema |
| migrations/blueprints/0001_initial.sql | Library schema |
| init_databases.py | Reconstruct pristine database(s), no overwrite |
| verify_databases.py | Read copies and test schema smoke constraints |
| DATABASE-VALIDATION.txt | Actual results at design delivery |

From project root:
```powershell
python db/verify_databases.py
python db/init_databases.py --output db/rebuilt
```
The second command is optional; generates new copies (not an overwrite). Requires Python with SQLite 3.38+ on a local filesystem supporting hard links for publication; if unsupported, utility fails rather than overwrite. See docs/DATABASE-DESIGN.md for ownership, identity, constraints, transactional migrations, backup and restore. Track SQL/migration scripts and seed reconstruction recipe in Git; decide whether checked-in pristine binary seeds are warranted. Never commit mutable operational DBs or WAL/SHM files. Runtime uses user data location or explicit override; do not silently write into db/ seeds.

Schema migration checksums are of exact SQL bytes (LF). Configure Git .gitattributes `db/migrations/**/*.sql text eol=lf` to preserve bytes on Windows checkout. Do not edit shipped migration SQL; add a new numbered migration. Rebuild script is design-time v1 only; full runtime migrations are implementation work.
