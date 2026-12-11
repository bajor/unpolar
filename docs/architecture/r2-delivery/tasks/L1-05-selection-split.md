---
id: "L1-05"
trail: L1
repository: github.com/bajor/unpolar-training
depends_on: ["L1-04-bdd", "P2-01-bdd"]
status: Deferred
tier: Premium
release: R2-or-later
---
# L1-05. Choose on a selection split, confirm on the test pool once

**[design choice]** When many runs compete, the best one on the test pool
looks better than it is. The project chooses between runs on a separate
selection split and looks at the chosen run's test pool once
([section 8.9](../../08-ml-architecture.md#89-measurement-against-the-original)
on the best of several values).

## Read first

- [How to execute R2 cards](../README.md#how-to-execute)
- [Task L0-03](L0-03-study-pairs.md) for the split and
  [task L1-03](L1-03-compare-runs.md) for the leaderboard
- The research note's
  [section 6](../../research/2026-11-30-measuring-trained-models.md#6-splitting-without-leaks)

## Deliver

1. A selection split carved from items outside the test pool, by their own
   hash with a separate salt. Adding it moves no test item, so earlier runs
   stay comparable on the test pool.
2. The leaderboard ranks candidates on the selection split only. A sweep's
   test-pool result is computed once, for the candidate the owner chooses,
   and the ledger records that look. A second look at the same sweep's test
   pool needs the owner's reason in the ledger, and RUN-01 refuses one
   without it.
3. The runbook gains the rule: choose on the selection split, confirm on the
   test pool once.

## Verification and evidence

Properties: selection and test items are disjoint for every manifest, and
the test pool is the same with and without the selection split. Seeded: a
second test-pool look without a recorded reason is refused.

## Stop conditions

The selection split is for the project's choices between runs. It never
enters a user's run or `measure`, whose test pairs 8.9 defines.

## Acceptance

- The properties pass, and the seeded second look is refused.
- The runbook states the rule.
