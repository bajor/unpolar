---
id: "L1-01"
trail: L1
repository: github.com/bajor/unpolar-post-training
depends_on: ["L0-09"]
status: Deferred
release: R4
---
# L1-01. Sweep many runs within one budget

**Moved to R4, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): the project's open model tuning and the publication of its models ship in R4; this card does not run in R1, R2 or R3.

**[design choice]** Many runs are one sweep with one total budget: the
runner starts them, stops starting new ones before the budget runs out, and
resumes after an interruption without repeating finished runs.

## Read first

- [How to execute R2, R3 and R4 cards](../README.md#how-to-execute)
- [Task L0-04](L0-04-runpod-runner.md) and [task L0-08](L0-08-ledger-and-run-publication.md)
- RUN-01 in the [gate catalog](../../20-enforcement.md#203-gate-catalog)
- The manual steps L0-09 listed in its handoff

## Deliver

1. A sweep file: run manifests, or one manifest template with a parameter
   grid; a total GPU-hour budget; and a cap on pods that run at once. Each
   run names an image digest that the image lock on `main` lists, so runs
   with different framework settings come from different commits (L0-05).
2. `ops/runpod sweep <file>`: start runs up to the cap; start no run whose
   own budget is more than what remains; retry a run whose pod was lost once
   and record both attempts; on restart, read the ledger and skip runs that
   finished; publish each finished run with `ops/publish-run`.
3. RUN-01 cases for sweeps: a sweep without a total budget fails before any
   pod starts, and a spent total budget terminates every pod of the sweep.

## Verification and evidence

Fake-API tests: a sweep interrupted after two of five runs resumes with three;
a lost pod is retried once; a spent budget terminates all pods. One small
real sweep within a budget the owner approves, with its ledger rows.

## Stop conditions

The total budget is the owner's. Never raise it to finish a sweep; stop and
report what is left.

## Acceptance

- The fake-API cases pass, and each seeded RUN-01 case fails.
- The real sweep's runs each have one ledger row and a terminated pod.
