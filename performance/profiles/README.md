# Sanitized Call-Path Profiles (`performance/profiles/`)

Holds heaviest-call-path text summaries exported via `tools/repo perf-sanitize-profile` when `perf-check` profiles a value past its `threshold_pct`.

Each `.txt` file is named after its measurement record and contains one line per call path (`weight | symbols | binary`) with zero memory addresses, file paths, UUIDs, emails, or device/run metadata. Profile files are append-only and are not measurement records.
