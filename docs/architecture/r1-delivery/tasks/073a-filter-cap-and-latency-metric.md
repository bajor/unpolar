---
id: "073a"
trail: I
repository: github.com/bajor/unpolar
depends_on: ["073"]
status: Planned
---
# 073a. Enforce one filter per domain and record the latency metric

**[user requirement, 2026-11-29; amended 2026-12-10 by ADR-0066]** A canonical
registrable domain holds at most one filter on every platform, a new one only
replaces it, and each filter holds up to **3 questions on iOS/iPadOS** and up
to **9 questions on macOS**; what those questions cost per item is a recorded
metric with a gate (`PERF-10`), not an assumption.

## Read first

- [Agent protocol](../agent-protocol.md)
- [ADR-0045](../../adr/0045-one-filter-per-domain.md)
- [Filters at inference](../../30-inference-placement.md#305-filters-at-inference), item 9
- [FILTER-02 and PERF-10 in the gate catalog](../../20-enforcement.md#203-gate-catalog)
- [Device performance history](P09-device-performance-history.md)

## Deliver

1. *(PSL snapshot bundling and `tools/repo gen-sites` domain validation live in
   task `037`; Swift `RegistrableDomain` and `FILTER-02` verification live in
   task `073`.)*
2. Extend the task P09 record schema (consumed by `079`'s `make perf-engine`) so every
   required device run records `item_latency_p95_ms` with **1 and 3 questions**
   on `floor-mobile` and **1, 3 and 9 questions** on `floor-mac`
   ([ADR-0065](../../adr/0065-single-mobile-floor-device.md),
   [ADR-0066](../../adr/0066-three-ios-nine-macos-questions.md)), beside the
   existing workload rows and tied to the same measured commit.
3. Add `make check-filter-latency` (supporting `FIXTURES_ONLY=1` for host CI
   fixture runs, live-CI mode evaluating `build/perf/<device>/` on
   `main`/`bump/*`/nightly/release without requiring a committed history entry
   in the same commit, and `--check-committed-history` for `perf/*`/`perf-check`,
   `PERF-10`) and qualify the validator against CI fixtures now (fail when a
   fixture history record misses required rows `1, 3` on `floor-mobile` or `1, 3, 9` on `floor-mac`, belongs to other
   code, or exceeds `item_latency_p95_max_ms` = 5,000 ms on a max-question row).
   Real device-history enforcement activates in task `079` once inference and
   scroll workloads run on `floor-mobile` and `floor-mac`. Wire the check via
   GEN-01.

## Verification and evidence

A history record without all required question rows (`1, 3` on `floor-mobile`;
`1, 3, 9` on `floor-mac`) fails `PERF-10` and names the device and missing
row; with a fixture budget marked `unmeasured: true`, a seeded over-budget row
fails `make check-filter-latency`. (PSL `tests/test_psl.txt`, `gen-sites`, and
`FILTER-02` property checks live in tasks `037` and `073`.)

## Stop conditions

Do not change `item_latency_p95_max_ms`: it is the owner's 5,000 ms, and
task 079 verifies it on the devices (BUDGET-03). Do not widen a tolerance or
mark the metric not applicable to make a check pass.

## Acceptance

`make check-filter-latency` (`PERF-10`) against CI fixtures, with the
benchmark/P09 schema carrying `1, 3` (`floor-mobile`) and `1, 3, 9` (`floor-mac`)
question rows ready for physical enforcement in task `079` (`tools/repo gen-sites`
PSL alignment lives in task `073`).
