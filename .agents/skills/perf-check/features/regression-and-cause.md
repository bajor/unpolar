# Past-Threshold Regression & Cause Investigation

## Sub-features

- Detection of any metric crossing `threshold_pct` (`max_regression_pct`) in either direction (slower regression or faster improvement), reported informationally without blocking merges in R1 (ADR-0073; merge-blocking on larger regressions past `max_regression_pct` moves to R2 `PERF-R2-01`).
- Preservation of regression measurement records in append-only `performance/measurements/` (with `verdict: "regression"` so they never replace the clean baseline), even after a fix commit passes.
- Mandatory `cause` attribution (commit/pin move + how it was shown, or `unknown` with what was tried) on added past-threshold records.
- Extraction of sanitized heaviest call paths into `performance/profiles/<record-stem>.txt`.

## How to get to it (user POV)

When a change slows down (or significantly speeds up) launch or idle memory past its threshold, the verifier keeps the measurement on record, investigates the cause (re-running the parent commit or profiling the process), saves any inspected call tree stripped of sensitive metadata under `performance/profiles/`, and documents `cause` in the record. In R1, the slowdown itself is informational and does not block merging once `cause` and structural/hygiene checks pass.

## Driving it with tools/repo

```sh
# 1. Capture run (retains record under performance/measurements/; prints R1 informational notice on slowdown)
.venv/bin/python tools/repo perf-run --device floor-mobile --workload launch_idle

# 2. If a profile was captured, sanitize into performance/profiles/
.venv/bin/python tools/repo perf-sanitize-profile \
  --input /tmp/unpolar-sample.txt \
  --output performance/profiles/<record-stem>.txt

# 3. Record `cause` in the past-threshold measurement JSON and verify history rules
make check-r1-performance CHECK_COMMITTED_HISTORY=1 BASE_SHA=origin/main
```

Observable end state: the past-threshold run remains in `performance/measurements/` with a valid `cause` (and optional sanitized `performance/profiles/<record-stem>.txt` free of paths, addresses, emails, and UUIDs); `make check-r1-performance CHECK_COMMITTED_HISTORY=1` prints an informational R1 regression notice and exits `0` without blocking merge, while still failing if `cause` is missing or if the earlier record is deleted.

## Gotchas

- Both slower regressions AND faster improvements past `threshold_pct` require `cause` on added records.
- Bare `"unknown"` without explaining what was tried fails validation.
- Raw `sample(1)` or `xctrace` text contains memory addresses (`0x...`) and `/Users/...` or `/Applications/...` paths that fail profile hygiene; always pass raw profiles through `tools/repo perf-sanitize-profile`.
