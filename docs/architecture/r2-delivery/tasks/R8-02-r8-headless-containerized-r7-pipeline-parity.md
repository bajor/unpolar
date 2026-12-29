---
type: Issue
id: "R8-02"
trail: R8-SVC
release: R8
repository: github.com/bajor/unpolar-post-training
depends_on: ["R8-01"]
status: Deferred
---
# R8-02. R8 reproducible headless container & parity contract for the public R7 fine-tuning pipeline (`PAID-01`)

**[user requirement, 2026-12-26 UTC; Sketch / Deferred to R8; [ADR-0088](../../adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)]**
Packages the exact existing Apache-2.0 R7 user fine-tuning pipeline in
`github.com/bajor/unpolar-post-training` (`R7-07`) as a deterministic,
non-interactive, version-pinned headless runner / container image so the R8
paid automation service executes the **identical process** any user can run
for free themselves (`REQ-PAID-PARITY-OPEN-PIPELINE`, `PAID-01`).

## Read first

- [Task R8-01](R8-01-r8-design-gate-payment-rail-privacy-and-ephemeral-service.md)
- [Task R7-07](R7-07-r7-end-to-end-user-finetuning-workflow-and-qualification.md)
- [ADR-0082](../../adr/0082-dense-models-only-no-moe.md),
  [ADR-0087](../../adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md),
  and [ADR-0088](../../adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)
- [PAID-01, TOOL-01, ATTR-01 and MEAS-04 in the gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. **Non-interactive pinned runner for `local-training finetune-user`:**
   - Expose a clean, documented, zero-secret headless runner / container
     entrypoint in `github.com/bajor/unpolar-post-training` pinned by immutable
     tag and digest (matching the Linux/macOS host topology and pre-staged
     artifact inventory locked in `R8-01`: verifying SHA-256 digests of
     pre-staged starting dense weights, shared-pin `labeling_teacher` and
     `verification_teacher` weights, `MEAS-04` evaluation suites, `decisions
     qualify` binary, and pinned `scrub` redaction config + pre-installed
     NaturalLanguage assets with zero `NLTagger.requestAssets` calls at job
     time without fetching anything from the internet)
     that reads an `r6-local-export.schema.json` bundle and runs the exact
     offline, zero-external-LLM-API public R7 `local-training finetune-user`
     steps (exposing zero cloud attribution backend or external LLM API flags
     and recording `attribution_model_digest` and
     `verification_teacher_digest` in the report): **mandatory**
     `local-training scrub` (GDPR Art. 5(1)(c) minimization on third-party post
     text), `ATTR-01` self-hosted `labeling_teacher` data labeling /
     attribution (`R7-05`, zero external LLM API calls), dense-only Mac
     fine-tuning + calibration + iOS derivation (`ADR-0082`,
     `REQ-ONE-TRAINING`), `MEAS-04` metric-based generalization guard **and**
     offline `verification_teacher` check (per `R7-01`, `R7-06`, zero external
     LLM API option), and `decisions qualify` (`TOOL-01`).
   - Emit structured machine-readable progress events, quarantine counts, the
     **Generalization & Local-Teacher Verification Report**, and either a
     qualified dense release bundle or a structured `withholding_code`
     (`insufficient_pairs` > `meas04_and_teacher_failed` > `meas04_degraded` >
     `teacher_verification_failed`, plus full `withholding_reasons[]`) matching
     `docs/specs/r7-training-job.schema.json` (`R8-01`).
2. **Open parity verification fixture (`PAID-01`):**
   - Add a CI test (using deterministic lightweight `LocalTeacherPort` CI
     fixtures marked `fixture: true`, refused by real packaging, under the
     `ATTR-01` socket-blocking test harness and LLM-SDK import/lockfile
     denylist) comparing on-machine DIY `local-training finetune-user` against
     the headless R8 runner on the same synthetic EN+PL fixture bundle,
     verifying identical pipeline stages, constants, `labeling_teacher` and
     `verification_teacher` paths, dense-only enforcement, `meas04_degraded` /
     `teacher_verification_failed` / `meas04_and_teacher_failed` verdicts and
     precedence, zero cloud/external-LLM-API flags or outbound network calls
     (with a seeded outbound-socket attempt failing), and zero hidden flags or
     proprietary code paths.
   - Ensure zero raw user post text or filter text is written into structured
     job logs or telemetry output.

## Verification and acceptance

- `make check` in `github.com/bajor/unpolar-post-training` (with deterministic
  `LocalTeacherPort` `fixture: true` stubs under the socket-blocking harness
  and LLM-SDK denylist) proves on-machine DIY R7 vs headless R8 runner parity
  on passing, `meas04_degraded`, `teacher_verification_failed`, and
  `meas04_and_teacher_failed` synthetic fixtures, verifies pre-staged artifact
  digest checks, and confirms zero cloud/external-LLM-API flags or outbound
  network calls (`PAID-01`, `TOOL-01`, `ATTR-01`, `MEAS-04`, `LIC-01`).

## Stop conditions

Do not fork or diverge the paid pipeline from the free R7 pipeline, do not
relax `MEAS-04`, local teacher verification, or `ADR-0082` dense-only checks
for paid runs, do not call any external third-party LLM API, and do not log
raw post or filter text.
