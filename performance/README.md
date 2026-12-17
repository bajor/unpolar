# Performance Evidence (`performance/`)

Append-only on-device performance evidence module (`id: performance`, `path: performance`, `kind: docs`) for gate `PERF-09` and the `perf-check` skill (task `P09`).

## Layout

- `performance/measurements/`: One JSON record per physical device benchmark run (`floor-mobile` required — `iPad Air M3`, `iPad15,3`; `floor-mac` optional in R1 per [ADR-0073](../docs/architecture/adr/0073-r1-informational-perf-regressions-and-ipad-only-perf-check.md)). Records are append-only: regression runs stay on record and are never deleted or rewritten (slowdown deltas are informational in R1 and do not block merges; blocking enforcement moves to R2 `PERF-R2-01`).
- `performance/profiles/`: Sanitized heaviest-call-path text files saved from profiles inspected during past-threshold investigations (`one line per path` with weight, symbols, and binary names; zero addresses, file paths, UUIDs, emails, or device/run details). Profile files are not records.

## Rules

- Every record carries the P01a record fields (`metric`, `statistic`, `unit`, `value`, `command`, `threshold_pct`, and `baseline_record`/`baseline_value` when compared), plus `measured_commit`, `code_tree_hash` (tree hash excluding `performance/measurements/` and `performance/profiles/`), `build_digest`, `device_class`, `os_version`, `tool_versions`, `workload`, raw samples, statistics, and `outcome`.
- Any value past its `threshold_pct` (slower or faster) requires a `cause` naming the attributed commit/pin move and how it was shown (or `unknown` with what was tried).
- Keep device identifiers, file paths, emails, signing identities, and UUIDs out of every file in `performance/`.
