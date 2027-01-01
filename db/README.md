# SQLite delivery and schema maintenance
The source checkout uses `db/application.db` and `db/blueprints.db` as its live databases. The pristine initialization copies live in `db/backup/init/`. These copies contain the schema and migration record.

| File | Purpose |
|---|---|
| application.db | Operational settings/profiles/jobs/events schema |
| blueprints.db | Complete authoritative library/versions/entries/verification schema |
| migrations/application/0001_initial.sql | Application schema |
| migrations/blueprints/0001_initial.sql | Library schema |
| migrations/blueprints/0002_blueprint_metadata.sql | Editable blueprint discovery metadata and initial catalogs |
| migrations/blueprints/0003_normalized_metadata_keywords.sql | Reusable keyword lookup and blueprint associations |
| migrations/blueprints/0004_color_palettes.sql | Color Palette Library records and lossless asset storage |
| init_databases.py | Reconstruct pristine database(s), no overwrite |
| verify_databases.py | Copy the seeds from `backup/init/` and test their schema constraints |
| DATABASE-VALIDATION.txt | Actual results at design delivery |

From project root:
```powershell
python db/verify_databases.py
python db/init_databases.py --output db/rebuilt
```
The second command creates new copies. It requires Python with SQLite 3.38+ and a local filesystem that supports hard links. If the seed copies are missing from a checkout, rebuild them with `python db/init_databases.py --output db/backup/init` before running the verifier. See `docs/DATABASE-DESIGN.md` for ownership, migrations, backup and restore. Keep live database changes and WAL/SHM files out of Git commits.

Schema migration checksums are of exact SQL bytes (LF). Configure Git .gitattributes `db/migrations/**/*.sql text eol=lf` to preserve bytes on Windows checkout. Do not edit shipped migration SQL; add a new numbered migration. `init_databases.py` reconstructs the original v1 design seeds; the runtime migration service upgrades supported databases with a verified pre-migration backup.
