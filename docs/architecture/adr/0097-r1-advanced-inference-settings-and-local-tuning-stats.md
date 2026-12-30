---
type: ADR
status: Accepted
amends: "0057, 0064, sections 2, 3, 4, 6, 7, 9, 20, 29, 30, 31, budgets.example.yaml, state-freshness-contract.yaml, R1 cards 040a, 041, 041a, 041b, 041c, 057, 058, 072a, 075, 076, 079"
---
# ADR-0097: R1 Advanced Inference Settings and Zero-Overhead Local Tuning Statistics

## Context

[ADR-0057](0057-five-seconds-per-post.md) introduced three device-local
`DecisionSettings` controls (`timeout_ms` 3–30 s, `window_items` 1–10 posts
below the viewport, `cache_entries` 100–10,000 entries capped at `2.0 MiB`)
and card `040` rendered them directly on the top-level Settings screen.
Meanwhile, several runtime knobs stayed hardcoded:

- `lookahead_items` was fixed at `3` and off-screen prefetch could not be
  turned off (`window_items` minimum was `1`).
- `max_visible_items` (`16`) and `classification_cap_per_minute` (`60`) were
  fixed in `perf/budgets.yaml` with no user control.
- Post-timeout behavior for visible posts was hardcoded by
  [ADR-0064](0064-architecture-review-hardening.md) decision 5 to cache-only
  (never dim a visible post whose in-flight decode completed after `timeout`).
- Users had no visibility into on-device decode latency or scheduling outcomes
  to guide tuning those controls on their own hardware and filter sets.

**[user requirement, 2026-12-30]** Move technical inference settings out of the
top-level Settings screen into a dedicated **Advanced** destination in R1,
expose full bounded customizability (including the timeout threshold, whether
late in-flight decisions dim visible posts or remain cache-only, how many
visible/off-screen/per-minute posts the model computes, and cache sizing), add
a **Reset to defaults** button requiring explicit user confirmation, and
provide useful strictly local tuning statistics that do not drain performance
or battery.

## Decision

1. **Dedicated `Advanced` screen in Settings (`040a`) [user requirement,
   2026-12-30; design choice].** Top-level Settings keeps global/per-site
   filtering switches, a single **`Advanced >`** navigation row showing
   `Default` or `Custom`, and `041a`'s local reset / Legal & About links.
   Inside **Advanced**, controls are split into two sections:
   - **Inference & Queue Controls:** all seven bounded device-local settings
     below, each with an accessible `(i)` info sheet explaining its trade-off
     and hard platform guardrails, a **Save** action, and a **Reset to
     defaults** button gated by an explicit confirmation dialog (`Cancel` keeps
     stored custom settings unchanged; `Restore Defaults` restores R1 defaults
     and increments `decisionSettingsRevision`).
   - **Tuning Stats:** strictly local, zero-overhead device statistics plus
     deterministic tuning hints, **Refresh**, and **Reset stats**.

