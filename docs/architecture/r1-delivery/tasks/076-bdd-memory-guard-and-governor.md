---
id: "076-bdd"
trail: I
repository: github.com/bajor/unpolar
depends_on: []
verifies: "076"
status: Merged
merged_into: "076"
---
# 076-bdd. Behavioral spec for 076: Memory guard and governor

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `076` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `076`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that the
merged task [076](076-memory-guard-and-governor.md) degrades coverage under
memory, thermal and latency pressure while content stays visible, and that
no step-down changes what is asked, under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 076](076-memory-guard-and-governor.md) and the sources its Read
  first lists

## Behavior checks

Every behavioral check carries `@task-076`; B1 to B4 also carry
`@REQ-LOCAL-INFERENCE`, and B5 and B6 carry `@REQ-RUNTIME-PROMPTS`.

- **B1.** Given a fake memory reading with `< 34 MiB` available (`os_proc_available_memory()` on iOS/iPadOS),
  footprint above `cap_mib - 4 MiB`, or a `DispatchSource` `.warning` event (on
  either iOS/iPadOS `.appex` or macOS persistent XPC service `072m`), when the governor runs between items, then
  it drops the probability cache (and does not drop at flat 80% / `99.2 MiB` when
  headroom is ample, ADR-0064 decision 2, ADR-0072); with `< 20 MiB` available on iOS/iPadOS,
  footprint at or above `cap_mib` (`124 MiB` iOS / `730 MiB` macOS XPC), or a `DispatchSource` `.critical` pressure event, it
  unloads the model and content stays visible; and on `NSFileReadNoPermissionError`
  (257) while locked, status is `Paused(locked)` with zero OOM step-down.
- **B2.** Given thermal state serious or critical, and separately Low Power
  Mode, when each arrives, then inference pauses, items stay visible and the
  status explains the pause.
- **B3.** Given an in-flight OOM/crash marker left by another process ID
  (written with `NSFileProtectionCompleteUntilFirstUserAuthentication` and
  storing `kern.bootsessionuuid`, active `load | decode` phase, monotonic
  timestamp, and optional `lastAvailableMemoryBytes`, excluding screen-lock /
  iOS suspension / reboot kills and ignoring `0`/`UINT64_MAX` on macOS without
  async `MetricKit` in `.appex`, ADR-0064 decision 10), when a new process
  starts, then it classifies short active-phase terminations (`0 <= elapsed <= 120 s`
  with matching `kern.bootsessionuuid`, even when `lastAvailableMemoryBytes > 32 MiB`)
  as inference OOM and steps down; given two such terminations within 60 s,
  then ML pauses for that page, while a long screen-lock suspension marker or
  macOS `0`/`UINT64_MAX` does not step down.
- **B4.** Given a decode failure, and separately a non-finite readout, when
  an item is decided, then it fails open and stays visible, the context is
  cleared and the item is retried once at the next level.
- **B5.** Given each step-down level, when items are decided, then every
  active filter of the site is still asked with its whole question.
- **B6.** Given a fixture per-item latency budget and `DecisionSettings`, when
  `governor.consecutive_slow_items_max` (`3`) consecutive items exceed
  `max(item_latency_p95_max_ms, decisionSettings.timeoutMs)` and later items
  keep exceeding it, then the governor steps down to the next level that
  reduces work — keyed by level number (**Level 1** caps off-screen work to
  `min(3, lookaheadItems, windowItems)`, **Level 2** drops all off-screen
  prefetch, **Level 3** sends one item per native message, then pause; skipping
  no-op levels so `windowItems == lookaheadItems == 2` jumps straight from
  Level 0 to Level 2 disabling prefetch, `windowItems == 0` with
  `maxVisibleItems > 1` jumps straight to Level 3, and `windowItems == 0` with
  `maxVisibleItems == 1` jumps straight to `Paused`) — items stay visible, the
  extension shows why, and raising `timeoutMs` above `5 s` does not trigger premature step-downs at `5 s` while
  incrementing the in-memory throttle stats counters
  ([ADR-0097](../../adr/0097-r1-advanced-inference-settings-and-local-tuning-stats.md)).

## Architecture checks

- **A1.** Given fixture ledgers whose load reservation exceeds the profile
  cap, when a load is requested, then the guard refuses it, because the
  reservation comes from the pinned engine ledger and
  `perf/memory-ledger.yaml` (PERF-03); items stay visible and the status
  reports `ModelUnavailable(memory)` ("Paused: on-device model unavailable (memory). Nothing is dimmed.").
- **A2.** Given a step-down at each level, when the caps, the budgets and the
  filter revision are read afterwards, then none has changed (DEC-02).

## Seeded deviations

On disposable branches:

- Ignore another process's in-flight marker: B3 fails.
- Dim an item after a non-finite readout: B4 fails.
- Shorten a question at the lowest level: B5 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B6, A1, A2 and the deviations above. `governor.consecutive_slow_items_max` (`3`)
is defined in `perf/budgets.yaml` and
[section 29.9](../../29-device-performance.md#299-runtime-governor).
