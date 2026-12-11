---
id: "L0-03"
trail: L0
repository: github.com/bajor/unpolar-training
depends_on: ["L0-02-bdd", "P2-01-bdd"]
status: Deferred
tier: Premium
release: R2-or-later
---
# L0-03. Study pairs from the scrubbed corpus

**[design choice]** The first runs train on pairs built the way the app
builds them, so the first loop and the constants study (L1-04) read the same
kind of input
([research note, section 7](../../research/2026-11-30-measuring-trained-models.md#7-the-constants-study),
step 1).

## Read first

- [How to execute R2 cards](../README.md#how-to-execute)
- [Section 8.8](../../08-ml-architecture.md#88-personal-training-from-clustered-marks),
  steps 2 and 6, and the test pairs of
  [section 8.9](../../08-ml-architecture.md#89-measurement-against-the-original)
- The research note's
  [section 6](../../research/2026-11-30-measuring-trained-models.md#6-splitting-without-leaks)
  and [section 7](../../research/2026-11-30-measuring-trained-models.md#7-the-constants-study)

## Deliver

1. A builder in `ops/study/` that reads the scrubbed corpus and a study
   manifest and writes pairs. A positive is a comment whose share for the
   manifest's attribute is above the manifest's share, and its OK sample is
   a comment drawn at random with the manifest's seed, so some OK samples are
   positives, as in real collection. The attribute, share, seed and pair
   count are study parameters recorded in the manifest, not framework
   constants.
2. A fixed split by identifier. The identifier is chosen from the pinned
   source revision's columns, a stable ID column if it has one and otherwise
   a digest of the source text, and the manifest records the choice. An item
   is in the test pool exactly when the hash of its identifier and the study
   salt is below the test share. A pair that holds a test-pool item never
   reaches training.
3. Labelled format-2 decisions for one two-answer fixture filter, with "yes"
   hiding an item, whose wording is a study parameter: each positive is a yes
   example and its OK sample a no example, in basal's JSONL with the question
   in every prompt. With two answers no model chooses the gold answer
   (8.8 step 6).
4. Property tests with Hypothesis: the split depends only on the identifier
   and the salt; yes and no examples are equal in number; no test-pool item
   is in the training file; one manifest gives one set of output digests.

## Verification and evidence

Seeded deviations: a test-pool item copied into the training file, and a
split that reads the seed. Both fail the properties. Record the counts of
pairs, test-pool items and positives among OK samples for the first
manifest.

## Stop conditions

The builder reads only the approved scrubbed corpus and trains nothing. Its
examples come from Civil Comments' published labels, the path that
[section 8.9](../../08-ml-architecture.md#89-measurement-against-the-original)
gives the constants study; a user's examples still come only from `cluster`
(CAT-01). It is not a way into `train` for any other data. Never put a
retention-suite case in a pair.

## Acceptance

- Pairs, split and decisions are reproducible from the manifest.
- The properties pass, and each seeded deviation fails them.