2. **Expanded `DecisionSettings` v2 bounds and types (`040a`) [user
   requirement, 2026-12-30; ranges are design choices].** Authoritative bounds
   live in `perf/budgets.yaml` (`decision_wait`,
   [example](../specs/budgets.example.yaml)) and are enforced at construction
   by pure `DecisionSettingsTransition` (invalid states are unconstructable):
   - `timeoutMs`: default `5,000` (5 s), range `1,000..60,000`, step `1,000`.
   - `lateDecisionAction`: closed enum `keepVisibleCacheOnly` (default,
     preserving ADR-0064) or `dimWhenReady` (never a bare boolean).
   - `windowItems`: default `10`, range `0..20`, step `1` (`0` disables
     off-screen prefetch completely).
   - `lookaheadItems`: default `3`, range `0..10`, step `1`, invariant
     `lookaheadItems <= windowItems`.
   - `maxVisibleItems`: default `16`, range `1..16`, step `1` (caps visible
     posts admitted per `Window` snapshot).
   - `classificationCapPerMinute`: default `60`, range `10..120`, step `5`,
     counting **uncached items (posts)** entering inference (cache hits count
     as `0`).
   - `cacheEntries`: default `2,000`, range `0..10,000` (any integer, so v1
     records such as `150` migrate losslessly; `100` is the UI stepper
     increment only, not a persisted divisibility invariant; `0` disables
     caching and immediately clears resident entries; the `2.0 MiB`
     `result-cache` ledger ceiling always wins if lower).

   `DecisionSettingsRecord` bumps persisted `schemaVersion` from `1` to `2`,
   adds a monotonic `statsResetGeneration: Int64` field (default `0`, incremented
   by **Reset stats** and `041a` local reset without needing a second hot-path
   control file), and provides lossless deterministic `v1 -> v2` migration
   (populating the new fields with R1 defaults while preserving existing
   values — including non-multiples of `100` for `cacheEntries` and clamping
   migrated `lookaheadItems` to `min(v1LookaheadOr3, windowItems)` so valid v1
   records with `windowItems` of `1` or `2` never violate `lookaheadItems <=
   windowItems` — and `decisionSettingsRevision`; unknown `schemaVersion > 2`
   fails closed to `Paused(storageError)` per `058`). Because R1 has no external shipped builds
   yet, `shared/contracts` updates `ContractSchemaVersion = 1.0.0` wire schemas
   and golden fixtures in place with one unified 7-field
   `DecisionWaitSettingsDTO`, widened `WindowSnapshot.below <= 20` and
   `RemainingMs <= 60_000`, piggybacked `prefetchedEnteredViewportDelta`, and
   two `UndecidedReason` cases (`capReached`, `lateCacheOnly`).

3. **Runtime admission, late dimming, and `capReached` (`072a`, `075`, `003`)
   [design choice].**
   - Queued items whose `remainingMs <= 0` before decode starts are always
     dropped (`expiredBeforeStartCount += 1`).
   - Predictive admission drop (`remainingMs < lastDecodeMs`) remains active
     under `lateDecisionAction == .keepVisibleCacheOnly` and is **disabled**
     under `lateDecisionAction == .dimWhenReady` (so low timeouts such as
     `1–2 s` paired with `dimWhenReady` still admit queued visible posts while
     `remainingMs > 0`).
   - When an in-flight decode finishes after `remainingMs` expired for a post
     still visible on screen: under `keepVisibleCacheOnly`, the native handler
     caches the probabilities and returns `UndecidedReason.lateCacheOnly`
     (suppressing dimming natively and at the `003` page-side guard); under
     `dimWhenReady`, native returns the normal `PresentationCommand(dim)` (if
     covered) and [state-freshness-contract.yaml](../specs/state-freshness-contract.yaml)
     bypasses only the `timeout_ms` check while continuing to enforce current
     sighting ID, generation, combined effective revision, and manual-reveal
     precedence (`REQ-REVEAL-PRECEDENCE`).
   - Exhausting `classificationCapPerMinute` returns the **non-retriable**
     `UndecidedReason.capReached` (never `deferred`, preventing background
     retry spin-loops and preserving `PERF-06` message bounds).

