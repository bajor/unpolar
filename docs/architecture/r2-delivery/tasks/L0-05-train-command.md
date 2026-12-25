---
id: "L0-05"
trail: L0
repository: github.com/bajor/unpolar-post-training
depends_on: ["L0-03"]
status: Deferred
release: R4
---
# L0-05. Train, export and calibrate the Mac model

**Moved to R4, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): the project's open model tuning and the publication of its models ship in R4; this card does not run in R1, R2 or R3.

**[design choice]** `train` runs basal's own tools at the pinned tag, and its
settings come only from the protected constants file at the commit that
runs, so two runs with different settings are two commits, never a flag.

## Read first

- [How to execute R2, R3 and R4 cards](../README.md#how-to-execute)
- [Section 8.8](../../08-ml-architecture.md#88-open-model-tuning-on-public-datasets)
  and the `train` row of the
  [framework table](../../08-ml-architecture.md#811-open-source-training-framework)
- [Section 8.1](../../08-ml-architecture.md#81-models-and-evidence-limits)
  on basal's fine-tuning guide
- MODEL-04, TOOL-01 and HIST-01 in the
  [gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. `local-training train`: `basal-finetune` at the pinned basal tag on the
   labelled decisions of L0-03, from the starting model, with a LoRA adapter on the
   decoder's linear layers, the loss on the option codes, both option orders
   and its default held-out quarter split by source group; then
   `basal-export-gguf --outtype q8_0` on the merged weights; then
   `basal-calibrate` on the held-out quarter against that GGUF served by
   `basal-serve --mode gguf`. It writes the fused Mac GGUF, the calibration
   file and the training record: `fused_adapter_sha256`, the basal tag, the
   input digests and the constants file's digest. basal's accuracy reports
   are discarded (8.2).
2. The settings `train` passes to `basal-finetune` live in the protected
   constants file of the training repository (20.7). `train` has no flag,
   file or environment variable that changes them, and TOOL-01's fixture
   that passes one fails. An experiment with other settings runs from a
   commit that changes the file. Its image is listed in the image lock on
   `main` through the protected review, although the commit itself need not
   merge, and the ledger records that commit (L1).
3. A run of `train` on the tiny fixture model in basal's format, on the
   Linux queue, and its wall time and peak memory in the HIST-01 entry.

## Verification and evidence

Seeded: an unpinned basal tag, a setting passed on the command line and an
unfused adapter offered to `export`. Each fails with the field named. Record
the fixture run's output digests.

## Stop conditions

Never train the iOS model on examples (MODEL-04), never ship an unfused
adapter and never keep basal's accuracy reports as a measurement. Nothing in
this card measures a model.

## Acceptance

- The fixture run writes the GGUF, the calibration file and the training
  record.
- Each seeded case fails.
