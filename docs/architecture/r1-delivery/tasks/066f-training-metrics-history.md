---
id: "066f"
trail: I
repository: github.com/bajor/unpolar-post-training
depends_on: ["066b-bdd", "BYOM-01"]
status: Deferred
release: R6
---
# 066f. Record training metrics with time and commit before every push in `unpolar-post-training` (R6)

**Moved to R6 (formerly R3 in ADR-0081; renumbered by ADR-0084 and ADR-0089)** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md), superseding the 2026-12-06 R2 deferral of [ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): the project's open model tuning and the publication of its models ship in R6; this card does not run in R1, R2, R3, R4 or R5.

**[user requirement, 2026-11-27 UTC]** The training repository has a
verification skill that, before every push, records the current metrics with
the UTC time and the measured commit, so the repository carries its own
metrics history the way the product's `performance/measurements/` does
([task P09](P09-device-performance-history.md)). It records runnability and
performance numbers only, never model quality
(HIST-01, [section 20](../../20-enforcement.md#203-gate-catalog)). Only its
follow-up card waits for this one.

## Read first

- [Agent protocol](../agent-protocol.md)
- [HIST-01](../../20-enforcement.md#203-gate-catalog) and
  [the training repository](../../20-enforcement.md#207-the-training-repository)
- [The open-source training framework](../../08-ml-architecture.md#811-open-source-training-framework)

## Dependencies

- 066b: the repository, its pinned generic skills including
  `create-verification-skill`, the locks and the R6 `derive`, `check` and
  `package` commands whose runs produce the metrics.

## Deliver

1. Create `docs/measurements/history/` in the repository. One entry per run:
   the UTC time, the full measured commit, the pinned inference tag from
   `model-import.lock.json`, tool and OS versions, the host class without
   host identifiers, and the current metrics: wall time and peak memory of
   `derive` and `check` on the tiny fixture model, the sizes of what
   `package` writes, and the divergence numbers the pinned `decisions
   check` reports for the derived fixture (MODEL-05 reporting, not a
   quality judgment).
   **[design choice]** Each value carries the record fields of [task
   P01a](P01a-performance-reports-for-every-repository.md#terms). Its `threshold_pct`
   tells a real change from run-to-run noise: `0` for a value the same
   inputs reproduce exactly, such as a size or a readout; for a timing or
   memory value, the largest difference in percent between the median of
   at least three runs on one commit and any one of them, measured again
   when the host class, OS or tool versions change; or `none` with its
   reason. It is a noise band, not a budget.
2. Follow `create-verification-skill` once to write
   `.agents/skills/metrics-history/SKILL.md`: before any push, run the
   commands that produce the metrics, append the entry and commit it with
   the push. A metric that cannot be measured is recorded as blocked, never
   invented.
3. Add HIST-01 to this repository's `make check`, under the stage-T rules of
   section 20.7: fail when the newest entry does not name the measured
   commit, when a measured path changed after it, or when a value lacks its
   source or its threshold. Evidence-only commits after the measured commit
   keep the entry valid.

## Verification and evidence

Seed: a push with no entry for the current commit; an entry naming another
commit; a value without a source or a threshold; a measured-path change
after the newest entry. Each fails HIST-01 with the entry and field named.
The history entry for one commit is reproducible: two runs record the same
commit and sources, with their own times and timings.

## Stop conditions

No quality metric, no model comparison and no annotation-derived number
(HIST-01): a measurement record belongs to one release and never enters
this history. CI measures synthetic fixtures only, and no model weights enter
git (HYG-01). The L0 and L1 commands get history fields only when they exist.

## Acceptance

- `docs/measurements/history/` holds this task's first entry, naming the UTC
  time, the measured commit, the pinned inference tag and each value's
  source.
- Each seeded fixture fails HIST-01 until a fresh entry is recorded.
- A fresh session discovers `metrics-history`, and the skill names the entry
  path and the command that produces each metric.
