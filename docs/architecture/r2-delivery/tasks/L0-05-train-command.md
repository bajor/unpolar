---
id: "L0-05"
trail: L0
repository: github.com/bajor/unpolar-post-training
depends_on: ["L0-03", "ENG-R6-01"]
status: Deferred
release: R6
---
# L0-05. Train, export and calibrate the Mac model

**Moved to R6, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): the project's open model tuning and the publication of its models ship in R6; this card does not run in R1, R2, R3, R4 or R5.

**[design choice; amended by [ADR-0090](../../adr/0090-decouple-from-basal-from-r2-onward.md)]**
`train` runs the pinned open-source (`LIC-01`-approved permissive OSI)
LoRA/GGUF/calibration toolchain (zero mandatory
`basal-finetune`/`basal-export-gguf`/`basal-calibrate` dependency), and its
settings come only from the protected constants file at the commit that runs,
so two runs with different settings are two commits, never a flag.

## Read first

- [How to execute R2–R8 cards](../README.md#how-to-execute)
- [ADR-0090](../../adr/0090-decouple-from-basal-from-r2-onward.md)
- [Section 8.8](../../08-ml-architecture.md#88-open-model-tuning-on-public-datasets)
  and the `train` row of the
  [framework table](../../08-ml-architecture.md#811-open-source-training-framework)
- MODEL-04, TOOL-01 and HIST-01 in the
  [gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. `local-training train`: runs the pinned open-source (`LIC-01`-approved
   permissive OSI) LoRA fine-tuning pipeline on the labelled decisions of
   L0-03 from any `LIC-01`-approved dense starting model, with a LoRA adapter
   on the decoder's linear layers, the loss on the option codes, both option
   orders and its default held-out quarter split by source group; merges the
   adapter and exports the fused GGUF (`--outtype q8_0` or recipe quant); and
   fits temperature calibration on the held-out quarter against raw option
   logits emitted by `unpolar-inference`'s pinned `decisions eval --raw-logits`
   CLI (`macos-decision` on macOS; `R4-02` `linux-decision` / `ENG-R6-01`
   `linux-cuda` CLI on Linux; zero second inference implementation per
   `TOOL-01`).
   It writes the fused Mac GGUF, the calibration file and the training record:
   `fused_adapter_sha256`, the toolchain lock digest, the starting model
   digest, the input digests and the constants file's digest. Any
   training-time accuracy log is discarded (8.2).
2. The settings `train` passes to the training toolchain live in the protected
   constants file of the training repository (20.7). `train` has no flag,
   file or environment variable that changes them, and TOOL-01's fixture
   that passes one fails. An experiment with other settings runs from a
   commit that changes the file. Its image is listed in the image lock on
   `main` through the protected review, although the commit itself need not
   merge, and the ledger records that commit (L1).
3. A run of `train` on the tiny fixture model conforming to an admitted
   declarative decision contract, on the Linux queue, verifying byte- and
   token-exact prompt-rendering parity against pinned `unpolar-inference`
   frozen golden fixtures (`contract/basal-format2/` or
   `contract/declarative-v2/` defined by `BYOM-01` and produced by `BYOM-02`,
   keyed by `(decision_contract, canonical_vocab_sha256,
   render_config_sha256)` per
   [`uvocab-v1-format.md` §3.1](../../specs/uvocab-v1-format.md#31-render_config_sha256-framing-dec-01--tool-01-golden-fixture-key))
   and, for the synthetic tiny fixture model, pinned `decisions render-prompt`
   CLI output (`ENG-R6-01`, `TOOL-01`), and recording its wall time and peak
   memory in the HIST-01 entry.

## Verification and evidence

Seeded: an unpinned toolchain dependency, a setting passed on the command line,
an unfused adapter offered to `export`, and a training prompt template
diverging from the pinned `unpolar-inference` golden fixtures (`TOOL-01`). Each
fails with the field named. Record the fixture run's output digests.

## Stop conditions

Never train the iOS model on examples (MODEL-04), never ship an unfused
adapter and never keep training-time accuracy logs as a measurement. Nothing in
this card measures a model.

## Acceptance

- The fixture run writes the GGUF, the calibration file and the training
  record.
- Each seeded case fails.
