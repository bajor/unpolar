---
id: "072a"
trail: I
repository: github.com/bajor/unpolar
depends_on: ["071a", "078b", "039", "040a"]
status: Planned
---
# 072a. Pin the engine and serve decisions through the port

**[design choice]** The app plugs the engine in by one protected pin and one adapter, prepares models in the containing app, and maps in the handler only what its own build prepared.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Release scope](../../25-roadmap.md#254-releases-after-bootstrap), [ADR-0034](../../adr/0034-inference-ships-in-r1.md) and [ADR-0037](../../adr/0037-inference-repository.md)
- [Shared design](../../30-inference-placement.md#302-shared-design) and [lifecycle and recovery](../../30-inference-placement.md#306-lifecycle-fallback-and-recovery)
- [Allowed dependencies](../../05-monorepo.md#56-allowed-dependencies)
- [Memory ledger](../../29-device-performance.md#294-memory-ledger-and-weight-mapping)

## Deliver

1. Pin `DecisionKit` to the qualified release tag from task `078b` in
   `Package.resolved` using the public HTTPS release mirror
   `github.com/bajor/unpolar-inference` as the primary SwiftPM source
   (so OSS clones `OSS-01` and hosted `macos-26` CI resolve without
   Entire auth, [ADR-0067](../../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md)),
   extend `tools/repo check-pins` (introduced for `@unpolar/sites` in `037`), wire `tools/repo check-models` (`MODEL-04`,
   `MODEL-08`, `DEC-02`) and `make check-artifact PROFILE=<ios-decision|macos-decision> [PAYLOAD=...]`
   (`MODEL-05`, `TOK-01`, routing `ios-decision` on headless `macos-26`
   through Metal-free `decisions-reference`), and expose Makefile targets
   `make check-models` (running `tools/repo check-models`)
   and `make check-conformance` (`DEC-01`: `decisions serve` + `basal-selfcheck`
   against the pinned `DecisionKit` on bundled defaults on `floor-mac`) to
   run the pinned `decisions check` on the bundled defaults fetched by task
   `071a` (`@REQ-MODEL-CHOICE` for R1 stock defaults, `@REQ-MODEL-ATOMIC`,
   `@REQ-ONE-TRAINING`, plus `BUDGET-04` bounds in `perf/budgets.yaml`), and measure the full
   production Swift `SafariWebExtensionHandler` peak across 3 fresh PIDs on
   `floor-ipad` with a filled `2.0 MiB` result cache (verifying `>= 6 MiB` headroom
   under the `124 MiB` cap per [ADR-0072](../../adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md); pulling `O07` into R1 if headroom falls below `6 MiB`,
   consuming `engine_load_increment_bytes` from task `078` and finalizing
   product `incremental_load_reservation_bytes` in `perf/memory-ledger.yaml`
   against the measured post-unload Swift handler footprint).
   Add the `decision-engine` entries to `perf/memory-ledger.yaml` and set
   `handler-baseline.max_bytes` to `0` (preserving `measured_standalone_bytes`,
   since `engine_peak_mib` includes the runtime peak) so PERF-03 checks the
   pinned engine peak without double-counting, and implement `PromptFitPort`
   over `DecisionKit`'s lightweight tokenizer counter API (task 068, zero GGUF
   and zero Metal shaders) for `filter-settings` (tasks 073 and 074).
2. In `model-management`, provide `content-filtering`'s policy-free
   `InferencePort` (`withPrefilledState(item: BoundedItem, siteId: SiteId, maxStateTokens: Int, modelTuple: ModelTuple) { session in session.ask(question: PromptQuestion) -> FilterObservation }`)
   exactly as [section 7](../../07-module-catalog-contracts.md#important-boundaries)
   defines it over `unpolar-inference`'s `DecisionEngine.withStateSession(stateText: String, maxStateTokens: Int, modelTuple: ModelTuple)`
   (defining product-side mirror DTOs `ModelTuple`, `PromptQuestion`, and
   `FilterObservation` in `shared/contracts` and adapting them in
   `model-management` to `DecisionKit.DecisionContract` types while keeping
   `model-management` the sole importer of `DecisionKit` per `DEP-01`;
   supporting lazy per-language `seq 0` prefix caching under `n_seq_max = 2` for
   questions on an item, re-prefilling `seq 0` on each EN↔PL language
   transition, and checking `FilterGate.covers` after each question in
   `content-filtering` (`073`) to exit early on the first match
   while reusing the prefilled state and asking at most 3 questions per item on
   iOS/iPadOS and 9 on macOS ([ADR-0066](../../adr/0066-three-ios-nine-macos-questions.md)))
   on a process-wide `static let shared`
   singleton in `SafariWebExtensionHandler` on iOS/iPadOS (`DecisionEngine`, LRU cache,
   serial executor, `latestActivationToken`) so new `beginRequest(with:)`
   instances share resident state (on macOS, card [072m](072m-macos-persistent-xpc-inference-service.md)
   mounts `BasalRuntime` in the persistent XPC service `app.unpolar.macos.inference-xpc`
   behind this exact unchanged `InferencePort` / `DecisionEngine` contract).
   In the containing app ("Try it", task 074), serialize `ModelPreparation` and
   "Try it" inference on one serial actor (blocking "Try it" until a valid
   `PreparationStamp` exists), and unload the preview `DecisionEngine` on both
   `scenePhase == .background` (iOS/iPadOS) **and** idle timeout (iOS/iPadOS
   Split View / Stage Manager as well as macOS) so two processes never hold
   duplicate contexts concurrently. Key the LRU probability cache (bounded by `DecisionSettings.cacheEntries` and `2.0 MiB`; when `cacheEntries == 0`, disable caching and clear resident entries immediately) by
   `(siteId, itemDigest, contextRevision, normalizationRevision, questionDigest, language, modelTupleHash)`
   ([section 9](../../09-data-architecture.md#cache-identity-and-lifetime)),
   never the cover decision. Enforce the sliding-minute uncached-post cap
   (`DecisionSettings.classificationCapPerMinute`, returning non-retriable
   `UndecidedReason.capReached` when exhausted), predictive admission drop
   (`remainingMs < lastDecodeMs` active under default `keepVisibleCacheOnly`
   and disabled under `dimWhenReady`), and native post-timeout suppression
   (`UndecidedReason.lateCacheOnly` under `keepVisibleCacheOnly` vs normal
   `PresentationCommand(dim)` under `dimWhenReady`). Maintain the single-writer
   process-wide `InferenceRuntimeStatsAccumulator` inside
   `SafariWebExtensionHandler` (`.appex` on both iOS/iPadOS and macOS; `072m`
   XPC contract stays unchanged) with zero timers, zero extra hot-path syscalls
   (reading `statsResetGeneration` directly from `DecisionSettingsRecord` on
   each request), loading existing `Sensitive/inference-stats-g<N>.json` at
   most once per `.appex` PID (on cold singleton init or lazily before the
   PID's first flush, zero per-request reads, so flushed totals survive
   `.appex` recycling on both iOS/iPadOS and macOS), piggybacked
   `prefetchedEnteredViewportDelta` consumption (discarding deltas attached to
   stale-revision messages), and best-effort coalesced atomic flush to
   generation-scoped `Sensitive/inference-stats-g<N>.json` (`>= 30 s` or `>= 50`
   events, local `.appex` LRU cache-drop memory pressure, in-process model
   unload on iOS/iPadOS, or `.appex` `SIGTERM`; adopting `N+1` in memory on the
   next message with zero filesystem ops and pruning older `g<M>` files only on
   flush, while silently ignoring lock-time `257` or `ENOSPC` without failing
   inference or transitioning to `Paused(locked)`. On macOS, `.appex` counts
   only events it observes directly — local LRU cache drops via `.appex`'s
   memory-pressure source and `ModelUnavailable(memory)` replies returned over
   `InferencePort` — without claiming to intercept silent idle unloads inside
   `072m`'s XPC service;
   [ADR-0097](../../adr/0097-r1-advanced-inference-settings-and-local-tuning-stats.md)).
   Follow [active-tab scheduling](../../30-inference-placement.md#active-tab-scheduling)
   and handle native `Warmup(token)` / handler scheduling (while `075` wires
   browser `Activated` from `042`/`050`): on
   iOS/iPadOS keep `NSExtensionContext` open during cold load (never return
   early mid-load and trigger `SIGSTOP`; use `llama_model_params.progress_callback`
   with a monotonic deadline for the ~3 s synchronous `Warmup` cap on `pico-t`
   when Safari serializes `sendNativeMessage` per `023`, serve
   `Paused(warmingUp)` directly from JS `background`'s `warmingUp` flag, and
   default mobile `ItemBatch` responses to returning all ready cache hits plus
   at most one uncached decode — `deferred` for remaining eligible items in the
   batch — so a ready visible item never times out past 5 s while a second item
   decodes and control messages wait at most one item decode), while
   on macOS bound cold load/shader compilation up to `load_warmup_timeout_ms`
   (default 15,000 ms, returning immediately when resident); route control
   messages (`GetSiteStatus`, `SetSiteFiltering`, `SetFiltering`, `MarkSeen`,
   `Supersede`) outside the serial inference executor so popup UI never blocks
   behind `Warmup` or decode ([ADR-0064](../../adr/0064-architecture-review-hardening.md)
   decision 5).
3. Prepare in the containing app at launch through `ModelPreparation`, writing
   only the tiny 5-field `PreparationStamp` (no `OS build` or `app build
   number`, ADR-0064 decision 11) into the App Group `Sensitive/` container while mapping
   bundled defaults read-only directly from `UnpolarBundledModel.framework`
   (task 071a, zero weight duplication). Expose the active validated artifact
   identity through `model-management` (wired into `041a`'s read-only
   **Legal & About** active-model provenance row in task `074`), and extend
   `tools/repo gen-acknowledgements` (from task
   `011`) to include the pinned `DecisionKit` / `llama.cpp` notices. In the
   native handler compare the stamp with the build's engine constants before
   mapping: propagate `NSFileReadNoPermissionError` (`NSCocoaErrorDomain` 257
   while screen-locked) on `PreparationStamp` or any `Sensitive/` store as
   `AppGroupStoreError.locked` -> `SiteStatus.Paused(locked)` (fail-open, zero
   toolbar badge `"!"`); on `NeedsPreparation` map nothing, dim nothing, and return
   `Unavailable(needsPreparation)`, and have the `platform/web-extension`
   background script set the short Safari toolbar badge (`"!"` via
   `browser.action.setBadgeText({ text: "!" })`) for **both** launch-required
   paused states (`Paused(agreementMissing)` and `Paused(needsPreparation)`),
   rendering the matching popup prompt to open the app (cleared once consent is
   `current` and `ModelReadiness` is `ready`).

## Verification and evidence

DEP-01 fails an import of DecisionKit from any module but `model-management`,
and an import of `BasalRuntime` from its `Domain`. MODEL-08's product fixture:
a pin at an untagged revision fails. MODEL-03's update journey in SMK-01
verifies that (a) a routine app-build-number-only update keeps filtering
uninterrupted (ADR-0064 decision 11), and (b) an update changing a stamp-bound
field (`artifactDigest`, runtime binary digest, tokenizer digest or `n_ubatch`)
without launching the app leaves pages unchanged with the toolbar badge asking
to open the app, then resumes after launch. PERF-06 counts prompts and
re-classifications per fixture.

## Stop conditions

Do not copy, vendor or reimplement an engine, a format-2 rule or a contract check here, and do not move the pin in the same change as a feature. The handler never prepares an artifact itself: the first load of a session cost 4.9 s **[measured, M-2026-11-11]**.

## Acceptance

The app runs inference only through the pinned engine, the pin is protected and checked, and the handler maps only artifacts its own build prepared.
