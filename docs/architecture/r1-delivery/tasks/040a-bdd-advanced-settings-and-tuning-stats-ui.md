---
id: "040a-bdd"
trail: E
repository: github.com/bajor/unpolar
depends_on: []
verifies: "040a"
status: Merged
merged_into: "040a"
---
# 040a-bdd. Behavioral spec for 040a: Advanced settings and local Tuning Stats UI

**[inline behavioral spec, 2026-12-30 UTC]** Merged into card `040a` per
[ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16) and
[ADR-0097](../../adr/0097-r1-advanced-inference-settings-and-local-tuning-stats.md).
Implement the `B*`/`A*` behavioral tests directly inside card `040a`'s PR.

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 040a](040a-advanced-settings-and-tuning-stats-ui.md)
- [ADR-0097](../../adr/0097-r1-advanced-inference-settings-and-local-tuning-stats.md)

## Behavior checks

Every check carries `@task-040a`; B1–B3 carry `@REQ-AGENCY` and
`@REQ-EFFICIENCY`, B4–B5 carry `@REQ-EFFICIENCY`, and A1 carries
`@REQ-SENSITIVE-BY-DEFAULT`.

- **B1.** Given top-level Settings on iOS/iPadOS and macOS, when opened with
  default settings, then zero `DecisionSettings` fields appear at the top
  level and a single `Advanced` row displays `Default`; after saving any
  non-default value and navigating back, the row displays `Custom`.
- **B2.** Given the `Advanced` screen, when the user tests each of the 7
  controls at its min/max ends (`timeout: 1..60 s` step `1 s`,
  `lateDecisionAction: keepVisibleCacheOnly | dimWhenReady`, `window: 0..20`,
  `lookahead: 0..10` with `lookahead <= window`, `maxVisible: 1..16`,
  `capPerMinute: 10..120` step `5`, `cache: 0..10,000` any integer with UI
  stepper `100`), then valid values persist across relaunch with incremented
  `decisionSettingsRevision`, out-of-range values or `lookahead > window` are
  refused leaving stored state unchanged, and each `(i)` button opens an
  accessible explanation in both `en` and `pl`.
- **B3.** Given custom `DecisionSettings` persisted on device, when the user
  taps **Reset to defaults**, then a confirmation dialog appears; when the user
  selects **Cancel**, stored custom values and `decisionSettingsRevision` stay
  unchanged; when the user taps **Reset to defaults** again and confirms
  **Restore Defaults**, all 7 settings return to R1 defaults and persist with
  incremented `decisionSettingsRevision`.
- **B4.** Given a persisted `schemaVersion: 1` `DecisionSettingsRecord`
  fixture from card `040` with small `windowItems: 2` and non-multiple-of-100
  `cacheEntries: 150`, when decoded by `filter-settings`, then it migrates
  losslessly to `schemaVersion: 2` preserving `timeoutMs`, `windowItems = 2`,
  `lookaheadItems = min(v1LookaheadOr3, 2) = 2`, `cacheEntries = 150`, and
  `decisionSettingsRevision` while filling `lateDecisionAction =
  keepVisibleCacheOnly`, `maxVisibleItems = 16`, `classificationCapPerMinute =
  60`, and `statsResetGeneration = 0`; given `schemaVersion: 3`, decoding fails
  closed without wiping data.
- **B5.** Given a fresh install with no stats file, **Tuning Stats** renders
  the empty state (`decodedCount == 0`) with zero hints; given a fixture
  `Sensitive/inference-stats-g0.json` with `decodedCount >= 20` triggering high
  p95 and low prefetch hit rate, **Tuning Stats** renders estimated p50/p95,
  mean, timeliness, cache/prefetch hit rates, throttle counts, and at most 2
  localized tuning hints; tapping **Reset stats** atomically increments
  `statsResetGeneration` in `DecisionSettingsRecord` (from `0` to `1`), unlinks
  `g0`, and clears the displayed counters; and if an interleaved in-flight
  flush subsequently writes a stale `Sensitive/inference-stats-g0.json`,
  **Tuning Stats** (reading `g1`) still shows zeroed empty state and never
  resurrects pre-reset counts.

## Architecture checks

- **A1.** Given stored `Sensitive/inference-stats-g<N>.json`, when audited by
  `PRIV-03`/`SEC-01`, then it lives in App Group `Sensitive/` (never
  `RuntimeState/` or private app storage) with `isExcludedFromBackup` on all
  platforms (and `NSFileProtectionComplete` on iOS/iPadOS; macOS relies on App
  Group isolation and user-enabled FileVault per section 31.1), contains zero
  wall-clock timestamps, browsing text, URLs, domains, or filter names, and
  has no printable Swift description.
- **A2.** Given `CON-01` Swift/TypeScript round-trip fixtures and `DEP-01`,
  then all updated `1.0.0` wire messages (`DecisionWaitSettingsDTO`,
  `WindowSnapshot.below <= 20`, `RemainingMs <= 60_000`,
  `prefetchedEnteredViewportDelta`, `UndecidedReason.capReached`,
  `UndecidedReason.lateCacheOnly`) round-trip identically and `platform-apple`
  imports `filter-settings` only via `Composition`.

## Seeded deviations

On disposable branches:

- Reset defaults immediately on **Reset to defaults** tap without confirmation:
  **B3** fails.
- Accept `lookaheadItems > windowItems` or `timeoutMs = 0`: **B2** fails.
- Fail to decode a `schemaVersion: 1` `DecisionSettingsRecord` (including
  `cacheEntries: 150`): **B4** fails.
- Let a stale `g0` flush resurrect counters after `statsResetGeneration`
  advanced to `1`: **B5** fails.
- Write `inference-stats-g*.json` into `RuntimeState/` or include an
  `updatedAtEpochSeconds` field: **A1** fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1–B5,
A1–A2, and the seeded deviations above.
