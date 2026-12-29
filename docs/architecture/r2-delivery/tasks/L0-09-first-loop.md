---
id: "L0-09"
trail: L0
repository: github.com/bajor/unpolar-post-training
depends_on: ["L0-08"]
status: Deferred
release: R6
---
# L0-09. Run the first loop end to end

**Moved to R6, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): the project's open model tuning and the publication of its models ship in R6; this card does not run in R1, R2, R3, R4 or R5.

**[design choice]** The loop exists when one real run goes through every
step and a person can repeat it from the runbook. Each manual step it
needs is a candidate for L1.

## Read first

- [One pass of the loop](../README.md#one-pass-of-the-loop) and
  [why the first loops publish runs](../README.md#why-the-first-loops-publish-runs-not-releases)
- [Section 8.10](../../08-ml-architecture.md#810-one-training-derived-ios-model)
  for deriving the iOS model of a fused primary
- [Task 071](../../r1-delivery/tasks/071-ios-default-derivation.md), which
  built `derive` for the stock base

## Deliver

1. A runbook in the training repository, `docs/runbook/loop.md`: one
   ordered step per row with who runs it, where, the command, the expected
   output and the failure condition.
2. One run by that runbook: the study manifest on the Mac; `train` on a pod;
   `derive` of the fused primary's iOS model on the pod; the outputs pulled
   to the Mac; `check` on the Mac for both profiles; `ops/study evaluate`
   against stock pico and `pico-t` on a pod; `ops/publish-run`; the ledger
   row.
3. Implement and verify generalized offline vocabulary trimming in
   `local-training derive` per
   [section 36.2.1](../../36-custom-model-verification-and-import.md#3621-vocabulary-size-constraints-and-vocabulary-trimming-ios-and-other-platforms):
   support any `LIC-01`-approved dense model (handling both tied
   `token_embd.weight` and untied `output.weight` / `lm_head` through one
   shared old-to-new token-ID map, preserving BPE merge closure and
   byte/control/chat-template/option-code tokens) and target `ios-decision`
   plus at least one additional admitted profile (e.g., `android-decision` or
   a constrained desktop profile). If `derive` refuses a fused primary, fix it
   in this card rather than trimming by hand.
4. In the handoff: the measured GPU-hours, price and wall time of each step,
   and the manual steps that L1 should automate.

## Verification and evidence

The ledger row, the run folder and the `check` reports for both profiles, plus
automated unit/integration tests of generalized `local-training derive` on (a)
a synthetic dense non-basal fixture whose untied `output.weight` rows differ
from `token_embd.weight` (verifying one shared old-to-new token-ID map and
`MODEL-05` exact-piece equivalence against its untrimmed parent) and (b) a
second target profile alongside `ios-decision`. The pods are terminated. The
spent GPU-hours stay within the budget the owner approved.

## Stop conditions

Device runs on the iPhone and the iPad need a release, and a release waits
for the constants (L1-04, then L2). Do not package this run.

## Acceptance

- One ledger row whose outputs are in the private repository.
- `check` passes on the Mac for both profiles, and the run report shows both
  tuples' statistics.
- Generalized `local-training derive` passes its untied non-basal and
  multi-profile tests (delivering the CLI documented by `D-03`).
- The runbook reproduces the run's steps.
