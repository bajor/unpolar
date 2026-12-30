---
type: Issue
id: "BYOM-01"
trail: BYOM
repository: github.com/bajor/unpolar-architecture
depends_on: ["065a"]
owner_gate: true
status: Deferred
release: R5
---
# BYOM-01. Complete and approve the custom-model (non-basal) verification and import architecture

**[user requirement, 2026-12-11 UTC; amended 2026-12-24 by ADR-0084 and 2026-12-30 by ADR-0098]** **HARD PRE-IMPLEMENTATION BLOCKER FOR R5 (BYOM and Core ML ANE; imported sites `080`–`082a` moved to R1 by ADR-0098).**
No R5 implementation card (`BYOM-02`..`BYOM-07`, `077`, `ANE-01`, `FV-04`)
and no R6 card (`L0-01`+) may start until this design card is completed and
explicitly approved by the owner ([ADR-0071](../../adr/0071-r2-custom-model-import-and-free-local-collection-export.md),
[ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md),
[section 36](../../36-custom-model-verification-and-import.md)).
Per [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md)
and [ADR-0089](../../adr/0089-r3-cross-platform-browser-limits-and-builds-and-release-shift.md),
neither **R2 engine-first cards** (`PERF-R2-01`, `POL-R2-01`, `CI-R2-01`,
`DEAD-R2-01`, `ARCH-SYNC-R2-01`, `ENG-01`..`ENG-06`, `ENG-02a`, `FV-01`..`FV-03`,
`PERF-R2-02`, `OPT-GUARD-R2-01`, `RULESET-R2-01`, `DEV-REACH-R2-01`) nor **R3 Apple-first engine optimization cards** (`R3-00a`..`R3-08`) nor **R4 Chrome & Firefox multi-platform cards** (`R4-01`..`R4-08`)
wait for `BYOM-01`; R2 starts immediately after R1 releases and freezes its
Mac + iPad + iPhone performance baseline (`065a`), and R3 starts after
`REL-R2-01`.

## Read first

- [ADR-0071](../../adr/0071-r2-custom-model-import-and-free-local-collection-export.md),
  [ADR-0074](../../adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md), and
  [ADR-0080](../../adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md)
- [Research 2026-12-18: R2 modular Rust engine, pluggable backends, tokenizer and iOS overhead](../../research/2026-12-18-r2-modular-rust-engine-and-configurator.md)
- [Section 36: Custom model verification and import](../../36-custom-model-verification-and-import.md)
- [Section 29: Device performance](../../29-device-performance.md) and
  [Section 30: Inference placement](../../30-inference-placement.md)
