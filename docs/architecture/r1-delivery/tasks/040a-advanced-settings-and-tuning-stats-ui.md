---
id: "040a"
trail: E
repository: github.com/bajor/unpolar
depends_on: ["040"]
status: Done
completed_at: 2026-12-30
completed_commit: "d59d8014b2726deb2806c0648013e0cf6472053d"
completed_ref: "https://entire.com/gh/bajor/-/trails/334/changes/unpolar/60"
---
# 040a. Move `DecisionSettings` under Settings → Advanced, expand controls, add confirmation-gated reset, and add local Tuning Stats

**[user requirement, 2026-12-30; ADR-0097]** Keep top-level Settings focused on
site toggles while giving power users full bounded customizability and
zero-overhead strictly local tuning statistics inside Settings → **Advanced**.

## Read first

- [Agent protocol](../agent-protocol.md)
- [ADR-0097](../../adr/0097-r1-advanced-inference-settings-and-local-tuning-stats.md)
- [Per-post wait settings and local tuning statistics](../../29-device-performance.md#2991-per-post-wait-deadline-window-and-decision-cache)
- [Sensitive data boundary](../../31-privacy-consent-and-legal-notices.md#sensitive-by-default)
- [Task 040](040-app-site-settings.md)

## Deliver

1. **Settings → Advanced navigation (`platform-apple`):**
   - Remove top-level `DecisionSettings` controls from `UnpolarSettingsView`
     and replace them with a single **`Advanced`** `NavigationLink` row
     displaying a trailing status badge (**`Default`** when all settings equal
     R1 defaults, **`Custom`** otherwise).
   - Add `UnpolarAdvancedSettingsView` hosting two sections:
     - **Inference & Queue Controls:** all seven device-local settings below,
       each with its range, accessible `(i)` info sheet explaining its
       trade-off and non-overridable guardrails, **Save**, revision line,
       device-only footer, and a **`Reset to defaults`** button gated by an
       explicit confirmation dialog (`Cancel` leaves stored values unchanged;
       `Restore Defaults` applies R1 defaults and commits an incremented
       `decisionSettingsRevision`).
     - **Tuning Stats:** local device-only snapshot reader showing empty state
       when `decodedCount == 0`, decode speed (estimated p50, p95, mean from
       the 8-bucket histogram), timeliness (`On time`, `Late (dim sent)`,
       `Late (not dimmed)`, `Expired before start`), cache efficiency (`Hit
       rate %`, `Current / Cap`, `Evictions`), prefetch usefulness (`Off-screen
       decided`, `Scrolled into view %`, `Visible waited for decode`), safety
       throttles (`Governor step-downs`, `Per-minute cap defers`, `Memory cache
       drops`, `Thermal / Low Power pauses`), up to 2 pure localized tuning
       hints once `decodedCount >= 20`, plus **`Refresh`** and **`Reset
       stats`** actions.
   - Maintain full `en` and `pl` parity in `Localizable.xcstrings`.
2. **`DecisionSettings` v2 domain, bounds, and contracts (`shared/contracts` + `filter-settings`):**
   - Update `perf/budgets.yaml` (`decision_wait` and `stats_flush` matching
     [budgets.example.yaml](../../specs/budgets.example.yaml)).
   - Update pre-release `ContractSchemaVersion = 1.0.0` wire schemas and
     Swift/TypeScript golden fixtures (`CON-01`) in place: unified 7-field
     `DecisionWaitSettingsDTO` (`timeoutMs: 1_000...60_000` step `1_000`
     default `5_000`; `lateDecisionAction: .keepVisibleCacheOnly |
     .dimWhenReady` default `.keepVisibleCacheOnly`; `windowItems: 0...20`
     default `10`; `lookaheadItems: 0...10` default `3` with invariant
     `lookaheadItems <= windowItems`; `maxVisibleItems: 1...16` default `16`;
     `classificationCapPerMinute: 10...120` step `5` default `60`;
     `cacheEntries: 0...10_000` any integer, UI stepper increment `100`,
     default `2_000`), widened
     `WindowSnapshot.below <= 20` and `RemainingMs <= 60_000`, optional
     `prefetchedEnteredViewportDelta` (default `0`) on `ItemBatch` / `Window`,
     and `UndecidedReason` cases `capReached` and `lateCacheOnly`.
   - Extend `DecisionSettingsTransition` (`UpdateDecisionSettings`,
     `ResetToDefaults`, `ResetTuningStats`) so invalid states cannot be
     constructed, and bump `DecisionSettingsRecord` persisted `schemaVersion`
     from `1` to `2` adding monotonic `statsResetGeneration: Int64` (default
     `0`) with lossless `v1 -> v2` decoding (populating the new fields with R1
     defaults while preserving existing values — including non-multiples of
     `100` for `cacheEntries` such as `150` and clamping migrated
     `lookaheadItems` to `min(v1LookaheadOr3, windowItems)` so valid v1 records
     with `windowItems` of `1` or `2` stay valid — and
     `decisionSettingsRevision`; unknown `schemaVersion > 2` fails closed to
     `Paused(storageError)`).
3. **Zero-overhead local stats store & pure advice engine (`filter-settings`):**
   - Implement atomic App Group `Sensitive/` generation-scoped store
     `Sensitive/inference-stats-g<resetGeneration>.json` (`InferenceRuntimeStats`,
     `schemaVersion: 1`, 8-bucket latency histogram + aggregate integer
     counters, **zero wall-clock timestamps**, zero browsing
     text/URLs/domains/filter names) with `isExcludedFromBackup` on all
     platforms and `NSFileProtectionComplete` on iOS/iPadOS (`PRIV-03`), with
     non-printable types.
   - Implement **Reset stats** via `ResetTuningStats`: atomically commit
     `DecisionSettingsRecord` with `statsResetGeneration + 1` (via existing
     temp + `rename(2)` CAS) and best-effort unlink older
     `Sensitive/inference-stats-g<M>.json` (`M < N+1`). Settings reads **only**
     `Sensitive/inference-stats-g<currentStatsResetGeneration>.json` (missing
     renders zeroed empty state), guaranteeing that an in-flight `.appex` flush
     at `g<N>` can never overwrite or resurrect stats after reset (`072a`).
   - Implement pure `estimatePercentileMs` and `TuningAdviceEngine.evaluate`
     returning at most 2 localized hints once `decodedCount >= 20`.

## Verification and evidence

Execute inline behavioral spec [040a-bdd](040a-bdd-advanced-settings-and-tuning-stats-ui.md)
(`@task-040a`, `@REQ-EFFICIENCY`, `@REQ-AGENCY`, `@REQ-SENSITIVE-BY-DEFAULT`)
across Swift Testing, Vitest (`CON-01`), and Apple UI tests on iOS/iPadOS and
macOS.

## Stop conditions

Never add background timers, wall-clock timestamps, per-domain/per-filter
breakdowns, or `RuntimeState/` storage for tuning stats. Never bypass the
confirmation dialog on **Reset to defaults**. Never import `filter-settings`
`Domain` directly from `platform-apple` (`DEP-01`).

## Acceptance

Top-level Settings exposes only `Advanced >` (`Default` / `Custom`), all 7
`DecisionSettings` v2 controls and confirmation-gated **Reset to defaults**
validate and persist across relaunch with lossless `v1 -> v2` migration, and
**Tuning Stats** renders, advises, and resets strictly local `Sensitive/`
counters with `en`/`pl` parity and zero privacy or dependency violations.
