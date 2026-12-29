---
id: "L0-06"
trail: L0
repository: github.com/bajor/unpolar-post-training
depends_on: ["L0-04", "L0-05"]
status: Deferred
release: R6
---
# L0-06. Qualify training on a pod against the Mac

**Moved to R6, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): the project's open model tuning and the publication of its models ship in R6; this card does not run in R1, R2, R3, R4 or R5.

**[design choice; amended by [ADR-0090](../../adr/0090-decouple-from-basal-from-r2-onward.md)]**
Before any training result depends on a rented CUDA pod, the same run of
`local-training train` (`L0-05`) is made on a pod and on the Mac and the
difference goes to the owner
([section 8.1](../../08-ml-architecture.md#81-models-and-evidence-limits),
[section 18](../../18-risks-and-unknowns.md)).

## Read first

- [How to execute R2–R8 cards](../README.md#how-to-execute)
- [ADR-0050](../../adr/0050-runpod-training-and-device-tests.md), consequences
  2 and 3, and [ADR-0090](../../adr/0090-decouple-from-basal-from-r2-onward.md)
- The "Rented GPUs for the project's runs" row of
  [section 18](../../18-risks-and-unknowns.md)
- A measurement page to copy the shape from:
  [M-2026-11-24](../../measurements/2026-11-24-decision-runtime-spike/index.md)

## Deliver

1. One small study manifest (L0-03) trained from the chosen dense starting
   model twice, with the same image commit and toolchain lock: on the
   project's Mac and on a pod through the runner (L0-04).
2. Side by side, for both runs: wall time, peak memory, GPU-hours and the
   price; the held-out loss reported by `train`; and the calibrated hide
   probabilities of both GGUFs on the same fixture prompts, served by
   `unpolar-inference`'s pinned `decisions` CLI (`macos-decision` on Mac,
   `ENG-R6-01` `linux-cuda` CLI on the pod), with the largest absolute
   difference and its distribution.
3. A measurement page in the product repository's
   `docs/architecture/measurements/` with the commands, versions, image
   digest and every number with its source.
4. The section 18 row takes the measured hours and prices in place of the
   web-search estimate.

## Verification and evidence

Both runs from the same manifest and commit, with their ledger facts. The
ML owner's acceptance or rejection of the difference is recorded on the
page.

## Stop conditions

Do not tune anything to make the runs agree. If the pinned open training
toolchain fails on CUDA at the pinned lock, stop and report; the Mac remains
the place to train (8.11 rule 4) while the owner decides.

## Acceptance

- Both runs finish, and the page records every number with its source.
- The owner's decision on the difference is recorded, and section 18 holds
  the measured cost.
