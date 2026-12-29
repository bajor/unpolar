---
id: "L0-03"
trail: L0
repository: github.com/bajor/unpolar-post-training
depends_on: ["L0-02", "ENG-R6-01"]
status: Deferred
release: R6
---
# L0-03. Study items with their published labels

**Moved to R6, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): the project's open model tuning and the publication of its models ship in R6; this card does not run in R1, R2, R3, R4 or R5.

**[design choice]** The first runs train on items of the scrubbed public
corpus with the labels the dataset publishes, the same kind of input the
project's releases train and are measured on, so the first loop and the
constants study (L1-04) read what releases will read
([section 8.8](../../08-ml-architecture.md#88-open-model-tuning-on-public-datasets),
REQ-OPEN-TRAINING). Nobody labels anything for a run.

## Read first

- [How to execute R2–R8 cards](../README.md#how-to-execute)
- [Section 8.8](../../08-ml-architecture.md#88-open-model-tuning-on-public-datasets)
  and the test items of
  [section 8.9](../../08-ml-architecture.md#89-measurement-against-the-original)
- The research note's
  [section 6](../../research/2026-11-30-measuring-trained-models.md#6-splitting-without-leaks)
  and [section 7](../../research/2026-11-30-measuring-trained-models.md#7-the-constants-study)
- The Civil Comments row of the
  [register](../../14-licensing-strategy.md#commercial-use-register)

## Deliver

1. A builder in `ops/study/` that reads the scrubbed corpus and a study
   manifest and writes labelled items. A positive is an item whose published
   share for the manifest's attribute is at or above the manifest's upper
   share; a negative is one whose share is at or below its lower share; items
   between them are not used. The builder draws equal numbers of positives
   and negatives with the manifest's seed. The attribute, both shares, the
   seed and the item count are study parameters recorded in the manifest,
   not framework constants.
2. A fixed split by source group identifier. The identifier is chosen from
   the pinned source revision's columns: a group column if it has one,
   otherwise a stable ID column, otherwise a digest of the source text; the
   manifest records the choice. An item
   is in the test pool exactly when the hash of its identifier and the study
   salt is below the test share. A test-pool item never reaches training or
   calibration.
3. Labelled declarative decision records for one two-answer fixture filter, with
   "yes" hiding an item, whose wording is a study parameter: each positive is a
   yes example and each negative a no example, in the framework's declarative
   decision JSONL schema with the question in every prompt
   ([ADR-0090](../../adr/0090-decouple-from-basal-from-r2-onward.md)). The gold
   answer comes from the published label, never from a model. Test-pool items
   become test decisions with no gold answer in the prompt, labelled only by
   their published class.
4. Property tests with Hypothesis and train/serve prompt-parity checks
   (`TOOL-01`): the split depends only on the identifier and the salt; yes and
   no examples are equal in number; no test-pool item is in the training file;
   one manifest gives one set of output digests; and the prompt renderer
   converting declarative decision JSONL reproduces byte- and token-exactly
   both pinned `unpolar-inference` frozen golden fixtures
   (`contract/basal-format2/` and `contract/declarative-v2/` defined by
   `BYOM-01` and produced by `BYOM-02`, keyed by `(decision_contract,
   canonical_vocab_sha256, render_config_sha256)` per
   [`uvocab-v1-format.md` §3.1](../../specs/uvocab-v1-format.md#31-render_config_sha256-framing-dec-01--tool-01-golden-fixture-key))
   and, for synthetic tiny fixture models, pinned `decisions render-prompt` CLI
   output (`ENG-R6-01`).

## Verification and evidence

Seeded deviations: a test-pool item copied into the training file, a split
that reads the seed, and a prompt template diverging by one token/byte from
the pinned `unpolar-inference` golden fixtures (`TOOL-01`). Each fails the
checks. Record the counts of items, test-pool items, positives and negatives
for the first manifest.

## Stop conditions

The builder reads only the approved scrubbed corpus and trains nothing. Its
labels are the dataset's published labels, the only labels
[section 8.9](../../08-ml-architecture.md#89-measurement-against-the-original)
allows; no person or model assigns one for a run. It is not a way into
`train` for any data that is not an approved public dataset
(REQ-OPEN-TRAINING). Never put a retention-suite case in an item.

## Acceptance

- Items, split and decisions are reproducible from the manifest.
- The properties pass, and each seeded deviation fails them.
