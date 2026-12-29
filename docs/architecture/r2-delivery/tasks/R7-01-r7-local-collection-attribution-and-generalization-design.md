---
type: Issue
id: "R7-01"
trail: R7-COL
release: R7
repository: github.com/bajor/unpolar-architecture
depends_on: ["D-03", "ENG-R6-01"]
owner_gate: true
status: Deferred
---
# R7-01. R7 design gate: local pair schema, cap `N`, readiness threshold `M_min`, attribution and generalization contract

**[user requirement, 2026-12-26 UTC; Deferred to R7; [ADR-0087](../../adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)]**
Hard pre-implementation design gate for Release **R7**. Finalizes and obtains
owner approval for the exact data schemas, empirical sizing of storage cap `N`
and fine-tuning readiness threshold `M_min`, privacy/App-Privacy disclosures,
AI pair-to-question attribution contract (`ATTR-01`), and generalization
evaluation contract (`MEAS-04`) before any R7 implementation card (`R7-02`..`R7-07`)
starts.

## Read first

- [ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
  [ADR-0086](../../adr/0086-in-app-ai-authoring-prompts-and-url-freshness.md),
  and [ADR-0087](../../adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)
- [Section 2: Product requirements](../../02-product-business-architecture.md#stable-requirement-references)
  (`REQ-LOCAL-PAIR-COLLECTION`, `REQ-AI-PAIR-ATTRIBUTION`,
  `REQ-GENERALIZATION-GUARD`)
- [Section 8.9: Measurement against the original](../../08-ml-architecture.md#89-measurement-against-the-original)
  and [L1-04 constants study](L1-04-constants-study.md)
- [LCOL-01, ATTR-01, MEAS-04 and URL-01 in the gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. **Local pair storage and export schemas:**
   - Publish versioned JSON Schemas under `docs/specs/`:
     - `r5-local-pair-store.schema.json` defining each stored record: pair ID,
       timestamp, site/domain ID, bounded `disliked_post` text, bounded
       `random_previous_ok_post` text (evaluated **at draw time** strictly over
       earlier posts on the same page that already received a final `show`
       decision — excluding `pending`, `dimmed`, manually revealed, and
       previously marked posts — and defining the refusal notice when no
       eligible earlier post exists yet), immutable
       `active_filters_snapshot` (all active domain filters with questions,
       2–5 answers, hiding answers, and thresholds), and undo/tombstone state.
     - `r6-local-export.schema.json` defining the user-only self-export bundle
       (schema version, device profile metadata without device identifiers,
       effective complete pairs with their filter snapshots, and SHA-256
       bundle digest).
2. **Empirical sizing of storage cap `N` and readiness threshold `M_min`:**
   - Using R6 `L1-04` constants-study findings and `basal` fine-tuning sample
     requirements (referencing the 375–750 complete-pair empirical range noted
     in `ADR-0081`), define and record with owner sign-off:
     - the bounded App Group storage cap `N` (default and ceiling, plus exact
       behavior when full: stop-and-notify vs oldest-eviction, keeping App
       Group `Sensitive/` memory and disk cost bounded), and
     - the fine-tuning readiness threshold `M_min` (minimum complete pairs
       required before the UI readiness indicator lights up).
3. **Local teacher-model selection & AI pair-to-question attribution contract (`ATTR-01`, `LIC-01`):**
   - Select and pin in one shared release manifest (by exact revision and
     SHA-256 digest, reused identically by R8 under `PAID-01`) the two local
     open-weights teacher models (distinct from the *distillation teacher*
     primary Mac model in
     [section 8.10](../../08-ml-architecture.md#810-one-training-derived-ios-model)):
     1. **`labeling_teacher`** for `ATTR-01` data labeling/attribution, and
     2. **`verification_teacher`** from a **distinct open-weights model family**
        (avoiding self-confirmation bias where a single teacher merely confirms
        its own attribution labels; if a single-family fallback is ever
        documented, it must be explicitly scoped as a `[design choice]`
        consistency check paired with independent public ground-truth labels).
   - Register both teacher models' weights as `approved` in the
     [commercial-use register](../../14-licensing-strategy.md#commercial-use-register)
     (`LIC-01`), explicitly verifying commercial-use permission and zero
     license restriction against using model outputs to label training data or
     verify other models.
   - Define and empirically verify the **local DIY hardware floor** (e.g.,
     Apple Silicon 16 GB+ Mac **[assumption: target floor to be benchmarked in
     `R7-01`]**; whether an optional local Linux GPU + macOS split path per
     [section 8.11 rule 4](../../08-ml-architecture.md#811-open-source-training-framework)
     is also supported for DIY R7 is decided in `R7-01`) on which both pinned
     teacher models and local personal fine-tuning run practically on the
     user's own machine without sending personal data to external APIs or
     remote pods, so free R7 DIY parity with R8 remains real, not theoretical.
   - Specify the auditable offline input/output contract separating one-time
     `local-training fetch-artifacts` pre-staging (downloads and SHA-256
     verifies starting dense primary weights plus any pre-shipped starting
     profile tuples needed as `MEAS-04` baselines, both teachers, and
     `MEAS-04`/HateCheck suites; gated by CLI option allowlist and static
     import checks so it can never accept or load a user-export bundle) from strictly offline user-data
     commands (`attribute`, `finetune-user`, `measure-generalization`, enforced
     via blocked-socket test harnesses, CLI option allowlists, LLM-SDK
     import/lockfile denylists, and content-free stdout/stderr checks emitting
     only aggregate counts, codes, digests, and file paths), mapping each pair
     solely to the filter questions available at capture time
     (`active_filters_snapshot`), quarantine/drop rules for ambiguous or
     conflicting multi-question pairs, provenance fields
     (`attribution_confidence`, `attribution_rationale`, `attribution_model`,
     `attribution_model_digest`), and golden EN+PL multi-question benchmark
     thresholds required in `R7-05`.
4. **Generalization, local teacher verification & anti-forgetting contract (`MEAS-04`) and R7 user-run boundary:**
   - Select the openly licensed multi-domain EN+PL unseen-question evaluation
     datasets (supplementing HateCheck EN+PL), register every selected dataset
     as `approved` in the
     [commercial-use register](../../14-licensing-strategy.md#commercial-use-register)
     (`LIC-01`), and define gated metrics (separation AUROC, balanced decision
     accuracy, ECE/Brier calibration), paired bootstrap confidence level, and
     protected non-degradation margins (`metric_verdict`: `noWorse` vs
     `degraded`) required in `R7-06`.
   - Define the formal **always-local verification teacher contract** inside
     `MEAS-04` (zero cloud backend option): exact evaluation inputs (held-out
     attributed user pairs + sampled unseen-question EN+PL items), prompt
     rubric, temperature-0 / statistical-margin repeatability protocol
     compatible with [ADR-0083](../../adr/0083-withdraw-deterministic-inference.md)
     (no bit-identical inference assumption), pass/fail agreement and
     regression thresholds, structured fields (`teacher_verdict`: `pass` vs
     `failed`, `verification_teacher_digest`, `withholding_reasons[]`),
     deterministic withholding code precedence (`insufficient_pairs` >
     `meas04_and_teacher_failed` > `meas04_degraded` >
     `teacher_verification_failed`), and the combined packaging rule
     (`metric_verdict == noWorse && teacher_verdict == pass`).
   - Specify the formal separation between R6 project releases (`ops/publish-run`,
     `OPEN-01`, `DATA-01`, `PRIV-01`, `RUN-01`, `MEAS-01`) and R7 strictly
     local off-app user-run mode (`local-training attribute` / `finetune-user` /
     `measure-generalization`, zero external LLM APIs and zero pipeline uploads,
     gated by `ATTR-01`, `MEAS-04`, and `TOOL-01`, never entering `ops/`
     project publication).
   - **Export-tailored vocabulary trimming contract for trimmed target profiles
     ([section 36.2.2](../../36-custom-model-verification-and-import.md#3622-export-tailored-vocabulary-trimming-in-r7r8-personal-fine-tuning))
     [user requirement, 2026-12-29 UTC]:** lock the deterministic algorithm
     used by `local-training finetune-user` (and identically by R8 `R8-02`)
     when deriving trimmed models for `ios-decision` or any other target
     platform requiring or opting into vocabulary trimming (`android-decision`,
     or constrained desktop profiles):
     - post-`scrub` (whenever `local-training scrub` runs), **training-split-only**
       token extraction from exported posts and `active_filters_snapshot`
       (strictly excluding the held-out user eval split, the calibration split,
       and all `MEAS-04` evaluation suites),
     - exact user-token priority ceiling vs EN+PL-preserving general base-model
       backfill budget (bounded by **both** `BYOM-01` per-profile `vocab_size`
       and compiled `.uvocab` v1 byte caps, ensuring EN+PL `PromptFitPort` and
       `MEAS-04` generalization headroom even on single-language or non-EN/PL
       exports), deterministic tie-breaking, and merge closure preserving
       protected byte/control/option-code tokens,
     - mandatory post-trim per-profile temperature calibration refit against
       the trimmed GGUF on the non-eval calibration split before `MEAS-04`,
     - exact `MEAS-04` baseline-tuple rule per trimmed profile (pre-staged
       starting release tuple such as `pico-t` when shipped, or corpus-free
       base-trimmed + calibrated baseline derived from the pre-staged starting
       primary per [section 8.9](../../08-ml-architecture.md#89-measurement-against-the-original)
       when no pre-shipped trimmed tuple exists) and per-profile fail-closed
       aggregation in the report schema,
     - exact derivation of the non-empty `supported_languages` manifest list
       for `BYOM-02` admission,
     - content-free logging (zero raw token pieces or frequency histograms on
       stdout/stderr) and local cleanup of temporary frequency tables after
       derivation.
5. **R7 privacy, release assessment & consent boundary:**
   - Confirm updated R7 Terms/Privacy Policy wording (`LEGAL-01`) preserving
     Apple App Privacy "Data Not Collected" (zero developer collection, zero
     iCloud sync, local opt-in user-visible/exportable storage only), define
     the required `platform/apple/shared/legal/r5-release-assessment.yaml`
     record ([section 31.9](../../31-privacy-consent-and-legal-notices.md#319-processing-authority-and-external-admission),
     evaluating developer role and user household-exemption boundaries for
     device-local third-party post storage and self-export), and confirm
     `REL-01` keeps all training and attribution dependencies outside
     `github.com/bajor/unpolar`.

## Verification and acceptance

- Schemas validate under `verify_architecture.py all`, every new constant
  (`N`, `M_min`, generalization margins) is cited to R6 empirical evidence
  (`BUDGET-03` / `L1-04`), the local DIY hardware floor is backed by a
  recorded measurement running both pinned teacher models and personal
  fine-tuning on the declared floor, and owner approval is recorded before
  flipping `R7-02`..`R7-07` from `Deferred` to `Planned`.

## Stop conditions

Do not invent `N`, `M_min`, generalization margins, or the local DIY hardware
floor without empirical evidence; do not introduce iCloud sync, developer
telemetry, external LLM APIs, or in-app training code.
