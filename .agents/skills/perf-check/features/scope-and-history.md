# Scope, Append-Only History & Live CI Modes

## Sub-features

- `docs-only` change short-circuit (`PERF-09: not-applicable`, exit `0`, zero device runs required).
- Evidence-only commits (`performance/measurements/`, `performance/profiles/`) preserving `code_tree_hash` and needing no component `CHANGELOG.md` entry (`id: performance`, `kind: docs`).
- Append-only diff check against merge base rejecting deletion or modification of any existing record or profile.
- Dual-mode `make check-r1-performance`: `LIVE_CI=1` (evaluating fresh `build/perf/` outputs against `performance/measurements/` baselines) vs `CHECK_COMMITTED_HISTORY=1` (enforcing committed records for the exact pushed code).

## How to get to it (user POV)

Documentation edits bypass physical device runs cleanly, evidence-only commits after recording keep the commit green without re-running hardware, live CI evaluates freshly captured artifacts without forcing a self-referential commit on `main`/`bump/*`, and any attempt to erase history or measure stale code fails closed.

## Driving it with tools/repo

```sh
# Docs-only or committed-history check against merge base
make check-r1-performance CHECK_COMMITTED_HISTORY=1 BASE_SHA=origin/main

# Live CI evaluation of fresh device-lab outputs
make check-r1-performance LIVE_CI=1 RECORDS=build/perf

# Ownership and changelog exemption check for performance/
.venv/bin/python tools/repo check-ownership
.venv/bin/python tools/repo check-changelog --base origin/main
```

Observable end state: docs-only diffs print `PERF-09: not-applicable` and exit `0`; evidence-only commits pass with matching `code_tree_hash` and zero `CHG-01` errors; deleting a record or mutating code after recording fails naming the device/file.

## Gotchas

- `LIVE_CI=1` and `CHECK_COMMITTED_HISTORY=1` are mutually exclusive and fail closed if combined.
- Changing any non-evidence file after recording invalidates `code_tree_hash`, causing `CHECK_COMMITTED_HISTORY=1` to fail until fresh records are captured for the new tree.
