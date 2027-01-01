# CSV transactions

In Settings, select **Preview CSV import** and choose `examples/daily-import.csv`. CSV must be UTF-8 (BOM accepted) with these columns in order:

```csv
asset_code,business_date,scheduled_min,running_min,output_units,planned_units
N-01,2026-01-01,480,414,320,345
```

An asset code must exist and the business date must fall on or after commissioning. Minutes satisfy 0 ≤ running ≤ scheduled ≤ 1440. Output and planned fields are integers between 0 and 1,000,000. The source file has a 4 MiB limit. Preview reads the source once. Commit revalidates keys in a single write transaction and either imports every observation or records a rejected attempt. The asset/date primary key blocks duplicate rows across files. The file hash supplements provenance. Choosing **Record rejected attempt** saves diagnostics and no observations. Choose **Undo latest import** to reverse the latest successful batch by its recorded source ID. Source files remain unchanged. After importing the example, expand the reporting dates to Jan 2, 2026 to see it.

Toolbar **Export CSV** offers all filtered records or dashboard totals grouped by the active dimension, including a grand total. Export captures the current completed snapshot and saves UTF-8 CSV plus a JSON sidecar with filter, selection, sort, time zone and grouping context. Units are carried in column names. Leading formula syntax in untrusted text is escaped. Choose a new filename for both the CSV and its adjacent JSON sidecar.
