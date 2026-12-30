---
type: Architecture View
status: Proposed
---
# 7. Contract-first component specification

**[user requirement, 2026-12-21 UTC; amended 2026-12-26 UTC by ADR-0087 and ADR-0088]**
In R1–R6 no release has a collection, sync, export, billing, or personal-training
contract; R7 introduces opt-in local-only pair collection and user self-export
contracts (`r5-local-pair-store.schema.json`, `r6-local-export.schema.json`,
[ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)),
and R8 sketches an optional one-time paid (never subscription) ephemeral
automated training transfer contract (`r7-training-job.schema.json`, gated by
`R8-01`, [ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)).
CloudKit sync and subscriptions remain forbidden in every release.
`ModelArtifactSource` is the single import path for the project's releases,
external/R7 dense models, and R8 delivered personalized models.

**[design choice]** These are normative language-neutral contracts for subsequent
schema and binding PRs, not implemented APIs. Each feature owns its contracts
under `features/<id>/`; messages that cross languages live in `shared/contracts`.
The decision contract, model validation and the preparation stamp belong to
`DecisionKit` in the inference repository, which the product pins by tag
([ADR-0037](adr/0037-inference-repository.md)); the rows below name it as owner.
Each message has a versioned schema and golden JSON fixtures. Swift and
TypeScript types are written by hand and must decode and re-encode every fixture
(CON-01 in [section 20](20-enforcement.md)). Code generation is added only if the
fixture approach fails in practice; it is one more tool to pin and qualify.
Invariants are enforced at construction in every language.

