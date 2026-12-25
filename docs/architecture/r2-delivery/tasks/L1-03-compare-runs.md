---
id: "L1-03"
trail: L1
repository: github.com/bajor/unpolar-post-training
depends_on: ["L1-02"]
status: Deferred
release: R4
---
# L1-03. Compare runs with each other

**Moved to R4, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): the project's open model tuning and the publication of its models ship in R4; this card does not run in R1, R2 or R3.

**[design choice]** Two runs are compared only on the same items, from
answers stored when each run was evaluated, so comparing many versions costs
no new serving and never mixes test pools.

## Read first

- [How to execute R2, R3 and R4 cards](../README.md#how-to-execute)
- The comparison with the project's earlier releases in
  [section 8.9](../../08-ml-architecture.md#89-measurement-against-the-original)
  and [ADR-0048](../../adr/0048-compare-with-earlier-releases.md)
- MEAS-03 in the [gate catalog](../../20-enforcement.md#203-gate-catalog)
- The measurement record's parts in
  [section 8.7](../../08-ml-architecture.md#87-model-release-record)

## Deliver

1. `ops/study evaluate` keeps each test-pool and suite item's hide
   probability, keyed by item identifier and tuple hash, in its run folder.
   Only study runs on approved public data do this: a measurement record
   never holds one row's answer (8.7), `local-training` writes no such file,
   and `ops/study evaluate` refuses inputs that are not study inputs
   (RUN-01).
2. The comparison of 8.9 as a pure function in the framework: the paired
   bootstrap differences, their 5th and 95th percentiles and the labels
   `better`, `worse` and `cannotTell`, with MEAS-03's property tests. The
   comparison inside `measure` reuses it later (L2).
3. `ops/compare <run> <run>` from the stored answers, only when the
   comparability key matches: split rule digest, test pool digest, suite
   digest and metrics version. Otherwise it names the part of the key that
   differs. Add these refusals to RUN-01's tests.
4. A leaderboard regenerated from the ledger: runs with one comparability
   key, each with its statistics and its label against a chosen reference
   run. It states that the best of many runs overstates (8.9).

## Verification and evidence

Fixtures: two runs with equal answers are `cannotTell` on every statistic;
runs with different keys are refused, naming the field; the leaderboard
regenerates byte for byte.

## Stop conditions

A comparison decides nothing about a release (MEAS-03). Never compare runs
whose keys differ by recomputing one of them on the other's items.

## Acceptance

- MEAS-03's properties pass on the pure function.
- `ops/compare` and the leaderboard behave as the fixtures state.