- [Section 32: Secure delivery](../../32-secure-training-model-delivery.md)
- [`unpolar-performance`](https://bajor.github.io/unpolar-performance/) limit
  explanations and measured baselines
- `github.com/bajor/unpolar-inference` R2 engine prerequisite document
  (`docs/r2-model-requirements.md`)

## Deliver

1. Complete [section 36](../../36-custom-model-verification-and-import.md) and
   the mirrored `github.com/bajor/unpolar-inference/docs/r2-model-requirements.md`
   BYOM specification by closing all seven R5 BYOM-specific design questions in
   [section 36.4](../../36-custom-model-verification-and-import.md#364-open-design-questions-blocking-r5-implementation-byom-01)
   (R2 engine-first architecture — workspace layout, `ENG-01` spike, `BUILD-01`,
   `ENG-02a` type-level design, `tok-bpe-bytelevel`, dual-threshold
   `verify_plan`, `TCB-01`, and `FORM-01`/`FORM-02` — is owned directly by R2
   cards `ENG-01`..`ENG-06`, `ENG-02a`, `FV-01`..`FV-03` per
   [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md)):
   - **Generalized declarative decision contract, golden conformance oracle,
     BYOM allowlist, `contract/VERSION` v2+, and `PreparationStamp`:** exact
     manifest/adapter schema mapping `Question + 2..5 Answers + Post State` to
     single-token option probabilities on arbitrary non-basal models without
     executable code or free-text generation (App Review 2.5.2), the
     **`declarative-v2` golden conformance fixture oracle** (oracle source,
     synthetic Apache-2.0 fixture format, storage layout under
     `contract/declarative-v2/` in `unpolar-inference`, and the reference
     renderer specification — implemented and produced by `BYOM-02` —
     generating frozen prompt string, post-NFC `token_ids`, `state_end`, and
     option `code_ids` keyed by `(decision_contract, canonical_vocab_sha256,
     render_config_sha256)` per
     [`uvocab-v1-format.md` §3.1](../../specs/uvocab-v1-format.md#31-render_config_sha256-framing-dec-01--tool-01-golden-fixture-key)
     for R5+ `DEC-02` and R6+ `TOOL-01` train/serve prompt-parity checks per
     [ADR-0090](../../adr/0090-decouple-from-basal-from-r2-onward.md)), the
     machine-readable GGUF architecture/operator/quantization allowlist for
     BYOM models, the `contract/VERSION` v2+ MAJOR bump schema, and
     custom-model `PreparationStamp` semantics preserving R1's 5-field
     invariant (`MODEL-03`).
   - **Admitted R5 runtime scope & BYOM tokenizer list (`TOK-02` clause 6):**
     which dense architecture families beyond `qwen35` `unpolar-core` admits
     for BYOM (MoE refused per [ADR-0082](../../adr/0082-dense-models-only-no-moe.md)),
     whether concrete BYOM models need `tok-unigram-spm` or `tok-wordpiece`
     beyond R2's `tok-bpe-bytelevel`, the closed `TOK-02` clause 6 variant
     list and normalizer binding in `.uvocab` v1, and whether R5 admits user
     models via `backend-coreml-ane` (`ANE-01`).
   - **Latency qualification policy:** exact hard-reject vs user-acknowledged
     warning thresholds under the 5,000 ms p95 budget and handling of models
     whose state the Rust core cannot copy per question.
   - **On-device probe execution parity:** exact iOS/iPadOS protocol accounting
     for app-vs-handler footprint delta (`real_load_gate_mib: 115.00 MiB`
     warning for imported models) and Jetsam-kill `probe_in_progress` marker
     semantics.
   - **Filter compatibility across tokenizer swaps:** exact `PromptFitPort`
     behavior when an imported model's tokenizer overflows an existing saved
     filter or changes supported scripts beyond EN/PL.
   - **Bundle format, archive bounds and trust tiers:** canonical
     bundle schema, archive limits (`MODEL-06`), and separation of
     *Project-signed* vs *User-imported* provenance.
   - **Vocabulary size bounds and generalized offline vocabulary trimming (iOS
     and other platforms) [user requirement, 2026-12-29 UTC]:** lock
     unconditional per-profile `vocab_size` and compiled `.uvocab` v1 byte caps
     across `ios-decision`, `macos-decision`, and R4-shipped `windows-decision`,
     `linux-decision`, and `android-decision`; finalize the generalized offline
     vocabulary-trimming contract (one shared old-to-new token-ID map across
     tokenizer metadata, `token_embd.weight`, and untied `output.weight` /
     `lm_head`, user-chosen languages beyond EN+PL, BPE closure and any
     R5-admitted Unigram/WordPiece closure; enforced in R5 by `BYOM-02` and
     delivered as a generalized CLI trimmer in R6 `L0-09` `local-training
     derive`); define the standalone per-language fixture set, non-empty
     `supported_languages` check, standalone byte-fallback rejection threshold,
     standalone `MODEL-05` forward-pass semantic sanity probe fixtures
     (distinct from `TOK-02` Tier 3 tokenizer-only checks), and exact
     `MODEL-03`/`TOK-02` failure codes for over-cap vocabularies and malformed
     trims (keeping parent-relative inflation and `MODEL-05` exact-piece checks
     conditional on `--parent`); and confirm vocabulary trimming stays strictly
     offline outside the app
     ([section 36.2.1](../../36-custom-model-verification-and-import.md#3621-vocabulary-size-constraints-and-vocabulary-trimming-ios-and-other-platforms)).
2. Add the versioned custom-model bundle JSON schema under `docs/specs/` (and
   the corresponding BYOM capability contract draft in `unpolar-inference`)
   and update the [gate catalog](../../20-enforcement.md#203-gate-catalog) with
   exact failure codes and seeded negative tests covering all eight criterion
   classes of [section 36.2](../../36-custom-model-verification-and-import.md#362-hard-qualification-criteria-unpolar-performance-unpolar-inference-unpolar).
3. Record explicit owner approval on every decision in `docs/36` and
   `unpolar-inference/docs/r2-model-requirements.md`, and refresh
   `unpolar-performance` via `refresh-limits`.

## Verification and acceptance

- `verify_architecture.py all`, `next_ticket.py --check` and strict
  `verify_performance_sync.py all` pass with zero errors.
- Every open question in section 36.4 has a written, owner-approved decision
  and a corresponding enforcement gate in section 20.
- R1 constraints (`ADR-0055`) remain untouched.

## Stop conditions

Do not begin implementing `BYOM-02`..`BYOM-07`, `077`, `ANE-01`, `FV-04`,
or `L0-01`+ while any section 36.4 decision remains open or unapproved by the
owner. R2 engine-first cards (`ENG-01`+, `FV-01`..`FV-03`, `PERF-R2-01/02`)
are unblocked from `BYOM-01` per
[ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md).
