---
id: "L1-04"
trail: L1
repository: github.com/bajor/unpolar-post-training
depends_on: ["L1-03"]
status: Deferred
release: R4
---
# L1-04. Run the constants study

**Moved to R4, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): the project's open model tuning and the publication of its models ship in R4; this card does not run in R1, R2 or R3.

**[design choice]** The margins and the minimum number of test items are set
from many measured runs, not chosen, and the owner approves the margins,
because they define "worse"
([research note, section 7](../../research/2026-11-30-measuring-trained-models.md#7-the-constants-study)).
This card unlocks `measure`.

## Read first

- [How to execute R2, R3 and R4 cards](../README.md#how-to-execute)
- The research note's
  [section 7](../../research/2026-11-30-measuring-trained-models.md#7-the-constants-study)
- The rows "Measurement constants are unset", "The gate withholds good
  models on little data", "Comparison with earlier releases" and "What a
  `group_id` groups" in [section 18](../../18-risks-and-unknowns.md)

## Deliver

1. Study manifests (L0-03) for the note's kinds of run, all with the pinned
   recipe: the real items; the items with their labels swapped; a run that
   changes nothing; and two runs on two random halves of the real training
   items.
2. One sweep (L1-01) on pods within the owner's budget, with its ledger rows.
3. For each run, the three statistics on many test sets of each size in a
   grid, drawn from a large held-out pool, with each candidate margin: the
   bound's coverage at each size, the pass rate of each kind of run, and the
   label rates between the half runs and of the real run against its
   original. The bounds, verdicts and labels come from the framework's
   functions (L1-02, L1-03); `ops/study` only counts them into these rates
   (RUN-01). Then the note's step 4 on published labels **[design
   choice]**: a higher and a lower share of the negatives replaced by items
   drawn at random, to check that the order of two models does not change
   under label noise.
4. The share of items that trains when the split groups items by a source
   group identifier, as section 18 asks. When the pinned source revision has
   no group column, each item is its own group and the page says so; when it
   has one, the manifest names it (L0-03).
5. A measurement page in the product repository's
   `docs/architecture/measurements/` with every number and its run, and the
   proposed constants: the margins, the minimum test items and the confirmed
   test share. The study runs read the same kind of input as the project's
   releases (L0-03), so L2 uses the approved constants without a second
   study.
6. After the owner's approval, the constants file of the training repository
   changes through its protected-path review, and `measure` runs with it on
   a fixture. Section 18's four rows take the result.

## Verification and evidence

The page names each run's ledger row. The swapped run is released at most 5
times in 100 at the proposed minimum, as the note requires, or the page says
it is not.

## Stop conditions

The owner decides the margins. If no margin gives an acceptable pass rate at
the test-pool sizes the project's datasets give, stop with the note's options: a larger
minimum or another rule from its section 5. Never fill in a constant to make
a run pass.

## Acceptance

- The page is written, and the owner's approval of the margins is recorded.
- The constants file is merged through protected review, and `measure` runs
  with it on a fixture.
