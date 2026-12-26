# Record interchange

The version-one format is UTF-8 JSON with keys `format_version` and `records`. `format_version` is the integer `1`. `records` is an array of objects with `id`, `title`, `notes`, `created_at` and `updated_at` strings. IDs are 32 lowercase hexadecimal characters. Titles have 1–200 characters and notes have at most 10,000. Dates use ISO-8601 UTC. The update date is at or after creation.

Exports preserve record IDs and dates. Import accepts up to 4 MiB and 10,000 records. Repeated JSON fields, duplicate IDs within the file or IDs already present in the target database abort the entire batch. Preferences and runtime logs stay local.
