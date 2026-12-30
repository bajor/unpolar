---
type: ADR
status: Accepted
amends: "0019, 0027, 0034, 0038, 0045, 0046, 0052, 0053, 0055, 0056, 0057, 0058, 0060, 0061, 0062 and 0063 (architecture review hardening)"
amended_by: "0065 (one required mobile floor device), 0067 (live unpolar-architecture orchestrator, HTTPS binary/model hosting, locked 1200/2400 window, pre-push verification skill), 0068 (reverse unpolar-sites folding sub-clause of decision 16; restore et/unpolar/unpolar-sites in R1 via github.com/bajor/unpolar-site-releases), 0069 (R1 ends with TestFlight external beta and website invitations), 0071 (R2 free opt-in collection, capture sync and self-export move back to public host; R2 BYOM opens beyond basal), 0073 (informational R1 PERF-09 regression deltas and iPad-only physical PERF-09 / perf-check), and 0079 (local-only pre-push app E2E gate SMK-02 with npx e2e), 0081 (collection, CloudKit and Premium seams removed), 0083 (deterministic inference DEC-03 withdrawn), 0097 (late post-timeout visible dimming made user-configurable via lateDecisionAction defaulting to keepVisibleCacheOnly, plus Advanced settings and Sensitive/ local tuning stats)"
---
# ADR-0064: Architecture review hardening — runtime, Safari, scope and verification fixes

**Amended on 2026-12-10 by [ADR-0065](0065-single-mobile-floor-device.md), [ADR-0066](0066-three-ios-nine-macos-questions.md), [ADR-0067](0067-live-architecture-orchestrator-and-pre-r1-hardening.md), [ADR-0068](0068-sites-repository-in-r1-and-github-releases.md), and [ADR-0069](0069-r1-testflight-beta-and-website-invitations.md), and on 2026-12-30 by [ADR-0097](0097-r1-advanced-inference-settings-and-local-tuning-stats.md):**
`33.4` closed on `floor-ipad` (`iPad Air M3`, eliminating the physical `floor iPhone Air` requirement), domain filters allow up to `3` iOS/iPadOS and `9` macOS questions, `unpolar-architecture` stays permanently live while R1 engine assets publish via `github.com/bajor/unpolar-inference-releases`, `et/unpolar/unpolar-sites` is restored from the start of R1 strictly for `x` and `instagram` via `github.com/bajor/unpolar-site-releases` (reversing only the `unpolar-sites` folding sub-clause of decision 16), R1 ends with a TestFlight external beta release and website invitations rather than App Store publication, and decision 5's no-dim-after-timeout rule becomes the default of user-configurable `lateDecisionAction` (`keepVisibleCacheOnly` vs `dimWhenReady`) inside Settings → **Advanced** alongside zero-overhead local tuning stats in `Sensitive/`.

## Context

On 2026-12-09 UTC a full cross-document review of the architecture against
its raw telemetry in `docs/measurements/` and platform constraints identified
hard implementation walls and direct cross-document contradictions introduced
across the rapid sequence of pivots (`ADR-0055` through `ADR-0063`). The
owner approved fixing every verified wall and contradiction except the
June 2027 schedule and task ordering.

## Decision

### 1. Memory ledger, BLAS scratch and runtime governor

1. **`blas-scratch-during-decode` (`26.9 MB`) is `charge: steady`, not
   `transient` [verified, M-2026-11-27].** Raw telemetry
   (`iphone-candidate-d-1.jsonl` lines 6 and 13: `112.71 MB` after decode vs
   `112.84 MB` peak, `113.25 MB` at end) proves `ggml-blas` retains its work
   buffer until context destruction. `decision-profiles.example.yaml` updates
   `allocator-overhead-not-attributed` to match the `119.16 MB` floor iPhone
   peak (`M-2026-11-27`), and `n_ubatch = 128` (`127.68 + 6.0 = 133.68 MB >
   130 MB`) is dropped as an R1 `ios-decision` candidate.
