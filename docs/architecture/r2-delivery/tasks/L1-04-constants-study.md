---
id: "L1-04"
trail: L1
repository: github.com/bajor/unpolar-training
depends_on: ["L1-03-bdd", "P2-01-bdd"]
status: Deferred
tier: Premium
release: R2-or-later
---
# L1-04. Run the constants study

**[design choice]** The margins and the minimum number of test pairs are set
from many measured runs, not chosen, and the owner approves the margins,
because they define "worse"
([research note, section 7](../../research/2026-11-30-measuring-trained-models.md#7-the-constants-study)).
This card unlocks `measure`.

## Read first

- [How to execute R2 cards](../README.md#how-to-execute)
- The research note's
  [section 7](../../research/2026-11-30-measuring-trained-models.md#7-the-constants-study)
  and [section 9](../../research/2026-11-30-measuring-trained-models.md#9-comparing-with-a-users-earlier-releases)
- The rows "Measurement constants are unset", "The gate withholds good
  models on little data", "Comparison with earlier releases" and "What a
  `group_id` groups" in [section 18](../../18-risks-and-unknowns.md)

## Deliver

1. Study manifests for the note's kinds of run, all with the pinned recipe:
   real pairs; pairs with the two sides swapped; a run that changes nothing;
   and two runs on two random halves of the real training pairs.
2. One sweep (L1-01) on pods within the owner's budget, with its ledger rows.
3. For each run, the three statistics on many test sets of each size in a
   grid, drawn from a large held-out pool, with each candidate margin: the
   bound's coverage at each size, the pass rate of each kind of run, and the
   label rates between the half runs and of the real run against its
   original. The bounds, verdicts and labels come from the framework's
   functions (L1-02, L1-03); `ops/study` only counts them into these rates
   (RUN-01). Then the note's step 4, with a higher and a lower share of
   positives among OK samples.
4. The share of pairs that trains when pairs are grouped, as section 18
   asks. The corpus has no groups, so the study assigns group sizes and the
   page states them **[assumption: sizes, until section 32.3 defines what a
   group holds]**.
5. A measurement page in the product repository's
   `docs/architecture/measurements/` with every number and its run, and the
   proposed constants: the margins, the minimum test pairs and the confirmed
   test share. The page states that the study runs trained on pairs that did
   not pass through `cluster` (L0-03); L3 confirms the constants on runs
   through `cluster` before the first personal release.
6. After the owner's approval, the constants file of the training repository
   changes through its protected-path review, and `measure` runs with it on
   a fixture. Section 18's four rows take the result.

## Verification and evidence

The page names each run's ledger row. The swapped run is released at most 5
times in 100 at the proposed minimum, as the note requires, or the page says
it is not.

## Stop conditions

The owner decides the margins. If no margin gives an acceptable pass rate at
the sizes users are expected to have, stop with the note's options: a larger
minimum or another rule from its section 5. Never fill in a constant to make
a run pass.

## Acceptance

- The page is written, and the owner's approval of the margins is recorded.
- The constants file is merged through protected review, and `measure` runs
  with it on a fixture.
