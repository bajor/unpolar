---
type: Issue
id: "R7-07"
trail: R7-FT
release: R7
repository: github.com/bajor/unpolar-post-training
depends_on: ["R7-01", "R7-06"]
status: Deferred
---
# R7-07. R7 end-to-end strictly local (off-app) personal fine-tuning workflow, qualification, and offline import guide

**[user requirement, 2026-12-26 UTC; Deferred to R7; [ADR-0087](../../adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)]**
Connects the full R7 user-owned, strictly local fine-tuning pipeline end to end
in `github.com/bajor/unpolar-post-training` (off-app, zero external LLM APIs
and zero pipeline uploads) — from an `r6-local-export.schema.json`
export bundle (`R7-01`) through local `labeling_teacher` pair-to-question
labeling (`R7-05`), local dense-only fine-tuning and target-platform
export-tailored vocabulary trimming + post-trim calibration refit, local
generalization/anti-forgetting & `verification_teacher` evaluation (`R7-06`),
`decisions qualify`, and offline file import into `unpolar` (`BYOM-04` / `077`)
— publishes the tagged R7 user guide consumed by `R7-04` (`URL-01`), and
verifies the complete workflow on synthetic fixtures in CI.

## Read first

- [Task R7-01](R7-01-r7-local-collection-attribution-and-generalization-design.md),
  [Task R7-05](R7-05-r7-ai-pair-to-question-attribution-pipeline.md), and
  [Task R7-06](R7-06-r7-fine-tuning-generalization-and-anti-forgetting-guard.md)
- [Task BYOM-02](BYOM-02-generalized-decision-contract-and-cli.md),
  [Task BYOM-04](BYOM-04-custom-model-import-ui-and-rollback.md), and
  [Task BYOM-06](BYOM-06-dense-only-admission.md)
- [ADR-0082](../../adr/0082-dense-models-only-no-moe.md) and
  [ADR-0087](../../adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)