2. **Governor footprint signals use available headroom, not flat 80%/90% of
   130 MB [design choice].** Because steady between-items footprint on iOS
   exceeds both `104 MB` (80%) and `117 MB` (90%), flat cap percentages would
   wipe the cache and unload the model after every post. Between items, the
   governor drops the result cache when `os_proc_available_memory() < 35 MB`
   or footprint exceeds `cap - 4 MB`, and unloads the model on
   `os_proc_available_memory() < 20 MB`, cap breach, or an iOS memory warning.
3. **`33.4` and `O07` contingency [design choice].** Real Swift
   `SafariWebExtensionHandler` measurement (`33.4`) precedes R1 runtime
   qualification; if `33.4` leaves less than `6 MB` headroom under the 130 MB
   cap, card `O07` (replacing `ggml-blas`'s 26.9 MB buffer with direct Q8_0
   CPU matmul) pulls into R1.
4. **Mac Metal speedup retracted pending measurement [verified].**
   `M-2026-11-24/REPORT.md` lines 163 and 175–176 show Metal active (`460 ms/q`)
   was slower than Metal off (`134–169 ms/q`), not 1.5x faster. `macos-decision`
   backend choice (`GGML_METAL=ON` with `n_gpu_layers=-1` vs `OFF`) and
   `n_ubatch` (`64`/`128`/`512`) stay `[assumption]` until benchmarked on the
   floor Mac in card `078`.

### 2. Inference scheduling, prompt fit, tokenizer window, calibration and determinism

5. **Decouple model loading from per-post admission deadlines [design choice].**
   An incoming sighting never prevents model load by expiring before load
   starts: `Activated` or the first sighting triggers an asynchronous model
   load under a separate `load_warmup_timeout_ms` (default 15,000 ms), avoiding
   cold-start livelock when `cold_load_ms + decode_ms > timeout_ms`. Late
   decisions that finish after a visible post's timeout are cached for scroll
   back but do not dim a post the user has already been reading past `timeout`.
   `item_latency_p95_max_ms` (`5,000 ms`) measures per-item decode time, not
   queue wait on a multi-post viewport.
6. **Exact `pico-t` token fit check at filter save [verified].** Character
   limits alone do not guarantee fit inside `n_ctx = 1,024` for dense Polish
   diacritics or punctuation (`ADR-0053` decision 5 retracted, and `33.7`'s
   archived `prompt_fit.py` stripped all Polish diacritics). Filter
   construction enforces an exact `pico-t` token budget check on the rendered
   filter plus minimum post allowance.
7. **Model-independent storage window in UTF-8 bytes / Unicode characters
   [design choice].** Replaces the conflicting `storage_token_limit` rules of
   `docs/09` (`pico` tokens) and `docs/30` (active model tokens). Capture and
   state storage cut by a fixed Unicode character / UTF-8 byte cap; each
   active model then caps its own prompt to fit `n_ctx`. No standalone capture
   tokenizer is needed beside the engine, retiring experiment `33.5`.
8. **Polish+English balanced `pico-t` trim and R1 stock calibration
   [design choice].** `trim_vocab.py` preserves high-frequency Polish subwords
   alongside English instead of sorting purely by global Qwen3.5 BPE merge
   rank. In R1 (`No corpus`), stock `pico-t` ships with its primary's stock
   calibration temperatures (refitting calibration applies to R2 trained
   models); `ADR-0060`'s UI help states "answer probabilities from the model"
   without claiming refit calibration for R1 stock `pico-t`.
