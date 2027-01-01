---
type: ADR
status: Accepted
amends: "0064 and 0065 (informational R1 PERF-09 regression deltas and iPad-only physical PERF-09 / perf-check)"
amended_by: "0078 (simulator fallback for functional device checks; PERF-09 / perf-check stay physical), 0099 (floor-mobile prefers physical iPhone Air iPhone18,4 first, then physical iPad Air M3 iPad15,3; single mobile device)"
---
# ADR-0073: Informational R1 regression deltas and iPad-only PERF-09 / perf-check

## Context

`ADR-0064` scoped physical `PERF-09` runs to `main`, nightly, release, `perf/*`,
and `bump/*` branches, and `ADR-0065` reduced required physical devices from
three to two (`floor-mobile` — `iPad Air M3`, `iPad15,3` — plus `floor-mac`,
`Mac16,12`).

In R1, `perf-check` and `make check-r1-performance` originally blocked merging
whenever any metric exceeded `max_regression_pct` and required both physical
`floor-mobile` and physical `floor-mac` runs (which also failed locally whenever
macOS locked its GUI session during `UnpolarMacOSUITests`).

On 2026-12-17 UTC the owner decided:

1. In **R1**, performance slowdown deltas recorded by `PERF-09` and `perf-check`
   are **informational only** and must **not** prevent merging. Making slowdown
   deltas merge-blocking moves to the beginning of **R2**
   ([PERF-R2-01](../r2-delivery/tasks/PERF-R2-01-blocking-regression-gate.md)).
2. Physical `PERF-09` and `perf-check` verification in R1 runs on
   **`floor-mobile` (`iPad Air M3`, `iPad15,3`) only**; `floor-mac` is optional
   for `PERF-09` and `perf-check` while macOS Debug unit and UI tests continue
   to run in GitHub Actions `macos-26` CI (and locally when the Mac screen is
   unlocked).

## Decision

1. **R1 `PERF-09` regression deltas are informational, not merge-blocking [owner decision, 2026-12-17].**
   - `make check-r1-performance` (both live CI and `--check-committed-history`
     modes) and `.agents/skills/perf-check/` still measure physical hardware,
     write append-only records under `performance/measurements/`, compare each
     metric against its newest matching baseline (`device_class`, `os_version`,
     `tool_versions`, `workload`), emit clear informational regression/improvement
     warnings with `delta_pct`, and require structured `cause` attribution (plus
     optional sanitized call-path profiles under `performance/profiles/`) for
     any value past `threshold_pct` in either direction.
   - **A value slower (or faster) than `threshold_pct` does NOT fail `PERF-09`
     or block merging in R1.**
   - Structural and evidence integrity gates remain blocking in R1: append-only
     history (never deleting or rewriting committed measurement records or
     profiles), P01a/P09 required fields (including `command` and `cause` on any
     past-threshold delta), `A1` zero-identifier/path hygiene, exact
     `code_tree_hash` on committed history, `docs-only` `not-applicable`
     exclusion, and fail-closed `blocked` when `floor-mobile` (`iPad Air M3`) is
     unavailable on a perf-gated run.
2. **Defer merge-blocking regression enforcement to the start of R2 [owner decision, 2026-12-17].**
   - New R2 card
     [PERF-R2-01](../r2-delivery/tasks/PERF-R2-01-blocking-regression-gate.md)
     is placed at the beginning of the [R2 backlog](../r2-delivery/README.md) to
     promote `PERF-09` / `perf-check` slowdown deltas from R1 informational
     reporting to a merge-blocking gate when R2 opens: **small deviations within
     the noise/tolerance band (`<= max_regression_pct`) remain allowed without
     blocking**, while **larger slowdowns exceeding `max_regression_pct` (or
     breaking an absolute `max` budget) prevent merging**.
3. **iPad-only (`floor-mobile`) physical requirement for R1 `PERF-09` / `perf-check` [owner decision, 2026-12-17].**
   - In R1, `PERF-09` and `perf-check` require only **`floor-mobile`**
     (`iPad Air M3`, `iPad15,3`, connected over USB or local network). Never
     test on an iPhone and never substitute an iOS Simulator.
   - `floor-mac` (`Mac16,12`) is optional for `PERF-09` and `perf-check` in R1:
     its absence never blocks `PERF-09`, while any committed `floor-mac` records
     remain validated for schema, append-only history, and hygiene.
   - macOS Debug unit and UI tests remain active in GitHub Actions `macos-26` CI
     and locally via `make check-apple` when the Mac GUI session is unlocked.

## Trade-offs and consequences

- **Accepted risk in R1:** A launch, idle, or runtime latency regression past
  `max_regression_pct` will not automatically fail a merge during R1; instead,
  it remains visible in the append-only `performance/measurements/` history,
  record `cause`, and `perf-check` report until `PERF-R2-01` activates blocking
  enforcement at the start of R2. Hard physical memory caps (`124 MiB` iOS
  `.appex`, `< 115 MiB` real-load gate, `730 MiB` macOS XPC) and Jetsam/safety
  invariants remain documented and tracked in `perf/budgets.yaml`.
- **Lower R1 lab friction:** Solo R1 delivery runs physical `PERF-09` /
  `perf-check` verification solely on `iPad Air M3`, eliminating locked-Mac GUI
  session stalls without weakening GitHub Actions `macos-26` CI coverage.
