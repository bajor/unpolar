---
id: "076"
trail: I
repository: github.com/bajor/unpolar
depends_on: ["075", "072m"]
status: Planned
---
# 076. Guard memory and degrade without blocking

**[design choice]** A slow or constrained device classifies less and fails open; it is never excluded and never blocks browsing.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Release scope](../../25-roadmap.md#254-releases-after-bootstrap) and [ADR-0034](../../adr/0034-inference-ships-in-r1.md)
- [Runtime governor](../../29-device-performance.md#299-runtime-governor)
- [Lifecycle, fallback and recovery](../../30-inference-placement.md#306-lifecycle-fallback-and-recovery)
- [Memory ledger](../../29-device-performance.md#294-memory-ledger-and-weight-mapping)

## Deliver

1. Implement the load guard strictly in binary **MiB** ([ADR-0072](../../adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md):
   first evicting the result cache if resident, then checking available memory —
   `#if os(iOS)` `os_proc_available_memory()`,
   `#if os(macOS)` enforced on the persistent XPC service `app.unpolar.macos.inference-xpc`
   (`072m`): `phys_footprint + incremental_load_reservation_bytes <= 730 MiB`
   and `task_vm_info.limit_bytes_remaining`
   only when non-zero and not sentinel `UINT64_MAX`, since macOS without a hard
   Jetsam cap reports `0` and must never permanently pause ML on `0 < 1.3 * reservation` —
   using `DispatchSource.makeMemoryPressureSource(eventMask: [.warning, .critical], queue:)`
   on **both** iOS/iPadOS `.appex` and the macOS XPC service since neither has
   `UIApplication`, and checking `current_footprint` against
   `incremental_load_reservation_bytes` from `perf/memory-ledger.yaml` and
   `engine_load_increment_bytes` from `078`, section 29.9, never double-counting
   `handler-baseline`, refusing unconditionally whenever
   `incremental_load_reservation_bytes > cap_bytes`, requiring
   `current_footprint + incremental_load_reservation_bytes <= cap_bytes` (`124 MiB` iOS / `730 MiB` macOS XPC) on first
   load, and admitting reload after unload via `os_proc_available_memory() >= 1.3 * reservation`
   without manually terminating the `.appex` process only while post-unload
   heap fragmentation keeps `current_footprint <= 20 MiB` (rejecting real leaks
   above `20 MiB` per section 29.9)),
   the headroom-based between-items
   thresholds of [ADR-0064](../../adr/0064-architecture-review-hardening.md)
   decision 2 and [ADR-0072](../../adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)
   (drop the result cache on `< 34 MiB` available on iOS/iPadOS,
   `DispatchSource` `.warning` pressure, or footprint `> cap_mib - 4 MiB`; unload the model
   on `< 20 MiB` available on iOS/iPadOS, footprint `>= cap_mib`, or a `DispatchSource`
   `.critical` memory pressure event — never flat 80%/90% of `124 MiB`), and the
   thermal and Low Power Mode pauses.
2. Implement the atomic in-flight marker inside the App Group `RuntimeState/`
   subdirectory (with `NSFileProtectionCompleteUntilFirstUserAuthentication` so
   screen locking never blocks cleanup, separate from `Sensitive/`
   `NSFileProtectionComplete` stores in card `031`) and the step-down levels
   so a new process that finds another PID's marker classifies it synchronously
   via explicit numeric thresholds (matching `kern.bootsessionuuid`, active
   `load | decode` phase, and `0 <= elapsed <= 120 s` between marker timestamp
   and recovery start, excluding negative post-reboot elapsed values and long
   screen-lock / iOS suspension kills; recording `lastAvailableMemoryBytes < 32 MiB`
   from `os_proc_available_memory()` on iOS as a corroborating signal rather
   than a hard prerequisite so cold-load `~177 MiB` and post-load `~72 MiB`
   Jetsam kills are not missed, and ignoring `task_vm_info.limit_bytes_remaining`
   of `0` or `UINT64_MAX` on macOS) (plus a macOS `DispatchSource.makeSignalSource(signal: SIGTERM)`
   with `signal(SIGTERM, SIG_IGN)` or async-signal-safe C `unlink(2)` cleanup
   — never Foundation `FileManager` inside a raw `signal()` handler — so
   ordinary graceful Safari quits never trigger false OOM pauses, while Jetsam
   `SIGKILL` bypasses handlers; never relying on async `MetricKit` inside `.appex`;
   ADR-0064 decision 10, section 30.6), and two such deaths within 60 s pause ML for
   the page. Propagate `NSFileReadNoPermissionError` (`NSCocoaErrorDomain` 257)
   when reading any `Sensitive/` store (`ConsentRecord`, `UserPreferences`,
   `FilterRevision`, `DecisionSettings`, `DeviceSiteState`, `PreparationStamp`)
   while screen-locked to fail-open `SiteStatus.Paused(locked)` without stepping
   down the OOM governor.
   Include the latency step-down rule ([section 29.9](../../29-device-performance.md#299-runtime-governor),
   [ADR-0097](../../adr/0097-r1-advanced-inference-settings-and-local-tuning-stats.md))
   when `governor.consecutive_slow_items_max` (`3` consecutive items in
   `perf/budgets.yaml`) exceed `max(item_latency_p95_max_ms, decisionSettings.timeoutMs)`
   (`max(5_000, timeoutMs)`): admission keys off the active governor level
   number — **Level 1** caps off-screen work to
   `min(3, lookaheadItems, windowItems)`, **Level 2** drops all off-screen
   prefetch (visible items only), **Level 3** sends one item per native
   message, then pause — and each step-down skips immediately past any level
   that yields zero reduction under current `DecisionSettings` (for example,
   `windowItems == lookaheadItems == 2` jumps directly from Level 0 to Level 2;
   `windowItems == 0` with `maxVisibleItems > 1` jumps directly from Level 0 to
   Level 3; `windowItems == 0` with `maxVisibleItems == 1` jumps directly to
   `Paused`). The handler
   applies the selected level at admission
   ([section 29.9.1](../../29-device-performance.md#2991-per-post-wait-deadline-window-and-decision-cache)
   item 3) and increments `governorStepDownCount`, `memoryCacheDropCount`
   (`.appex`-observable cache drops and `ModelUnavailable(memory)` replies),
   and `thermalOrLowPowerPauseCount` in `.appex`'s in-memory
   `InferenceRuntimeStatsAccumulator`.
3. Fail an item open on a decode failure or a non-finite readout, clear the
   context, and retry once at the next level.

## Verification and evidence

PERF-03 keeps the ledger within the cap; governor tests prove no step-down removes a filter or shortens a question; a forced-termination test shows recovery in the next process.

## Stop conditions

Do not raise a cap or a budget to avoid a step-down, and do not let a step-down change what is asked.

## Acceptance

Every memory and latency pressure path degrades coverage, keeps content visible and explains itself.
