---
type: Issue
id: "R7-06"
trail: R7-FT
release: R7
repository: github.com/bajor/unpolar-post-training
depends_on: ["R7-05"]
status: Deferred
---
# R7-06. R7 fine-tuning generalization and anti-forgetting guard (`MEAS-04`)

**[user requirement, 2026-12-26 UTC; Deferred to R7; [ADR-0087](../../adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)]**
Extends `github.com/bajor/unpolar-post-training` with a mandatory
**generalization and anti-forgetting evaluation** (`MEAS-04`) that measures
every user-fine-tuned model against its starting/original model across both
held-out attributed user pairs and a multi-domain, unseen-question EN+PL
generalization suite, refusing to package a model whose general capabilities or
calibration degrade beyond protected margins.

## Read first

- [Task R7-01](R7-01-r7-local-collection-attribution-and-generalization-design.md)
  (selected generalization datasets and margins)
- [Task R7-05](R7-05-r7-ai-pair-to-question-attribution-pipeline.md)
- [Section 8.9: Measurement against the original](../../08-ml-architecture.md#89-measurement-against-the-original)
  and [Task L1-02](L1-02-full-measurement-function.md)
- [ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)
  and [ADR-0087](../../adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)
- [MEAS-01, MEAS-04 and LIC-01 in the gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. **Multi-domain, unseen-question generalization suite (`LIC-01` approved):**
   - Integrate the openly licensed EN and PL public evaluation suites approved
     in `R7-01` (covering diverse topics and filter questions disjoint from the
     user's fine-tuning set, alongside the existing HateCheck EN+PL retention
     suite), pinned by exact dataset revision and SHA-256 digest.
   - Ensure zero generalization-suite items ever enter fine-tuning or
     temperature calibration (`MEAS-01` / `MEAS-04`).
2. **Generalization measurement command (`local-training measure-generalization`):**
   - Evaluates the fine-tuned candidate and its starting/original model on the
     same items through the exported GGUF + calibration tuple (never training
     weights):
     - **User held-out split:** strict zero-leakage group/dedup split of
       attributed user pairs (reporting whether the model improved on the
       user's own filter questions).
     - **Generalization & retention slices:** separation (AUROC), balanced
       decision accuracy, and calibration diagnostics (ECE and Brier score) per
       slice and language (EN, PL), computing one-sided paired bootstrap lower
       bounds against the original starting model (`metric_verdict`: `noWorse`
       vs `degraded`).
     - **Always-local verification teacher check (`R7-01` contract, zero
       external LLM API or cloud option):** evaluates the fine-tuned
       candidate's decisions on held-out attributed user pairs and the `R7-01`
       unseen-question sample using the pinned local open-weights
       `verification_teacher` model (distinct model family from
       `labeling_teacher` per `R7-01`, `LIC-01`, strictly offline behind
       `LocalTeacherPort` with zero external LLM API or cloud backend option,
       following the post-[ADR-0083](../../adr/0083-withdraw-deterministic-inference.md)
       margin-tolerant repeatability protocol from `R7-01`), emitting
       `teacher_verdict` (`pass` vs `failed` with reason codes and
       `verification_teacher_digest`).
   - Emits a machine-readable and human-readable **Generalization &
     Local-Teacher Verification Report** recording every slice delta,
     confidence bound, `metric_verdict`, `teacher_verdict`,
     `attribution_model_digest`, `verification_teacher_digest`,
     `withholding_reasons[]`, and the single deterministic `withholding_code`
     following `R7-01` precedence (`insufficient_pairs` >
     `meas04_and_teacher_failed` > `meas04_degraded` >
     `teacher_verification_failed`; `pass` only when
     `metric_verdict == noWorse && teacher_verdict == pass`).
3. **Fail-closed user-run packaging gate (`MEAS-04`):**
   - The R7 user-run `package` path (strictly separate from R6 project
     `OPEN-01`/`DATA-01`/`MEAS-01` publication under `ops/publish-run`) refuses
     to emit a user model bundle when `metric_verdict != noWorse`,
     `teacher_verdict != pass`, the report carries `fixture: true`, or the
     report is missing or computed against a different model/constants/teacher
     digest, with zero silent override. Project releases remain strictly
     governed by `OPEN-01` and `MEAS-01`.

## Verification and acceptance

- `MEAS-04` property and fixture tests in `github.com/bajor/unpolar-post-training`
  (using deterministic lightweight `LocalTeacherPort` CI fixtures marked
  `fixture: true`, refused by real packaging):
  - A candidate identical to its original passes (`metric_verdict == noWorse`
    and `teacher_verdict == pass`) across every slice.
  - A seeded overfitted/catastrophically-forgotten candidate (improving on
    synthetic user pairs while degrading on an unseen-question EN or PL slice
    or calibration) yields `meas04_degraded`, names the degraded slice/metric,
    and is refused by `package`.
  - A seeded candidate rejected by the local `verification_teacher` fixture
    yields `teacher_verification_failed` (and when combined with metric
    degradation yields `meas04_and_teacher_failed` with both reasons in
    `withholding_reasons[]`) and is refused by `package`;
    `measure-generalization` reads only pre-staged, SHA-256-verified weights
    and suites, exposes zero external LLM API or cloud backend flags, writes
    only aggregate metrics/codes/digests/paths to stdout/stderr (never raw post
    or filter text), and passes the `ATTR-01` socket-blocking test harness,
    LLM-SDK import/lockfile denylist, and stdout/stderr leak check (with seeded
    outbound-socket, forbidden-import, and stdout-leak negative fixtures
    failing).
  - Any overlap between training inputs and generalization-suite items fails
    before training starts.

## Stop conditions

Do not use unapproved or non-commercial datasets (`LIC-01`), do not rely on a
single-question retention check alone, and do not add a silent override flag to
bypass a `degraded` generalization verdict.