4. **Governor alignment and non-overridable guardrails (`076`, `079`) [design
   choice].**
   - The runtime governor's slow-item threshold is
     `max(item_latency_p95_max_ms, decisionSettings.timeoutMs)` (`max(5_000,
     timeoutMs)`), so raising `timeoutMs` never causes the governor to fight
     the user's setting, while lowering `timeoutMs` below `5 s` never falsely
     flags a healthy device as degraded.
   - Governor Level 1 caps off-screen prefetch to
     `min(3, lookaheadItems, windowItems)` (preserving the R1 3-post safety
     ceiling even when the user raised `lookaheadItems`). Admission keys off
     the selected governor level number directly (`Level 1`, `Level 2`,
     `Level 3`, `Paused`), and any step-down transition skips immediately past
     levels that produce zero reduction relative to current user settings
     (e.g., `windowItems == lookaheadItems == 2` jumps directly from Level 0
     to Level 2; `windowItems == 0` with `maxVisibleItems > 1` jumps directly
     to Level 3; `windowItems == 0` with `maxVisibleItems == 1` jumps directly
     to `Paused`).
   - Memory caps (`124 MiB` iOS `.appex`, `730 MiB` macOS XPC), `2.0 MiB`
     cache byte ceiling, `32 KiB` batch byte cap, OOM load guard, thermal and
     Low Power Mode pauses, per-domain question caps (`3`/`9`), and `PERF-10`
     qualification (`5,000 ms` at R1 defaults) remain non-overridable.

5. **Zero-overhead local tuning statistics (`040a`, `072a`, `075`, `076`,
   `041a`) [user requirement, 2026-12-30; design choice].**
   - **Single-writer ownership & platform lifecycle scope:**
     `SafariWebExtensionHandler` (`.appex`) is the sole stats accumulator and
     writer on **both** iOS/iPadOS and macOS; `072m`'s persistent macOS XPC
     service remains strictly behind the unchanged
     `InferencePort`/`DecisionEngine` boundary. On iOS/iPadOS `.appex` runs the
     engine in-process and observes model unloads and pressure directly; on
     macOS `.appex` flushes on the coalesced request cadence (`>= 30 s` or
     `>= 50` events) plus `.appex` `SIGTERM` and local LRU cache-drop pressure
     (`DispatchSource.makeMemoryPressureSource`), counting `.appex`-observable
     cache drops and `ModelUnavailable(memory)` replies returned via
     `InferencePort` (without claiming to intercept silent idle unloads inside
     the separate `072m` XPC service).
   - **Zero timers, zero extra hot-path syscalls, O(1) memory (~256 B):**
     maintains in-memory integer counters and a fixed 8-bucket latency
     histogram (`<0.5 s`, `0.5–1 s`, `1–2 s`, `2–3 s`, `3–5 s`, `5–8 s`,
     `8–15 s`, `>=15 s`) using the `ContinuousClock` durations already measured
     for deadlines and governor checks. Background piggybacks
     `prefetchedEnteredViewportDelta` on existing `ItemBatch`/`Window`
     messages (zero extra native messages; background binds any pending local
     delta to the `decisionSettingsRevision` under which it was observed and
     discards it whenever `decisionSettingsRevision` advances on any refresh
     action — `updateWaitSettings`, `reEvaluateCached`, `reClassify`, or
     `stopAndReveal` — while `.appex` ignores deltas on stale-revision
     messages), and `.appex` reads `statsResetGeneration` directly from
     `DecisionSettingsRecord` (which it already reads per request — zero extra
     filesystem reads on the hot path).
   - **Privacy-preserving `Sensitive/` persistence (`PRIV-03`, `SEC-01`):**
     stored in App Group `Sensitive/inference-stats-g<resetGeneration>.json`
     (`isExcludedFromBackup` on all platforms, `NSFileProtectionComplete` on
     iOS/iPadOS, App Group isolation + user-enabled FileVault on macOS per
     section 31.1; non-printable types; **no wall-clock timestamp**; zero
     browsing text/URLs/domains/filter names), keeping `RuntimeState/` strictly
     restricted to `076`'s crash marker. On cold `.appex` singleton startup (or
     lazily once before a PID's first flush — at most one read per `.appex`
     PID, zero per-request reads), `.appex` loads existing
     `Sensitive/inference-stats-g<N>.json` so flushed totals survive `.appex`
     process recycling (including macOS `.appex` recycling while `072m` XPC
     stays warm). Flushed atomically via temp-file + `rename(2)` only when
     dirty on natural lifecycle boundaries (`>= 30 s` since last flush or
     `>= 50` accumulated events piggybacked on a request, local `.appex` LRU
     cache-drop memory pressure, in-process model unload on iOS/iPadOS, or
     `.appex` `SIGTERM`), silently ignoring lock-time
     `NSFileReadNoPermissionError` (257) or `ENOSPC` without failing inference
     or transitioning to `Paused(locked)`. Late outcomes are labeled honestly
     by what `.appex` observes regardless of cache state (`Late (dim sent)` vs
     `Late (not dimmed)`).
   - **Race-free generation-scoped reset & pure hints:** **Reset stats** (and
     `041a` local reset) atomically commits `DecisionSettingsRecord` with
     `statsResetGeneration + 1` (via existing temp + `rename(2)` CAS) and
     best-effort unlinks older `Sensitive/inference-stats-g<M>.json` (`M < N+1`).
     Settings → **Advanced** reads **only**
     `Sensitive/inference-stats-g<currentStatsResetGeneration>.json` (treating
     missing as zeroed empty state), so an in-flight `.appex` request started
     at generation `N` flushing `gN` after reset can **never** overwrite or
     resurrect stats for `N+1`. On its next native message, `.appex` sees
     `statsResetGeneration == N+1` in `DecisionSettingsRecord`, zeroes its
     in-memory accumulator, adopts `N+1`, and prunes older `g<M>` files on
     flush. Pure domain functions (`estimatePercentileMs`,
     `TuningAdviceEngine`) compute p50/p95 and up to 2 concise localized hints
     once `decodedCount >= 20`.