9. **Determinism (`DEC-03`) and `G1` / `HateCheck` fixes [design choice].**
   `docs/30` no longer calls `llama_memory_seq_cp` "exact" (measured drift
   `3.59e-03` on iPad, within `MODEL-05`'s `0.01`). `DEC-03` (`docs/35`)
   enforces bit-exact repeatability across repeated executions of the
   canonical production path (fixed split/chunk boundaries), and `docs/34`
   cards `O05`–`O12` record repeatability impact. Gate `G1` (`docs/34.6`) is
   evaluated against the adopted post-`O05`/`O07`/`O08` Branch A profile, not
   raw `B0`. In R2 `8.9`, immutable `HateCheck` predictions are cached by
   `(model_tuple_hash, retention_suite_digest)`.

### 3. Safari Web Extension, persistence, X and Instagram plugins

10. **R1 atomic file persistence (no SQLite WAL in extension handler) [design
    choice].** To prevent iOS `0xdead10cc` `SIGKILL` crashes from held SQLite
    WAL or `flock` locks under `NSFileProtectionComplete` when an extension
    suspends, R1 stores consent, `UserPreferences`, `FilterRevision`,
    `DecisionSettings`, `DeviceSiteState` and `PreparationStamp` as small
    immutable revisioned files written atomically via temp-file + POSIX
    `rename(2)` (`expectedRevision` compare-and-retry on writes, wrapping any
    containing-app `NSFileCoordinator` write call in
    `ProcessInfo.performExpiringActivity`) and read lock-free via
    `open`/`read`/`close` (zero `NSFileCoordinator` XPC calls on the `.appex`
    read hot path) within each `beginRequest`. In R2 Premium, SQLite
    uses strict open-transact-close per request, model GC uses versioned
    directories without long-lived `flock` leases, and `ADR-0046` keeps
    `NSExtensionContext` open (~10 ms) on a dedicated redaction queue with
    optimistic UI feedback. `docs/30.6` distinguishes OOM from screen-lock or
    suspension kills synchronously via short inter-process elapsed time and
    pre-decode headroom heuristics on a
    `NSFileProtectionCompleteUntilFirstUserAuthentication` in-flight marker
    (keeping `MetricKit` asynchronous in the containing app per `29.10`).
11. **`PreparationStamp` without `OS build` or `app build`, read-only bundled
    weights [design choice].** `PreparationStamp` binds to `(artifactDigest,
    DecisionKit/ArtifactValidation version, runtime binary digest, tokenizer
    digest, n_ubatch)` — never `OS build` or `app build number` — so routine
    OS patches and selector updates do not silently pause filtering. Bundled
    defaults are mapped read-only from the signed bundle (only the tiny stamp
    lives in the App Group container), avoiding `1.15–1.62 GB` disk
    duplication; `NeedsPreparation` sets a toolbar badge.
12. **Combined effective revision check, `Window` piggyback and visual layout
    ordering [design choice].**
    - The revision check carries a single combined effective revision covering
      `(preferencesRevision, consentRevision, filterRevision,
      decisionSettingsRevision, modelGeneration, importedSiteRevision)` and
      triggers on `visibilitychange`, `windows.onFocusChanged`,
      `tabs.onActivated` and `window.focus` (covering macOS/iPadOS side-by-side).
    - Every `ItemBatch` piggybacks the compact `Window` snapshot and passes
      relative `remainingMs` (converted to `ContinuousClock.Instant` in Swift);
      background startup sends `Supersede(newToken)` and the handler enforces
      its own queue bound.
    - Virtualized feeds (X, Instagram) are ordered by visual
      `IntersectionObserverEntry.boundingClientRect.top` (not
      `compareDocumentPosition`), effective lookahead is
      `min(N, mountedBelowCount)`, and a `WeakMap` strips dimming synchronously
      when a recycled container's `itemId` or `contentRevision` changes.
    - R1 forbids `optional_host_permissions` entirely (`https://*/*` enters
      only in R2 with imported sites).
13. **X canonical domain alias and Instagram `EmptyText` vs `Degraded` [design
    choice].**
    - A bundled `plugin.json` may declare canonical domain aliases
      (`twitter.com` -> `x.com`) so X exposes one filter slot instead of two,
      and matches `https://mobile.x.com/*` and `https://www.x.com/*`.
    - `plugins/instagram` scopes R1 to Home feed, single-post/reel permalinks,
      and (amended 2026-12-30 by owner authorization in `@unpolar/sites v1.2.0`)
      expanded post comments (`reads: ["post captions", "post comments"]`),
      while keeping Explore/Profile grids idle (`EmptyText` for valid
      captionless media posts skips without `Degraded`; `Degraded` reports only
      structural breakage).

### 4. Product boundary, privacy, R2 sync/export and verification streamlining

14. **`CFG-01` vs `PRIV-03` resolution [design choice].** When
    `collection = off` on a device, that device neither writes nor pulls
    collection records through CloudKit (viewing/removing rows already stored
    locally remains available). This satisfies `PRIV-03`, `31.1 item 3` and
    `CFG-01` without contradiction. R2 export preview warns when marks synced
    from other devices are paired with only the exporting device's filters,
    and retention UI discloses cross-device tombstone effect.
15. **Two-language Premium seam, R1/Free vs Premium legal split and GDPR R2
    gate [design choice].**
    - `unpolar-premium` composes via both a closed Swift package (using
      on-device StoreKit 2 `Transaction.currentEntitlements` JWS cached in App
      Group) and a closed TypeScript Web-Extension plugin package. `REL-01`,
      `OSS-01`, `FREE-01` and `SEC-01` distinguish the public open-source
      build (zero StoreKit/CloudKit/collector code) from the R2+ App Store
      freemium binary (runtime-gated for non-subscribers).
    - `docs/31.5` splits cleanly into R1/Free (local-inference notice and
      Terms only — zero mention of collection, marks, OK samples, personal
      models, imported sites, exports, iCloud or Premium) vs R2+ Premium
      (unbundled consents per GDPR Art. 7(2)/(4)).
    - `Civil Comments` is marked `Conditional` pending GDPR Art. 6/9 legal
      review, and R2+ Premium cloud training explicitly requires formal legal
      counsel and a completed DPIA (removing the "no-lawyer" assumption for
      R2+ third-party post transfers) or must run solely on user-owned
      hardware.
    - If `pico-t` fails R1 qualification, R1 ships **macOS only** (never an
      empty iOS build that violates App Review Guideline 4.2).
16. **Streamlined R1 gates, native behavioral tests, `P09` docs-only
    exclusion and R1 repo consolidation [design choice].**
    - `docs/20-enforcement.md` separates **R1-Essential** PR gates from
      Nightly/Advisory/Post-R1 gates: `MUT-01` and `FORM-01` move to
      Nightly/R2; `DIAG-01`, `STYLE-01` and `PERF-12` become
      advisory/weekly rather than pre-push blockers, while `SKL-02` remains
      blocking via `POL-01` (`policy-gate` protected-path approval) without
      forcing separate skill-only PRs for every added gate; `P04`/`P05` per-component
      drift skills and `P13` two-commit evidence files are retired in favor of
      `DEP-01`, `OWN-01`, `AGENTS.md` and CI/trail evidence.
    - `BDD-01` uses native **Swift Testing (`@Test`), Vitest and XCUITest**
      behavioral acceptance tests inside each implementation PR instead of
      blocking on an unqualified Swift 6 Gherkin `.feature` runner.
    - `CMT-01` total comment ban is replaced by suppression-comment bans
      inside `LINT-01` (preserving `ponytail`, docstrings and FFI safety
      comments while blocking `swiftlint:disable`, `eslint-disable`, `noqa`
      and `type: ignore`).
    - `P09` restores the `docs-only` / non-app-closure exclusion and moves
      physical device benchmarks (`floor-mobile` + `floor-mac` since
      [ADR-0065](0065-single-mobile-floor-device.md)) from local `pre-push` to
      `main`, nightly and explicit perf branches.
    - `unpolar-sites` folds into `et/unpolar/unpolar`
      (`features/content-filtering/sites/`) for R1 (re-extracting only if R2
      imported-site publishing needs a separate repository), while
      `unpolar-inference` stays separate; `unpolar-pin-bump` (`078c`) changes
      from hourly auto-merge to manual/weekly bumps.

## Follow-up measurements (2026-12-09 and 2026-12-10 UTC)

Four targeted measurements recorded in
[M-2026-12-09](../measurements/2026-12-09-review-measurements/index.md)
verified and narrowed the open runtime items from this ADR:

- **Item 3 (`33.4` and `O07`):** `33.4` ran inside the real
  `SafariWebExtensionHandler` on the physical floor iPad Air M3 (`iPad15,3`,
  iPadOS 26.6.2) and **passed**: peak `107.89 MiB` (`113.13 MB`) against the
  measured `180.00 MiB` (`188.74 MB`) Jetsam cap (`72.11 MiB` headroom),
  `2,924.2 ms` for 10 filters (`s256`), `0.00` probability diff vs the app
  process, and clean release to `5.70 MiB` (`5.98 MB`) after freeing the model.
  Separately, `GGML_BLAS=OFF` freed `25.6 MiB` (`113.4 -> 87.8 MiB`) at a
  `1.99x` Q8_0 latency cost (`2,817 -> 5,593 ms`) and `0.025–0.031` probability
  delta vs Accelerate BLAS. Physical **floor iPhone Air** `33.4` remains open.
- **Item 4 (Mac Metal vs CPU):** Full Metal offload (`n_gpu_layers = -1`) on
  the floor Mac (`Mac16,12`, M4) is **2.49x–3.12x faster** than CPU+BLAS
  (`337.1 ms` and `224.9 MiB` / `235.8 MB` peak at `n_ubatch = 128` for 3
  filters `s256` vs `818.5 ms` CPU `u512`), passes `MODEL-05` (`0.0017 <= 0.01`,
  `100%` argmax) and `DEC-03` (`0.00`), and confirms `n_gpu_layers = 0` with
  Metal linked is strictly slower (`1,358.4 ms`) than CPU-only.
- **Items 6 and 7 (`33.7` real Polish diacritics at 5 answers):** Confirmed
  that adversarial ADR-0053 diacritic strings (`ŹĆŃŚĄĘŁÓŻ`, 300 + 5x60 chars)
  consume `1,081 pico-t` tokens with a 0-char post (proving token-fit validation
  at filter save is mandatory), while real Polish max 5-answer filters fit a
  `1,200`-char (`1,293 B`) window at `901/1,024` tokens (`123` headroom) and
  `1,400` chars at `993/1,024` (`1,600` overflows at `1,076`).

## Consequences and verification

- Every affected section, ADR, spec under `docs/specs/`, agent guide under
  `agents/unpolar/` and active R1 task card is updated to match this ADR.
- On 2026-12-10 UTC a final pre-implementation audit reconciled the remaining
  drift across the R1 backlog DAG, core architecture contracts, specs and agent
  guides: folded the blocking `-bdd` cards into inline behavioral specs on their
  source cards, withdrew retired cards (`010a`, `P04`, `P05`, `P13`) and
  deferred `036b`, moved `036a`/`045` into `et/unpolar/unpolar`, fixed Group I
  and Group F ordering (`066a -> 069 -> 067 -> 068 -> 070 -> 072 -> 071 -> 078
  -> 078a -> 078b -> 071a -> 072a`; split `050` / `050b`), closed the read-only
  embedded model bundle (`UnpolarBundledModel.framework`), `PromptFitPort`,
  `DecisionEngine` prefix-session and `ItemDecision.Covered(question:)`
  contracts, added missing R1 cards (`041a`, `050b`, `062a`, `071a`), split
  `docs/31.6` legal texts for R1 vs R2+, and reconciled all `docs/specs/` and
  `agents/` files with ADRs `0055`–`0066`.
- The June 2027 schedule and task ordering in `docs/34` and
  `docs/optimization-delivery/` are unchanged by this ADR.