- [TOOL-01, ATTR-01, MEAS-04, MODEL-03 and URL-01 in the gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. **Pre-staging (`local-training fetch-artifacts`) & strictly offline personal fine-tuning (`local-training finetune-user`):**
   - Expose a separate one-time **`local-training fetch-artifacts`** command
     (gated by a CLI option allowlist rejecting any user-export bundle
     path/flag and a static import check forbidding `fetch-artifacts` from
     importing the `r5-local-export` loader, with seeded negative fixtures
     failing so it can never read user data) that downloads and SHA-256-verifies
     the pinned starting dense primary weights plus every pre-shipped starting
     profile tuple required as a `MEAS-04` baseline (e.g., `pico-t` for
     `ios-decision`), `labeling_teacher` and `verification_teacher` weights,
     `MEAS-04` unseen-question EN+PL suites, and HateCheck EN+PL into the local
     artifact cache (skipped in R8 where the worker image pre-stages those
     exact artifacts).
   - `local-training finetune-user` orchestrates the strictly offline,
     on-machine user-run workflow over pre-staged artifacts and the user's
     `r6-local-export.schema.json` file (off-app in `unpolar-post-training`,
     explicitly separate from R6 `ops/publish-run` project releases, never
     uploading personal user exports to RunPod, external LLM APIs, or any
     remote server — R8 is the sole optional, per-run GDPR Art. 9 consented
     upload exception under `ADR-0088`):
     1. validates `r6-local-export.schema.json`, verifies SHA-256 digests of all
        pre-staged artifacts offline (refusing to make any network download
        when an artifact is missing), and verifies attributed pair count meets
        `M_min` (refusing under-sized runs explicitly — never silently — unless
        the user runs an explicit diagnostic dry-run that writes no package),
     2. runs `local-training attribute` (`R7-05`, `ATTR-01`, strictly offline
        on pre-staged `labeling_teacher` weights — zero cloud backend flags and
        zero outbound network calls, with optional local `local-training scrub`
        beforehand for defense-in-depth),
     3. runs local offline dense-only primary fine-tuning + calibration +
        **export-tailored offline vocabulary trimming + post-trim temperature
        calibration refit** for every requested trimmed target profile
        (`ios-decision`, and optionally other R4/R5-admitted mobile/desktop
        profiles such as `android-decision` or constrained desktop profiles per
        [section 36.2.2](../../36-custom-model-verification-and-import.md#3622-export-tailored-vocabulary-trimming-in-r7r8-personal-fine-tuning)):
        reads tokens strictly from the **training split** of the user's export
        (posts + `active_filters_snapshot`, strictly after `local-training
        scrub` whenever `--scrub` is enabled, never touching the held-out user
        eval split, calibration split, or `MEAS-04` suites), prioritizes the
        user's tokens + merge closure alongside protected
        byte/control/option-code tokens, backfills remaining capacity within
        **both** the `BYOM-01` per-profile `vocab_size` and compiled `.uvocab`
        v1 byte caps with EN+PL-preserving general base subwords, slices
        tied/untied embeddings via one shared old-to-new token-ID map (`L0-09`,
        `ADR-0082`, `REQ-ONE-TRAINING`), deletes temporary intermediate
        frequency tables locally once derivation completes, and refits
        per-profile temperature calibration on each trimmed GGUF using strictly
        the non-eval calibration split before `MEAS-04`,
     4. runs `local-training measure-generalization` (`R7-06`, `MEAS-04`,
        combining metric-based generalization/calibration checks and offline
        `verification_teacher` verification — zero external LLM API or cloud
        backend option) across **every** emitted profile (primary and every
        export-tailored trimmed profile), refusing packaging on
        `meas04_degraded`, `teacher_verification_failed`, or
        `meas04_and_teacher_failed`, and
     5. runs `decisions qualify` (pinned from `unpolar-inference`, `TOOL-01`)
        on every emitted profile (including unconditional `vocab_size`/`.uvocab`
        byte caps, `PromptFitPort`, non-empty `supported_languages`, and
        direct mapped-row comparison against the untrimmed primary) and
        packages the qualified offline bundle + Generalization & Local-Teacher
        Verification Report ready for user file import into `unpolar`
        (`BYOM-04` / `077`).
2. **Versioned R7 user guide & release tag (producer for `R7-04`'s `URL-01` pins):**
   - Publish and tag a clear, step-by-step R7 user & AI-assistant guide in
     `github.com/bajor/unpolar-post-training` documenting every command
     (separating `local-training fetch-artifacts` from offline user-data
     commands), target-profile flags for export-tailored vocabulary trimming
     (`ios-decision` and optional mobile/desktop trimmed profiles per
     [section 36.2.2](../../36-custom-model-verification-and-import.md#3622-export-tailored-vocabulary-trimming-in-r7r8-personal-fine-tuning)),
     how to verify SHA-256 digests of the pinned `labeling_teacher`
     and `verification_teacher` weights on the `R7-01` local DIY hardware
     floor, expected inputs/outputs, strictly local user/local-model
     quarantine review (forbidding cloud AI assistants from reading export,
     attribution, quarantine, intermediate vocabulary-selection/frequency
     tables, or trimmed vocabulary dumps), offline execution & privacy guidance
     (zero external LLM APIs and zero pipeline uploads), Generalization &
     Local-Teacher Verification Report interpretation, and offline import
     steps, so
     [R7-04](R7-04-r7-user-self-export-and-data-ui-copy-ai-instructions.md)
     can pin immutable URLs against an already-published tag under `URL-01`.
3. **Synthetic end-to-end offline CI test (`TOOL-01`, `ATTR-01`, `MEAS-04`):**
   - Exercise the complete guide workflow in CI under the `ATTR-01`
     socket-blocking test harness and LLM-SDK import/lockfile denylist using a
     tiny synthetic pre-staged fixture model, lightweight deterministic
     `LocalTeacherPort` CI fixtures (marked `fixture: true`, refused by real
     packaging), and a synthetic EN+PL `r6-local-export.schema.json` bundle:
     normal offline run produces a qualified dense bundle (including a
     post-trim-calibrated export-tailored vocabulary-trimmed `ios-decision`
     artifact preserving unique training-split user tokens while excluding
     held-out-only tokens and backfilling EN+PL-preserving general base tokens
     within `vocab_size` and `.uvocab` byte caps, and cleaning up temporary
     frequency tables locally; plus a `--scrub` test confirming redacted
     names/`@handles`/emails/phones/URLs never enter the trimmed vocabulary)
     passing `MEAS-04` (per-profile metric + local teacher verification) and
     `decisions qualify` with zero outbound network calls and content-free
     stdout/stderr (only aggregate counts, `vocab_size`, codes, digests, and
     paths — zero raw post, filter, or vocabulary token strings), while seeded
     `meas04_degraded` (including a multi-profile over-trimmed vocab case),
     `teacher_verification_failed`, `meas04_and_teacher_failed`,
     held-out-split-into-vocab-trim leakage, pre-`scrub`-PII-into-vocab-trim
     leakage, outbound-socket, forbidden-SDK-import, `fetch-artifacts`
     user-export-flag/loader-import, and stdout/stderr-leak (including raw
     token-piece dump) runs fail.

## Verification and acceptance

- `make check` in `github.com/bajor/unpolar-post-training` executes the full
  synthetic R7 workflow end to end offline under the socket-blocking harness,
  LLM-SDK denylist, `fetch-artifacts` zero-user-data gate, and stdout/stderr
  leak check (with `LocalTeacherPort` CI fixtures) and verifies the passing
  offline path (including post-trim-calibrated export-tailored
  training-split-only vocabulary trimming for `ios-decision` + optional trimmed
  profile, `--scrub` PII exclusion, local cleanup of temporary frequency
  tables, zero outbound network calls, zero cloud/external-API flags) as well
  as seeded `meas04_degraded`, `teacher_verification_failed`,
  `meas04_and_teacher_failed`, held-out-token-into-vocab leakage,
  pre-`scrub`-PII-into-vocab leakage, outbound-socket, forbidden-import,
  `fetch-artifacts` user-data, and stdout/stderr-leak (including raw token
  strings) blocks.
- The tagged R7 guide is published on `github.com/bajor/unpolar-post-training`
  ready for `R7-04` to pin under `URL-01`.

## Stop conditions

Do not bundle any part of this workflow into `github.com/bajor/unpolar`
(`REL-01`), do not admit MoE models (`ADR-0082`), do not add external LLM APIs
or upload personal user exports to RunPod or any remote server, and do not
publish user data to any remote repository.