## Rejected

- **Quick presets (`Battery Saver` / `Balanced` / `Max Coverage`) in R1:**
  adds preset domain surface and localization beyond the user's explicit
  request; `Reset to defaults` (with confirmation) suffices for R1.
- **Inline `DisclosureGroup` + popup-only RAM stats:** iOS containing apps
  cannot RPC `.appex`, which would split stats (popup) away from settings
  controls (app) and crowd top-level Settings.
- **Storing `inference-stats.json` (with timestamps) in `RuntimeState/`:**
  would weaken `031`/`PRIV-03` by leaving browsing-activity volume and timing
  metadata readable while the device is locked.
- **Returning `deferred` on `classificationCapPerMinute` exhaustion:** causes
  immediate background requeue spin-loops that waste battery and violate
  `PERF-06`.

## Consequences

- New R1 card [040a](../r1-delivery/tasks/040a-advanced-settings-and-tuning-stats-ui.md)
  (and inline [040a-bdd](../r1-delivery/tasks/040a-bdd-advanced-settings-and-tuning-stats-ui.md))
  extends `040` ahead of `041a` and `072a`.
- `041`, `041a`, `041b`, `041c`, `057`, `058`, `072a`, `075`, `076`, and `079`
  adopt the expanded `DecisionSettings` v2 contract and local stats without
  altering `072m`, `unpolar-inference`, or `PERF-10` default qualification.

## Verification

- `040a-bdd`: `Advanced >` navigation, all 7 bounds/invariants, confirmation
  dialog cancel vs confirm on `Reset to defaults`, `v1 -> v2` migration,
  `Tuning Stats` rendering/hints/reset, and `PRIV-03`/`DEP-01`.
- `072a-bdd`, `075-bdd`, `076-bdd`, `PERF-06`: `lateDecisionAction`,
  `window = 0`, `lookahead`, `maxVisible`, `capReached` (zero spin-loop),
  `cache = 0`, piggybacked `prefetchedEnteredViewportDelta`, zero-timer
  coalesced flush, reset-generation sync, and governor threshold/skip rules.
- `057`/`PRIV-03`/`SEC-01`: `Sensitive/inference-stats-g<N>.json` holds zero
  text/domains/timestamps with `isExcludedFromBackup` on all platforms and
  `NSFileProtectionComplete` on iOS/iPadOS; `058` covers `v1 -> v2` migration
  (including non-multiple-of-100 `cacheEntries`).
