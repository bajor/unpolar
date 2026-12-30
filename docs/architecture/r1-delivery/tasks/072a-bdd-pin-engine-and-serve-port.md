---
id: "072a-bdd"
trail: I
repository: github.com/bajor/unpolar
depends_on: []
verifies: "072a"
status: Merged
merged_into: "072a"
---
# 072a-bdd. Behavioral spec for 072a: Pin the engine and serve the port

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `072a` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `072a`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that the
merged task [072a](072a-pin-engine-and-serve-port.md) runs inference only
through the pinned engine and maps in the handler only what its own build
prepared, under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 072a](072a-pin-engine-and-serve-port.md) and the sources its Read
  first lists

## Behavior checks

Every behavioral check carries `@task-072a`; B2 also carries `@REQ-ONE-TRAINING`,
`@REQ-MODEL-CHOICE`, and `@REQ-MODEL-ATOMIC`, B3 carries `@REQ-LOCAL-INFERENCE`,
and A5 covers `gen-acknowledgements`.

- **B1.** Given a `Package.resolved` that pins DecisionKit at a revision
  that is not a tag, when `tools/repo check-pins` runs, then it fails naming
  the pin (MODEL-08).
- **B2.** Given each bundled default, when `check-models` and
  `check-artifact` run, then each runs the pinned `decisions check` on it
  and fails when that check fails.
- **B3.** Given a prepared build, when a routine app-build-number-only update
  is installed without launching the app, then the 5-field `PreparationStamp`
  stays `Usable` and filtering continues uninterrupted; when a build changing a
  stamp-bound field (`artifactDigest`, runtime binary digest, tokenizer digest
  or `n_ubatch`) is installed without launching the app, then a fixture page
  stays unchanged, nothing is dimmed and the status/toolbar badge asks the user
  to open the app, resuming after launch (SMK-01, MODEL-03, ADR-0064 decision 11).
- **B4.** Given the bounded LRU probability cache (`PERF-06`), when filled past
  its entry cap or `2.0 MiB` byte cap, then a cache hit promotes the entry to
  most-recently-used, least-recently-used entries evict first, lowering the
  entry limit in settings trims excess entries at once (and setting
  `cacheEntries = 0` disables caching and clears resident entries immediately),
  and keys differ across `siteId`, `contextRevision`, `normalizationRevision`,
  `questionDigest`, `language`, and `modelTupleHash`.
- **B5.** Given `DecisionSettings` v2 and `InferenceRuntimeStatsAccumulator` in
  `SafariWebExtensionHandler` ([ADR-0097](../../adr/0097-r1-advanced-inference-settings-and-local-tuning-stats.md)),
  when uncached posts reach `classificationCapPerMinute`, then excess uncached
  items return non-retriable `capReached` while cache hits still succeed;
  under `keepVisibleCacheOnly`, predictive drop (`remainingMs < lastDecodeMs`)
  and native `lateCacheOnly` suppression hold, whereas under `dimWhenReady`
  predictive drop is disabled for `remainingMs > 0` and late completions return
  normal dim commands; and accumulated counters flush coalesced with zero
  timers to generation-scoped `Sensitive/inference-stats-g<N>.json` (reading
  `statsResetGeneration` from `DecisionSettingsRecord` with zero extra hot-path
  file reads; preserving previously flushed `g<N>` totals across `.appex`
  process recycling via at most one load per PID; adopting `N+1` in memory on
  the next message while leaving stale `g<M>` files untouched until the next
  coalesced flush prunes them so generation adoption performs zero filesystem
  ops and an interleaved in-flight `g<N>` flush can never overwrite or
  resurrect `g<N+1>` after **Reset stats** or `041a` local reset; and silently
  ignoring lock-time `257` without failing inference or triggering
  `Paused(locked)`).

## Architecture checks

- **A1.** Given an import of DecisionKit from a module other than
  `model-management`, and an import of `BasalRuntime` from its Domain, when
  DEP-01 runs, then each fails naming the import.
- **A2.** Given the product's SwiftPM graph, when it is listed, then
  llama.cpp reaches the app only through the pinned DecisionKit, and no
  product target holds llama.cpp, a format-2 rule or a contract check.
- **A3.** Given `perf/memory-ledger.yaml` with the `decision-engine`
  entries, when PERF-03 runs, then it adds the pinned engine peak, or the
  engine ledger's sum until that peak is measured, to the product's entries
  against the profile cap.
- **A4.** Given a change that moves the DecisionKit pin, when the
  protected-path policy runs on it, then the build waits for a maintainer
  ([section 20.4](../../20-enforcement.md#204-protected-paths)).
- **A5.** Given the pinned `DecisionKit` / `llama.cpp` notices and `011`'s
  `tools/repo gen-acknowledgements`, when Acknowledgements are regenerated,
  then `DecisionKit` / `llama.cpp` attributions appear without hand-edited
  drift (`GEN-01`).

## Seeded deviations

On disposable branches:

- Prepare the artifact in the handler on `NeedsPreparation`: B3 fails.
- Import DecisionKit from `content-filtering`: A1 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1 to A5 and the deviations above. The port's rules that only the
active filter of the request's domain is asked, up to three questions per item on
iPhone and iPad and up to nine on the Mac ([ADR-0066](../../adr/0066-three-ios-nine-macos-questions.md)), and
that the probability cache is keyed by the model tuple have no observation
point here, because a question exists only inside a filter, which arrives
with task 073; 073-bdd B7 and B9 check them. The handler rules of
active-tab scheduling also need the activation tokens of task 075, and
075-bdd B8 checks them.
