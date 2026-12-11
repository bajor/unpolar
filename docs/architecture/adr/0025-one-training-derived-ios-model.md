---
type: ADR
status: Partly superseded
superseded_by: "0032"
amended_by: "0034, 0047"
---
# ADR-0025: Train the Mac model once; derive the iOS model from it

**Changed on 2026-11-20 by [ADR-0032](0032-basal-runtime-prompts.md):** the
derived iOS model keeps pico's architecture and its run-time questions: the
Mac model's weights (stock, or with the personal adapter fused in) with a
trimmed vocabulary, or a student of pico's architecture distilled from the
Mac model's answers. The
multilingual-e5-small student, head-only derivation and the Mac screen below
are replaced, and the sentence that the derived model need not keep the
primary's architecture or arbitrary-question interface is reversed by the
owner. One training and the lineage rule stand.

**Changed on 2026-11-14 by
[ADR-0029](0029-llm-named-clusters-no-evaluation.md):** the derivation
pipeline and lineage below stand, but every evaluation, agreement gate,
human holdout and calibration step mentioned here was removed. A derived
model passes only the device checks. The derivation cost and the Mac-only
consequence below were updated on 2026-11-16 to match
[ADR-0031](0031-baked-classifier-no-prompt.md) and section 8.10.

**Changed on 2026-11-30 by [ADR-0047](0047-measured-training-and-premium-model-history.md):**
a model derived from a trained primary is measured again, though not as
described below: against the original iPhone and iPad model, on the test
pairs and the retention suite, with no human holdout. A derived model of the
stock base still passes only the device checks.

## Context

The two inference profiles (ADR-0022) run different models: a compact encoder
on iPhone and iPad and a basal decision model on Mac. Training each on labels
would double the training pipeline, the label requirements and the
evaluation, and would let the platforms judge the same content differently. On
2026-11-11 the product owner asked for one training: train the larger Mac
model, then distill, prune and optimize it into the iOS model.

## Decision

**[design choice]** Only the primary model (`macos-decision`) is trained or
fine-tuned, for every model choice: stock, dataset-tuned and personal. The iOS
model (`ios-encoder`) is an optimized derivative of that primary's
decision behavior through one versioned pipeline. In the current reference
recipe, the shipped primary scores an unlabeled corpus, the student vocabulary
is trimmed, the student is distilled on those scores, layers are pruned if latency requires,
weights are quantized, and outputs are calibrated to the primary and gated.
The student starts from multilingual-e5-small, because pruning pico itself to
the 32 MB cap would keep about 4% of its parameters. Personal adaptations and
custom criteria reach iOS as head-only derivations on the frozen released
backbone.

Jev-type describes the [decision interface, not a network architecture](../30-inference-placement.md#decision-contract-and-user-imported-models).
The derived model need not retain the primary's architecture or arbitrary-question
interface. Other optimization recipes use the same lineage, compatibility
and device checks in section 8.10; they are not separate label-training paths.

## Consequences

- One training pipeline, one label set and one calibration source. The derived
  model is evaluated on the same human holdout as the primary and must also
  agree with it.
- Derivation costs primary inference over the corpus. Since ADR-0031 scoring
  reads only the cut post: about 4.2 hours for 100,000 items of 128 tokens on
  a MacBook Air M4, and about 51 minutes for a head-only derivation over
  20,000 items **[computed, section 8.10 rule 7]**. The project runs full
  derivations; self-hosted users run head-only derivations.
- A category whose derived head fails the device checks is Mac-only, and iOS
  says so (section 30.5).
- One training is the rule for the project's own pipeline. Users choose the
  Mac model and the iPhone and iPad model independently and may import models
  that are not derived from each other, if they pass the same checks; the Mac
  screens only with an encoder measured against its model (section 8.10
  rules 5 and 6, REQ-USER-MODELS).
- Premium runs a full derivation per user from that user's fine-tuned primary,
  so Premium users get their own derived iOS model; its GPU time is the main
  Premium cost per user **[assumption]**.
- "Stock" on iOS means the derived model of stock pico; this resolves the open
  question in section 2.
- Rejected: separate iOS training (two pipelines that drift apart); iOS
  embedding prototypes fitted to user examples (a second training path);
  assuming pruning pico alone meets the iOS cap and quality gates (no evidence
  at a 25-fold reduction); scoring
  with training-time float weights instead of the shipped artifact (iOS would
  learn a model that no Mac runs).

## Verification

Specification: [section 8.10](../08-ml-architecture.md#810-one-training-derived-ios-model).
Gate MODEL-04 in [section 20](../20-enforcement.md). Accepted after one full
derivation from stock pico produces an artifact that passes MODEL-01 to
MODEL-05 and PERF-01 on the measured iOS devices (section 29.5).