The [secure delivery protocol](32-secure-training-model-delivery.md) owns the
release wire schema, signed release trust and installation.
Contracts apply at their [scheduled release](25-roadmap.md#254-releases-after-bootstrap):
R1 is inference only, R2 ships the project's own modular Rust engine,
compatible custom dense model import ships to everyone in R5 (gated by
`BYOM-01`), the project's training contracts (`local-training`) apply from
R6, R7 adds opt-in local pair collection and strictly local off-app personal
fine-tuning contracts (`R7-01`, `ADR-0087`), and R8 sketches optional one-time
paid
ephemeral automation contracts (`R8-01`, `ADR-0088`).

The design uses domain-specific types, validated construction and separation of
pure decisions from effect interpretation, consistent with suitable ideas in
[Alexander Granin's functional design materials](https://github.com/graninas/Functional-Design-and-Architecture).
This is a scoped design choice, not adoption of a free-monad framework or a claim
that advanced type machinery is required in Swift, TypeScript or Python.
In R2 ([ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md),
[ADR-0085](adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md),
card [ENG-02a](r2-delivery/tasks/ENG-02a-rust-type-level-design-and-typestates.md)),
the same pragmatic type-level discipline applies to the `#![no_std]` +
`#![forbid(unsafe_code)]` Rust inference crates (`unpolar-core`,
`unpolar-admission`): validated domain newtypes (`Bytes(u64)`,
profile-parameterized `Alignment` [`Cpu64 | Page4K | Page16K`], `TokenId`,
`SeqId`, `Logit(f32)`, `TempScale(f32)`, `FiniteProb` normalizing `-0.0 -> +0.0`,
`VerifiedSha256`, `VocabDigest`-tagged `BoundedTokens`/`VerifiedQuestion`) for
domain quantities and IDs, the `AdmittedModel` -> `UnverifiedPlan` ->
`verify_plan` -> `VerifiedPlan` -> owning `BoundArena::try_alloc_once(plan)`
witness chain, the `EngineSession<'a, E: ModelExecutor, S>` typestate over
`Idle | Prefilled | Dirty` storing `SessionInner<'a, E> { needs_reset: bool }`
(without an `Option` wrapper) so `Drop` cleanly resets KV/Gated DeltaNet
buffers on abnormal drop without `unsafe` or `E0509` (paired with `HotPathHook`), sum types (`Provenance`, `Calibration`) plus
Cargo-feature backend isolation instead of `bool` flags, and the versioned
cross-platform C ABI (`UNPOLAR_STATUS_*` codes, `UnpolarByteSource`,
caller-owned error buffer, cooperative `cancel_flag`) specified in
`docs/specs/unpolar-ffi-abi.md` (while avoiding `const generic` tensor
dimensions `[B, H, D]`).

## Common contract vocabulary

- IDs are distinct opaque types, never interchangeable strings. Revisions and
  cryptographic digests identify immutable inputs. Timestamps are UTC observations,
  not conflict-resolution authority.
- `Probability` is a finite value in [0,1]; `Threshold` is a multiple of 0.05
  from 0.05 to 0.95. Bounded text has a declared Unicode rule, UTF-8 byte cap
  and profile revision. A rendered format-2 prompt fits the context the runtime
  runs in, counted with the model's own tokenizer
  ([section 30.5](30-inference-placement.md#305-filters-at-inference),
  REQ-RUNTIME-PROMPTS).
- `QuestionDefinition` (formerly conflated with `FilterDefinition`) is constructed only from a `QuestionId`, a question of 1 to 300
  characters, 2 to 5 answers, each an `AnswerId` and a text of 1 to 60
  characters distinct from the others under the bounded-text Unicode rule,
  every character of the question and the answers from the English and
  Polish filter character set of
  [ADR-0053](adr/0053-english-and-polish-filters.md), a
  non-empty proper subset of those `AnswerId`s as hiding answers, a
  `Threshold`, and — on write commands (`FilterTransition`) and in the containing app's editor, never when decoding a persisted `FilterRevision` inside `.appex` — an exact prompt-token fit check against the device's active
  model tokenizer and `n_ctx` (`pico-t` / 1,024 on iOS/iPadOS; `basal-omni-pico`
  / 2,048 on macOS) passed through `PromptFitPort`
  ([ADR-0033](adr/0033-user-filters-with-gates.md),
  [ADR-0042](adr/0042-site-filters-with-answer-choices.md),
  [ADR-0064](adr/0064-architecture-review-hardening.md)). A `DomainFilter`
  pairs one stable `FilterId`, one canonical `RegistrableDomain`, an `active` flag and an ordered list of 1 to 3
  `QuestionDefinition`s on iOS/iPadOS or 1 to 9 on macOS
  ([ADR-0066](adr/0066-three-ios-nine-macos-questions.md)). Every question
  uses this construction; an invalid one
  rejects an add, edit or replace without a partial revision
  ([ADR-0060](adr/0060-summed-dim-probability-and-threshold-help.md)). A `FilterId` is
  stable across edits, `QuestionId` across edits/moves, and an `AnswerId` across edits of its text and moves
  of its position, so reordering the answers keeps the hiding answers. The
  question digest covers only what the model is asked: the question and the
  answer texts in their order. The hiding answers, the threshold and the
  `AnswerId`s are outside it, so changing the hiding answers or the threshold
  needs no inference.
- `RegistrableDomain` is constructed only from a lowercase host, as its
  public suffix plus one label under the Public Suffix List snapshot the app
  pins, private section included: `www.example.com` gives `example.com`,
  `news.bbc.co.uk` gives `bbc.co.uk`, and `co.uk` or `github.io` alone gives
  no value. The filter revision maps each `RegistrableDomain` to at most one
  filter, so two filters for one domain cannot be constructed
  ([ADR-0045](adr/0045-one-filter-per-domain.md)).
- `DomainFilter` has no separate user-editable `name` field; UI and accessibility
  labels display its canonical `RegistrableDomain` (e.g. `x.com`) as the
  covering filter name and `QuestionDefinition.question` as the covering
  question name.
- `FilterGate.covers(observation, question)` is the one rule that decides whether a
  question covers an item: the sum of the probabilities of its hiding answers is
  above its threshold. Presentation uses it to dim an item as soon as the first
  question whose gate fires arrives; no other code compares a probability with a
  threshold.
- `Outcome<T,E> = Success(T) | Rejected(E) | Canceled(reason)`. Absence of evidence
  is `Unavailable(reason)`, never a zero score or successful empty result.
- Each effectful request carries `requestId`, `deadline`, cancellation identity
  and the expected state generation.
  The clock and generated IDs enter the pure core as explicit values.
- Errors are typed: invalid input, unsupported capability/version, stale generation,
  unauthorized, transient unavailable, resource limit, conflict and integrity error.
  A transient error supplies retry eligibility and bounded backoff metadata;
  authorization/integrity failures never retry as success or silently fall back.
- `SiteId` names one site plugin. It is constructed only from an entry of the
  generated site catalog, for a bundled plugin, or from the SHA-256 of an
  imported site document, for an imported one; the two namespaces cannot
  collide and no other value makes a `SiteId`
  ([section 6](06-plugin-architecture.md#site-plugins)). A site ID in stored
  preferences that this app version does not know, for example one written by
  a newer version before a downgrade, is kept unchanged and is inactive here.

## Important boundaries

| Contract and owner | Typed input and output | Preconditions and postconditions |
|---|---|---|
| `SitePlugin`, in `github.com/bajor/unpolar-sites` ([ADR-0038](adr/0038-site-plugins-repository.md), [ADR-0068](adr/0068-sites-repository-in-r1-and-github-releases.md); pinned via `github.com/bajor/unpolar-sites`), hosted by `content-filtering` | `PageSession + CapabilitySet -> ContentObservation[]` with presentation anchors; the host's generation-bound `PresentationCommand -> Applied | Stale | Unsupported` | The host calls it only while its site's state is `on` ([section 6](06-plugin-architecture.md#activation-on-a-page)); match approved origin; bounded extraction; preserve content/accessibility; no messaging, persistence, presentation, inference or settings logic in plugin code. The site-document engine (R1+, [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)) satisfies the same contract for every imported site: the document supplies selectors only, identity stays with the engine, and dimming and inference with the host ([section 6](06-plugin-architecture.md#the-site-document-engine)) |
| `InferencePort`, defined by `content-filtering`, provided by `model-management` | `withPrefilledState(item: BoundedItem, siteId: SiteId, maxStateTokens: Int, modelTuple: ModelTuple) { session in session.ask(question: PromptQuestion) -> FilterObservation }` (`BoundedItem = { stateText, itemDigest, contextRevision, normalizationRevision }`, `ModelReadiness`, `ModelTuple`, `PromptQuestion`, `FilterObservation`, and `PreviewQuestionDTO` are mirror value DTOs owned by `shared/contracts` per `DEP-01`; `content-filtering` orchestrates `FilterRevision` questions into `ItemDecision[]`) | Validate model/profile compatibility; probabilities identify the exact input (`siteId`, `itemDigest`, `contextRevision`, `normalizationRevision`), question and model tuple; no user text or filter text in diagnostics; resource failure leaves content revealable. `model-management` depends only on `shared-contracts` (`DEP-01`), so `InferencePort` stays policy-free and carries no `FilterRevision` or `FilterGate` types; `model-management` adapts those `shared/contracts` mirror DTOs to/from `unpolar-inference`'s `DecisionKit.DecisionContract` types inside `DecisionEngine.withStateSession(stateText: String, maxStateTokens: Int, modelTuple: ModelTuple) { session in session.ask(question: PromptQuestion) -> FilterObservation }` (keeping `BoundedItem` and `SiteId` out of `unpolar-inference`). Inside `session.ask(question:)`, format 2 resolves EN or PL per `(state, question)` and maintains the active prefix in `seq 0` under `n_seq_max = 2` (re-prefilling `seq 0` on each EN↔PL language transition — at most 1 prefill per contiguous language run; 1 prefill when all questions share a language) while `content-filtering` iterates `FilterRevision` questions, checks `FilterGate.covers(observation, question)` after each `ask(...)`, stops early on the first match while reusing the prefilled sequence state (`llama_memory_seq_cp`), and returns `ItemDecision`. The R1 engine, `BasalRuntime`, renders one format-2 `choice` prompt per asked question, with its answers as options in order, from the item's state (cut to the model-independent UTF-8/char window), asks the active filter of the request's canonical `domain` in question order (at most 3 on iOS/iPadOS, 9 on macOS, [ADR-0066](adr/0066-three-ios-nine-macos-questions.md)), reads the state once and decodes one sequence per `llama_decode` (chunking prefills over `n_batch` = 512 tokens canonically, [section 30.5](30-inference-placement.md#305-filters-at-inference)); when dense non-EN/PL Unicode state tokens exceed `maxStateTokens` (computed by the caller from `n_ctx - template - maxQuestionTokens` with `min_post_token_allowance` = 600 on iOS/iPadOS and `min_post_token_allowance` = 600 in standalone `contract/profiles.yaml`), `DecisionKit` deterministically caps the rendered state tokens **once per item** before prefilling `seq 0` so multi-question reuse never fails mid-filter (`llama_memory_seq_rm` is refused by recurrent memory), returning `Unavailable(promptTooLong)` only if template, filter, and prefill leave zero state room |
| `PromptFitPort`, filter-settings (provided by `model-management` over `DecisionKit`'s lightweight tokenizer counter API) | `MeasurePromptFit(questionDraft, answersDraft, activeModelTuple) -> PromptFitResult(filterTokens, postTokenAllowance, maxContextTokens)` (using `shared/contracts` DTOs per `DEP-01`) | Runs only in the containing app (write-time validation on `FilterTransition` and live editor counters, never invoked in `.appex` when decoding persisted `FilterRevision`), without loading model weights, opening a `.gguf` weights file, or initializing Metal shaders (implemented via a lightweight tokenizer counter over `tokenizer.json` / mapped vocabulary verified 1:1 against `llama.cpp` by `TOK-01`, so `swift test` and headless `macos-26` succeed without Metal GPU or weights), keeping `filter-settings` pure (PURE-01) and free of `DecisionKit` imports (DEP-01). Counts exact rendered format-2 overhead against the device's active tokenizer (`pico-t` / 1,024 on iOS/iPadOS; `basal-omni-pico` / 2,048 on macOS) and rejects filter saves that leave fewer than `min_post_token_allowance` (`600` tokens in `perf/budgets.yaml`) for both live editor counters and mandatory filter-save validation ([ADR-0064](adr/0064-architecture-review-hardening.md)) |
| `EvaluatePresentation`, content-filtering | Immutable observations + filter revision + the page's `SiteId` and `RegistrableDomain` + preferences + page/generation/reveal state -> instruction | Pure; dims only when `FilterGate.covers` holds for the active filter of the page's domain and names that filter ([section 8.3](08-ml-architecture.md#83-filters-and-the-cover-decision)); a threshold or hiding-answer change re-evaluates cached probabilities without inference, and an observation asked under another question digest than the filter's current one is never used; missing/untrusted evidence cannot dim; reveal/disable and current generation take precedence |
| `AgreementState`, consent | Document set (version and SHA-256 per document) + the device-local consent record (with monotonic `consentRevision`) + `Accept` or `Withdraw` -> `missing`, `current` or `outdated` and the new record | Pure; only `current` authorizes reading or filtering. Local reset remains available ([section 31.5](31-privacy-consent-and-legal-notices.md#315-notices-and-consent-before-first-use)); both `Accept` and `Withdraw` increment `consentRevision` so withdrawal immediately invalidates open Safari tabs via the combined effective state revision; a changed document version yields `outdated`; the record stays in this device's App Group store and never syncs, so each device accepts for itself |
| `PreferencesTransition`, filter-settings | Policy command, `SetFiltering(on | off)`, `SetSiteFiltering(SiteId, on | off)`, or `MarkSeen(SiteId[])` + current revision + this device's `DeviceSiteState` + site catalog + the imported-site revision -> new immutable revision and/or new `DeviceSiteState`, no change, or conflict | Never mutate detector meanings; filtering is on and an active site of either kind (non-removed bundled default or saved imported document) without a stored choice is on, so a fresh install, a restored default, and a confirmed import need no write; a stored off is changed only by `SetSiteFiltering` (or cleared when that site is removed or restored to defaults); `MarkSeen` only adds to the device's seen sites and never commits a preferences revision; a `SiteId` in neither the active catalog nor the imported-site revision is preserved and stays inactive, so an imported site can be switched exactly while its document is saved; conflicts are explicit ([ADR-0041](adr/0041-sites-on-by-default.md), [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)) |
| `FilterPreviewPort`, filter-settings (provided by `content-filtering` via `platform-apple`, using `shared/contracts` DTOs per `DEP-01`) | `PreviewRequest(previewQuestion: PreviewQuestionDTO, rows, modelTuple) -> PreviewRow[]` or `Unavailable(reason)` (`PreviewQuestionDTO = { promptQuestion, hidingAnswerIndices, threshold }` in `shared/contracts` so `platform-apple` never imports `filter-settings.Domain`); each `PreviewRow` holds the probabilities of that question's answers and whether `FilterGate.covers` holds for it | Runs only in the containing app, never in the extension; `rows` are typed or pasted text kept only in memory; uses `InferencePort` and `FilterGate.covers` exactly as page inference does for that single question (`ADR-0066`); a threshold or hiding-answer change re-applies `FilterGate.covers` to the probabilities already returned for the same question digest, and a change of the question or its answers runs the rows again; persists, logs and sends nothing; works only while the agreement is `current`; a result is shown, never stored as a label |
| `DecisionSettingsTransition`, filter-settings | Current `DecisionSettings` + revision + `UpdateDecisionSettings(timeoutMs, lateDecisionAction, windowItems, lookaheadItems, maxVisibleItems, classificationCapPerMinute, cacheEntries)`, `ResetToDefaults`, or `ResetTuningStats` -> new immutable revisioned `DecisionSettings` (`schemaVersion: 2`, carrying monotonic `statsResetGeneration` and migrating `v1 -> v2` losslessly, including non-multiples of 100 for `cacheEntries`) or rejection | Pure; validates bounds and `lookaheadItems <= windowItems` from `perf/budgets.yaml` (`decision_wait`, [ADR-0097](adr/0097-r1-advanced-inference-settings-and-local-tuning-stats.md)), increments monotonic `decisionSettingsRevision` (and `statsResetGeneration` on `ResetTuningStats` / local reset), and triggers `updateWaitSettings` without clearing probability cache except trimming excess entries when `cacheEntries` decreases or clearing when `0` (PERF-06); UI `Reset to defaults` requires explicit user confirmation |
| `TuningStatsStore` & `TuningAdviceEngine`, filter-settings / content-filtering | Atomic read/prune of generation-scoped `Sensitive/inference-stats-g<resetGeneration>.json` (`isExcludedFromBackup` on all platforms, `NSFileProtectionComplete` on iOS/iPadOS, zero wall-clock timestamps/text/domains); pure `estimatePercentileMs` + `TuningAdviceEngine.evaluate(stats, settings, bounds) -> [TuningHint]` | Sole writer is `SafariWebExtensionHandler` (`.appex`) on both iOS/iPadOS and macOS (`072m` XPC unchanged) via zero-timer coalesced flush (`>= 30 s` or `>= 50` events, local `.appex` LRU cache-drop pressure, iOS/iPadOS in-process unload, or `.appex` `SIGTERM`); `.appex` reads `statsResetGeneration` from `DecisionSettingsRecord` (zero extra hot-path syscalls), discards pre-reset `prefetchedEnteredViewportDelta`, writes only to `g<N>`, and prunes older `g<M>` files only on flush, so an in-flight flush at `g<N>` can never overwrite or resurrect stats after `ResetTuningStats` or `041a` reset advances to `N+1`; lock error `257`/`ENOSPC` on stats I/O is silently ignored; hints emit at most 2 localized notes once `decodedCount >= 20` ([ADR-0097](adr/0097-r1-advanced-inference-settings-and-local-tuning-stats.md)) |
| `FilterTransition`, filter-settings | Current filter revision + `AddFilter(RegistrableDomain, QuestionDefinition[])`, `ReplaceFilter(FilterId, QuestionDefinition[])`, `SetFilterActive(FilterId, on | off)`, `RemoveFilter(FilterId)`, or `AddQuestion(FilterId, QuestionDefinition)`, `EditQuestion(FilterId, QuestionId, QuestionDefinition)`, `RemoveQuestion(FilterId, QuestionId)` or `MoveQuestion(FilterId, QuestionId, to)` + site catalog + the imported-site revision + runtime fit limits -> new immutable revision or rejection | Pure; the revision maps each `RegistrableDomain` to at most one `DomainFilter`, on or off, and a filter belongs to exactly one domain ([ADR-0045](adr/0045-one-filter-per-domain.md)); at most 1,024 saved, filters of domains no site covers included; `AddFilter` names a domain of a pattern of an active catalog site or a saved import (R1+, [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)), or is rejected, and on a domain that holds a filter it is rejected naming that filter; `ReplaceFilter` removes the named filter and saves the new one, active, with a new `FilterId` on the same domain, in one revision, and is rejected when the domain no longer holds the named filter; question commands address questions by stable `QuestionId`, never leave a filter without a question, and are rejected past three questions on iOS and iPadOS and nine on macOS ([ADR-0056](adr/0056-filters-stay-on-their-device.md), [ADR-0066](adr/0066-three-ios-nine-macos-questions.md)); a filter whose domain no active site covers (including after removing a bundled or imported site adapter so a replacement can be imported) is preserved and inactive under "No site covers this domain" until a site covers that domain again or the user deletes the filter ([ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)); the construction limits of `QuestionDefinition` bound the longest prompt, which every active model holds (DEC-02); the revision starts empty and no command adds a filter the user did not choose; a removed filter leaves no copy, because the revision stays on its device and never syncs [ADR-0056](adr/0056-filters-stay-on-their-device.md); the revision is sensitive data (REQ-SENSITIVE-BY-DEFAULT) |
| `SiteDocument`, filter-settings | Pasted text + the generated site catalog + the current imported-site revision -> `ImportedSite(document, digest, SiteId)` or `ValidationError(field, limit)` | Pure; strict decoding with no unknown or duplicate key; every field, limit and selector of [section 6](06-plugin-architecture.md#the-site-document) is checked at construction, so no partly valid document exists, and the sites repository's conformance fixtures at the pinned commit pass with the field and limit each one names; any resolved `RegistrableDomain` already owned by an `effectivelyActive` adapter (defined under `SiteStatus` below: any saved imported document, or any bundled catalog plugin not in `removedBundledSiteIds` whose domains are not held by a saved import) is rejected naming the colliding domain and site (at most one active adapter per registrable domain, [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)), and so is a host with no `RegistrableDomain`; the site records each pattern's domain; the digest covers the exact pasted bytes; the name is the document's, and no command renames it; the type has no field for an address, a script, a file, a store or a budget |
| `ImportedSiteTransition`, filter-settings | Current imported-site revision + `ImportConfirmed(ImportedSite)`, `RemoveImportedSite(SiteId)`, `RemoveBundledSite(SiteId)`, or `RestoreDefaultSites(catalog)` -> new immutable revision (and coordinated preference-choice cleanup plan) or rejection | Pure; at most 32 imported documents saved; a newly confirmed import starts `On` (REQ-SITE-CHOICE) and emits a preference-cleanup step clearing any orphaned `Off` choice for its `SiteId` (guarding against a crash after a prior removal before preference cleanup finished); re-importing identical bytes of an already-saved document yields the same `SiteId` and no change; `RemoveBundledSite(siteId)` adds `siteId` to `removedBundledSiteIds` (tombstone), freeing its domain(s) for user imports; `RemoveImportedSite(siteId)` drops the document leaving no copy; **fail-safe durable commit ordering:** adapters commit `ImportedSiteRevision` (tombstone/removal, advancing `importedSiteRevision`) **first** and clean up `UserPreferencesRecord`'s stored choice for that `SiteId` **second** so a partial write failure can never turn an explicitly `Off` site back `On`; removing any site preserves domain filters intact ([ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)); `RestoreDefaultSites(catalog)` clears `removedBundledSiteIds`, removes only imported documents whose `RegistrableDomain` collides with a catalog default (reported in the confirmation preview), clears stored choices for restored defaults and removed colliding imports after committing `ImportedSiteRevision` (so restored defaults start on while preserving non-colliding imported sites and all domain filters); local reset (`041a`) atomically resets `documents: []` and `removedBundledSiteIds: []` with `previousRevision + 1`; only a user command changes the revision, which is sensitive data (REQ-SENSITIVE-BY-DEFAULT) |
| `SiteStatus`, filter-settings | Preferences revision + site catalog + the imported-site revision + `AgreementState` (from `consent`) + pure `ModelReadiness` (`ready | warmingUp | needsPreparation | unavailable(ModelUnavailableReason)`, owned by `shared/contracts`) + per-site Safari access (`granted`, `notGranted` or `unknown`) + current page's plugin health (`ok | degraded(DegradedReason)`) + the filter revision + this device's `DeviceSiteState` + store lock flag (`locked` on `NSFileReadNoPermissionError` 257, or `storageError` on corrupt store / unknown schema version per `058`) -> one `SiteStatus` per `effectivelyActive` site, with the count of its active questions | Pure; authoritative **`effectivelyActive` predicate:** a saved imported document is always `effectivelyActive` (even when `Unsupported(format)`, keeping its domains reserved until removed or **Restore defaults**), and a bundled catalog plugin is `effectivelyActive` iff its `SiteId` is not in `removedBundledSiteIds` **and** none of its `RegistrableDomain`s is held by a saved imported document (so an app update that adds a bundled plugin or expands a bundled plugin's `matches` into a domain held by a saved import suppresses the conflicting bundled plugin rather than overwriting the import or violating 1-per-domain). Removed or suppressed bundled plugins are omitted from `GetSiteStatus.sites` (not given a UI `SiteStatus`), and background replies `{ kind: "inert", reason: "siteNotActive", effectiveRevision }` to any JS↔JS `GetPageState(siteId, origin)` from their static content scripts (`082a`). For each `effectivelyActive` site, precedence is: `Unsupported(format)` for a saved document whose `format` this version does not read; then `Paused(locked | storageError | agreementMissing | filteringOff | settingsPending | needsPreparation | warmingUp)` (`locked` when `Sensitive/` cannot be read while the device is locked, failing open without OOM step-down; `storageError` when stored config/consent files are corrupt or carry an unknown future schema version, failing open without wiping data; `agreementMissing` for any `AgreementState` other than `current`; `needsPreparation` when `ModelReadiness` is `needsPreparation` and asks the user to open the app; `warmingUp` while `ModelReadiness` is `warmingUp` during cold model load), `Off`, `ModelUnavailable(ModelUnavailableReason)` (`memory | thermal | lowPowerMode | repeatedCrashes | slowDevicePause | noMetal | invalidArtifact`; checked after `Off` so a user-disabled site stays `Off`), `NeedsSafariAccess`, `Degraded(DegradedReason)` (`extractionBroken | slowDevice | memoryPressure`) or `On`, decided in that order (no `Superseded` state, [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)); `notGranted` access yields `NeedsSafariAccess` and never changes a choice ([section 6](06-plugin-architecture.md#choosing-sites)); `unknown` access never yields `NeedsSafariAccess` by itself |
| `ModelArtifactSource`, model-management (R5) | Release file the user imports (file picker, AirDrop or the iCloud Drive file picker) + bounded size budget -> untrusted candidate bytes/metadata | The single import path for the project's releases and for external models; it makes no network request ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)); import is not activation; enforce archive/tensor limits and non-executable formats; trust comes only from the project keys the app ships, and any other file is an external model under [section 36](36-custom-model-verification-and-import.md) ([section 32.4](32-secure-training-model-delivery.md#324-signed-release-and-trust)) |
| `ArtifactValidation`, DecisionKit `ModelAdmission` (inference repository), called by model-management | Candidate + signer trust + runtime/device profile -> `ValidatedArtifact | ValidationError` | **R1–R5 bundled basal project defaults (`REQ-BASAL-MODELS`):** validate the base GGUF, tokenizer (`.uvocab` v1 `canonical_vocab_sha256` from R2), chat template, `basal.json` with `"prompt": 2` and every option code a single token, the calibration file (format 2 and its option orders), the lineage of any adapter fused into the weights, quantization/runtime, lineage to a registered basal base, derived lineage (`derived_from`) when derived, no category head, question list or prompt text, and all hashes (MODEL-03). **R5 custom BYOM (`REQ-USER-MODELS`, [section 36](36-custom-model-verification-and-import.md)) and R6+ project releases ([ADR-0090](adr/0090-decouple-from-basal-from-r2-onward.md)):** extends admission to any compliant dense model (refusing MoE per [ADR-0082](adr/0082-dense-models-only-no-moe.md)) with a generalized declarative decision contract, provenance tier (*Project-signed* Ed25519 under MODEL-06 vs *User-imported* with explicit confirmation), and on-device qualification probe (`BYOM-03`). In all releases, run the device checks of the contract the app was built with (no training CLI or producer-report prerequisite, 8.5) and refuse any manifest whose `runtime_envelope_sha256` fails to match the pinned DecisionKit envelope |
| `PreparationStamp`, DecisionKit (inference repository; strictly confined to Swift `DecisionKit`/`platform-apple` — zero Apple/App-Group concepts in `unpolar-core`/`unpolar-ffi`, [ADR-0085](adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)), written by the containing app through model-management | Artifact digest + `ArtifactValidation` version + runtime binary digest + tokenizer digest + `n_ubatch` (no `OS build` or `app build number`, [ADR-0064](adr/0064-architecture-review-hardening.md)), written by the app into the App Group container, compared by the handler with its own compiled engine constants -> `Usable | NeedsPreparation` | Pure; the handler maps bundled defaults directly read-only from the embedded `UnpolarBundledModel.framework` (`Bundle(for:)`, shared read-only by `.app` and `.appex` with zero App Group weight duplication) only when `Usable`, otherwise the request returns `Unavailable(needsPreparation)` and the `platform/web-extension` background script sets the Safari toolbar badge via `browser.action.setBadgeText(...)` (never called from native `SafariWebExtensionHandler`); reading the stamp needs no model bytes ([section 30.2](30-inference-placement.md#302-shared-design)) |
| `ActivationTransition`, model-management | Current active generation + validated tuple + user command -> staged/active generation or error | Atomic activation; preserve previous validated tuple; rollback includes weights, tokenizer, calibration file, runtime and profile; the Mac model and the iPhone and iPad model are chosen, activated and rolled back separately ([section 8.10](08-ml-architecture.md#810-one-training-derived-ios-model) rules 5 and 6); activation refuses a model whose context cannot hold the longest allowed prompt (DEC-02); no sync-forced activation |
| `TrainingRun`, local-training (in `github.com/bajor/unpolar-post-training`, R6) | Training decisions from approved, scrubbed public datasets ([section 8.8](08-ml-architecture.md#88-open-model-tuning-on-public-datasets)) + `LIC-01`-approved dense starting model + recipe -> fused Mac GGUF + calibration file + training record, or failed | Pinned open-source (`LIC-01`-approved permissive OSI) LoRA fine-tuning, adapter merge, GGUF export (`--outtype q8_0` or recipe quant), and temperature calibration against `unpolar-inference`'s pinned `decisions` CLI (zero mandatory `basal` CLI dependency per [ADR-0090](adr/0090-decouple-from-basal-from-r2-onward.md)); no unfused adapter leaves the run; no category head; training/calibration accuracy logs are discarded, never gated on; the input type cannot hold a test decision; only primary artifacts are trained; failure leaves active device model unchanged |
| `DerivationRun`, local-training (same repository) | Primary tuple + trim rule version or answer corpus manifest + derivation recipe -> derived (`ios-decision`) artifact + derivation record, or failed | The input type has no gold-answer field; answers come from the shipped primary tuple; output records `derived_from`; failed device checks publish nothing ([section 8.10](08-ml-architecture.md#810-one-training-derived-ios-model)) |
| `MeasurementRun`, local-training (same repository) | Candidate tuple + original tuple of the same profile + test decisions + retention suite + `MeasurementConstants` + zero or more earlier releases -> `MeasurementRecord` with verdict `noWorse` or `unproven(statistics)` and one `Comparison` per earlier release (`compared` with a label `better`, `worse` or `cannotTell` per gated statistic, or `notCompared(reason)`), or `tooFewTestItems(count)`, or failed | Both tuples answer the same items through `unpolar-inference`'s pinned `decisions` CLI (`macos-decision` on macOS for release qualification per `RUN-01`; `R4-02`/`ENG-R6-01` Linux `decisions` CLI for study evaluation; zero `basal-serve` dependency per [ADR-0090](adr/0090-decouple-from-basal-from-r2-onward.md)) with their own calibration files; the statistics, bounds and verdict are a pure function of the two answer sets and the constants, with the same result for the same inputs; the `measure` command builds `MeasurementConstants` only from the protected constants file of its tag and has no option for a score, a margin, a seed or a split, while tests pass fixture constants; the record holds numbers and digests, never row text or one row's answer, and names the digest of the constants and suite it was computed with; the run report holds every record of the run; `package` accepts a trained model only with a `noWorse` record bound to its tuple hash and its original's and computed with the protected constants; the verdict and the gated statistics are the same for any set of earlier releases, a failure to read or serve an earlier release yields `notCompared` and never a failed run, and a comparison never enters what `package` accepts (MEAS-03) ([section 8.9](08-ml-architecture.md#89-measurement-against-the-original)) |

`FilterObservation` is a sum: `Answered(probabilities, questionDigest,
provenance)` or `Unavailable(reason)`.
`probabilities` holds one model probability per answer of the question
as asked, in the order asked (using the stock primary's calibration
temperatures in R1 stock `pico-t`, and refit calibration for R6 trained models,
[ADR-0064](adr/0064-architecture-review-hardening.md)); a probability for an
answer the question does not list cannot be constructed. `FilterGate.covers`
matches them to `AnswerId`s only through a question whose question digest
equals the observation's. `ItemDecision` is `Covered(by: FilterId, question:
QuestionId, observations)`, `Visible(observations)` or `Undecided(reason)`.

`PresentationCommand` carries `action: dim | clearDim | revealAll`, page session, content identity/revision, DOM binding,
policy revision, filter revision, model generation and request generation. On `reEvaluateCached` (`SiteStateChanged`), the content script re-submits currently mounted/visible `itemId`s so the native handler evaluates cached probabilities under the updated filter gate and returns `dim` or `clearDim` commands. Dropping `activeQuestions` to `0` emits `stopAndReveal` to clear stale dimming immediately, and `reClassify` synchronously dispatches `revealAll` (preserving manual reveals in `browser.storage.session`) before re-sending visible items under the new `filterRevision` so timed-out or removed-filter items never remain dimmed. The adapter compares
all relevant generations before applying. A newer reveal/disable makes an older
dim command stale even if the content text is unchanged; the background script
preserves manual reveals across reloads within a tab/origin session in a
bounded LRU of opaque `(siteId, itemId)` keys inside `browser.storage.session`
via `RevealItem` / `GetRevealedItems` messages (zero raw text; Safari uses `spanning` Private Browsing, so keys include `(sender.tab.incognito, sender.tab.id, origin)` and `tabs.onRemoved` purges closed/incognito tab entries). Extension messaging splits cleanly into JS↔JS (`GetPageState(siteId, origin)` initial inert handshake, `Activated`, `SiteStateChanged`, `ReportPluginHealth` sent from content script to background so background updates the tab's `pluginHealth` cache, `RevealItem`/`GetRevealedItems`, `PresentationCommand`) and JS↔Native (`Warmup`, `ItemBatch`, `Window`, `Supersede`, `GetSiteStatus(safariAccess, pluginHealth)`, `SetSiteFiltering`, `SetFiltering`, `MarkSeen(SiteId[])` — control messages bypassing the serial inference executor).

## State machines and side-effect authority

```text
Legend: --> pure transition; effect execution happens only in the shell

Model: absent --> imported --> validated --> staged --> active(generation)
                     |            |                       |
                  rejected     discarded          rollback validated tuple

Site on a page: inert --> active(preferences revision) --> inert: reveal all

Imported site: pasted --> validated --> saved(on) --> on | off --> removed
               (refused documents are not saved at all; ADR-0041)

Filter: none --> saved(domain, revision) --> edited | on | off
        --> removed | replaced
        (only by the user; at most 1 per canonical domain, a new one only by
        ReplaceFilter; exact active-model token fit checked on save via
        PromptFitPort, ADR-0064; removing an imported site removes the
        filters of the domains no other site covers)

Device-local settings (R1+): committed atomically per device; never synced
```

| Boundary | State owner / cancellation | Retry and idempotency | Security and privacy |
|---|---|---|---|
| Extraction/inference/presentation | Page session owner; cancel on stale generation, navigation, disable, or deadline (per `lateDecisionAction`, [ADR-0097](adr/0097-r1-advanced-inference-settings-and-local-tuning-stats.md)) | Bounded read retries; dedup by full semantic key; stale-generation/revision/revoked results never apply; post-timeout results follow `lateDecisionAction` (`keepVisibleCacheOnly` default suppresses dimming; `dimWhenReady` permits dimming only while sighting/generation/revision/non-revealed state stay current) | Validate hostile page messages; no raw text in logs; no network capability in pure core |
| Import/validation/activation | Device-local model owner; a canceled import or stage cannot activate | Reuse verified immutable blobs; activation compare-and-swap on expected generation | Project signer key shipped in the app, or an external model under section 36 with explicit user confirmation; archive traversal/expansion/tensor limits; reject executable payloads |
| Training (R6) | The project running the public Apache-2.0 CLI (`local-training`); cancellation records incomplete output and prevents publication | Stable run inputs/seed; never silently resume with changed data; deterministic metadata where feasible | Least-privilege local files; approved public datasets only (OPEN-01); device and license checks |

Cancellation cannot erase an already committed effect. A response states whether
an operation committed before cancellation. Effect execution rechecks authority
and generation; declaring an effect in a pure transition is not permission
to execute it indefinitely after consent changes.

### Authorization, revision ownership, and interleaving authority

**[design choice]** Task `003` (amended by [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md))
reconciles runtime authorization and revision
ownership across all components (machine-readable companion:
[state-freshness-contract.yaml](specs/state-freshness-contract.yaml); lifecycle
mechanics: [section 6](06-plugin-architecture.md#activation-on-a-page)). The
App Group store (`Sensitive/`) holds the single monotonic **6-component R1**
`EffectiveStateRevision` `(preferencesRevision, consentRevision,
filterRevision, decisionSettingsRevision, modelGeneration,
importedSiteRevision)`. Including `importedSiteRevision` in R1 guarantees that
removing an on-by-default site (which has no stored choice in
`UserPreferences` and therefore advances only `importedSiteRevision`),
importing a document, or restoring defaults immediately invalidates in-flight
decisions and transitions open tabs via `stopAndReveal`. **Cached browser state
never authorizes reading, inference, or presentation after durable
authorization changes.**

| Component | Ownership & store access | Can authorize page work? | Bounded responsibility |
|---|---|---|---|
| Containing app | Atomic durable writer to App Group (`Sensitive/`) | No (writer only; never pushes to pages) | Commits `ConsentRecord`, `UserPreferences`, `ImportedSiteRevision`, `FilterRevision`, `DecisionSettings`, and `PreparationStamp`; need not stay running while browsing |
| Native extension handler (`SafariWebExtensionHandler`) | Direct durable reader (and popup CAS writer) on App Group (`Sensitive/`) | **Yes — sole runtime authority** | Reads durable revisions on every `beginRequest`; enforces `AgreementState == current`, filtering on, site on, and current `EffectiveStateRevision` before inference and again immediately before returning any `ItemDecision` / dim. On iOS/iPadOS runs `DecisionEngine` in-process; on macOS delegates inference over `NSXPCConnection` to the persistent XPC service (`app.unpolar.macos.inference-xpc`, [ADR-0072](adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)) behind unchanged `InferencePort` / `DecisionEngine` contracts (zero `llama.cpp` types cross XPC or enter policy) |
| Extension popup | None (no local copy) | No | Fetches fresh `GetSiteStatus` on open; sends revisioned `SetSiteFiltering` / `SetFiltering` commands with `expectedRevision` to native |
| Background event page (`persistent: false`) | Ephemeral in-memory routing snapshot + display-only `warmingUp` flag + opaque manual-reveal LRU in `browser.storage.session` | No | Queries native `GetSiteStatus` on startup, every `GetPageState` handshake (`<= 1` coalesced), and every visibility/focus/tab-activation event (`<= 1` coalesced); discards stale replies and broadcasts `SiteStateChanged` |
| Content script (page) | Ephemeral page session state only | No | Starts `inert`; reads DOM only after native-backed `GetPageState` returns `On` with `activeQuestions > 0`; enforces `page_side_presentation_guard` ([state-freshness-contract.yaml](specs/state-freshness-contract.yaml)) on every DOM dim (revision, token, session, identity, manual reveal, `timeout_ms` deadline unless `lateDecisionAction == dimWhenReady`, and `refreshPending == false`) |

**Immediate checks before reading and before presenting:**

1. **Immediately before reading a page:** the content script's inert-start
   `GetPageState(siteId, origin)` handshake must complete a fresh native
   `GetSiteStatus(safariAccess, pluginHealth)` check against the durable App
   Group store (at most `1` coalesced native control check per load burst). No
   DOM read or observer attaches until native-backed status is `On` and
   `activeQuestions > 0`.
2. **Immediately before presenting a decision or applying a dim (native decides
   last):** inside `SafariWebExtensionHandler`, immediately after inference
   decode finishes and before emitting any `ItemDecision` or
   `PresentationCommand(dim)`, the handler re-reads durable App Group
   `EffectiveStateRevision` and authorization (`AgreementState == current`,
   filtering on, site on). If durable authorization changed, the native handler
   suppresses the dim decision and returns `StaleRevision`/`Unauthorized` with
   the current authoritative state and `stopAndReveal`. Immediately before
   mutating the DOM, the content script enforces `page_side_presentation_guard`
   ([state-freshness-contract.yaml](specs/state-freshness-contract.yaml)):
   `effectiveRevision`, `activationToken`, `pageSessionId`, `contentRevision`,
   manual-reveal precedence (`REQ-REVEAL-PRECEDENCE`), `timeout_ms` deadline
   (enforced under default `keepVisibleCacheOnly`, bypassed only when
   `lateDecisionAction == dimWhenReady` per
   [ADR-0097](adr/0097-r1-advanced-inference-settings-and-local-tuning-stats.md)),
   and `refreshPending == false`, discarding any mismatch as `Stale`.

**Disablement and withdrawal interleavings:**

| Interleaving | Deciding authority (native decides last) | Expected page behavior | Durable-write behavior |
|---|---|---|---|
| Before dispatch (committed before `GetPageState` or `ItemBatch` leaves the page) | Native handler durable App Group check on `GetSiteStatus` (for `GetPageState` / focus / visibility) or `ItemBatch` admission before decode | New tab stays `inert` (`0` DOM reads, `0` observers, `0` inference, `0` dimming); open tab receives `SiteStateChanged(stopAndReveal)`, reveals all dimmed items, detaches observers, drops pending queues, and returns to `inert` | No release writes browsed content; stale `SetSiteFiltering`/`SetFiltering` fail CAS on `expectedRevision` |
| During processing (committed while `ItemBatch` is in flight or engine is decoding) | Native handler post-decode, pre-reply durable App Group `EffectiveStateRevision` re-check (plus immediate popup `SiteStateChanged` broadcast when toggled in popup) | **R1:** in-flight `llama_decode` is not interrupted mid-call, but before returning any decision the native handler sees the advanced revision, suppresses dimming, and returns `StaleRevision`/`Unauthorized` + `stopAndReveal`. **R2+:** a non-actor atomic `CancelFlag` sets the FFI `const uint8_t* cancel_flag` observed inside `ggml_abort_callback` for cooperative mid-op cancellation, transitioning `EngineSession` to `Dirty` (cleaned on reset/drop) and returning `UNPOLAR_STATUS_CANCELLED` ([ADR-0085](adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)). In both releases, background discards earlier-revision replies and broadcasts `SiteStateChanged(stopAndReveal)`; page reveals all dimmed items, detaches observers, drops pending queues, and never dims the in-flight item | No release writes browsed content |
| Before presentation or commit (committed after decode finished and before DOM dim; no release commits browsed content) | Native pre-reply durable check decides last before issuing any dim; page-side presentation guard blocks stale DOM mutation | Popup change delivers `SiteStateChanged(stopAndReveal)` so late older-revision `PresentationCommand(dim)` is rejected as `Stale`; for app-side changes while a reply crosses IPC, pending focus/visibility refresh blocks new dimming until `GetSiteStatus` returns the newer revision and `stopAndReveal` clears any dimmed item immediately | No release writes browsed content ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)) |

**Separate invariants, separate mechanisms, separate gates:** never claim that
enforcing one of the three boundaries below proves the others:

1. **Stopping page extraction** — inert start + `SiteStateChanged(stopAndReveal)`
   observer detachment and snapshot teardown (gates: `SITE-01`, `PERF-06`).
2. **Preventing stale inference or dimming** — `expectedEffectiveRevision` /
   `activationToken` on every `ItemBatch`/`Warmup`/`Window`, native pre-decode
   and post-decode pre-reply durable revision checks, and page-side
   presentation guard (gates: `SITE-01`, `LEGAL-01`, `PERF-06`).
3. **Preventing a durable write** — atomic App Group compare-and-swap on
   `expectedRevision` and pre-commit `AgreementState == current` check, plus
   zero browsed-content storage in every release (gates: `SITE-01`,
   `LEGAL-01`, `PRIV-03`, `SEC-01`).

## Compatibility and substitution

1. Version schema, semantic contract, normalization and model-input revisions.
   SemVer labels describe a change; they do not establish compatibility.
2. Check old producer/new consumer and new producer/old consumer fixtures, strict
   decoding, unknown fields/enum values, defaults, numeric limits and migrations.
3. Keep golden fixtures from every supported released app version. Persisted
   data written by a newer version can be read by an older one after a
   downgrade.
4. Reject a breaking change labeled minor. New enum cases and stricter validation
   may be breaking even when an added field looks optional.
5. Expand, migrate, observe and then contract in a later release. One monorepo
   PR is atomic in source, not in deployment: devices update at different times.
6. Replace an implementation only after the same conformance/state-machine/property
   suite passes, including cancellation, retry, privacy and resource failures.

**Acceptance:** Swift and TypeScript round-trip every golden fixture; malformed
values fail at construction; cancellation/commit races are observable;
mixed-version consumers pass or reject explicitly; seeded stale-cache,
recycled-DOM, lost-receipt, stale-filter-revision and threshold-change defects
fail mandatory gates.
See [sections 20](20-enforcement.md) and
[27](27-functional-core-verification.md) for execution and evidence contracts.
