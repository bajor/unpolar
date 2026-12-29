---
id: "L0-04"
trail: L0
repository: github.com/bajor/unpolar-post-training
depends_on: ["L0-01", "ENG-R6-01"]
status: Deferred
release: R6
---
# L0-04. Run the framework on a RunPod pod

**Moved to R6, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): the project's open model tuning and the publication of its models ship in R6; this card does not run in R1, R2, R3, R4 or R5.

**[design choice]** The runner moves files and runs the public commands or
the study's evaluation on a rented GPU, and nothing else. It gives the pod
no credential and always terminates it ([ADR-0050](../../adr/0050-runpod-training-and-device-tests.md),
RUN-01).

## Read first

- [How to execute R2–R8 cards](../README.md#how-to-execute)
- [ADR-0050](../../adr/0050-runpod-training-and-device-tests.md)
- RUN-01, DATA-01 and TOOL-01 in the
  [gate catalog](../../20-enforcement.md#203-gate-catalog), and
  [the training repository](../../20-enforcement.md#207-the-training-repository)
- [RunPod's storage types](https://docs.runpod.io/pods/storage/types) and
  its current API and CLI documentation, read before use; installed help wins
  over examples

## Deliver

1. The pod image: the training repository at one commit with the pinned
   open-source (`LIC-01`-approved permissive OSI) LoRA/GGUF training
   toolchain, `unpolar-inference`'s `ENG-R6-01` `linux-cuda` `decisions` CLI,
   and the CUDA libraries it needs (zero mandatory `basal` engine dependency
   per [ADR-0090](../../adr/0090-decouple-from-basal-from-r2-onward.md)),
   pushed to a registry the owner chooses. The protected
   `ops/runpod/image.lock.json` lists each allowed image by digest, and the
   runner reads it from the repository's `main`, never from the working tree,
   so only a reviewed change can add an image.
2. `ops/runpod run <manifest>`. Before any pod starts it validates the
   manifest: inputs with digests, a listed image digest, GPU type, cloud
   type, GPU-hour budget, the output store, and one public `local-training`
   command or `ops/study evaluate`; and it checks that the compute provider
   and the output store are processors the record bound to the corpus lists
   (L0-01). It then starts the pod, uploads only the named inputs, runs the
   command, pulls the outputs and checks their digests, and terminates the
   pod in every outcome: success, failure, timeout, spent budget or
   interrupt. Stopping is not enough, because a stopped pod keeps its volume
   disk and is billed for it.
3. The pod environment comes from an allowlist, so no credential reaches the
   pod. The RunPod API key stays on the Mac in the Keychain, never in a file
   of the repository.
4. RUN-01's pod cases against a fake RunPod API: inputs, processors, budget,
   image, command, environment and termination. An import-graph test fails
   when a `local-training` module imports `ops`, or when `ops` imports
   numpy, scipy, pandas, torch or scikit-learn. The ledger, evaluation,
   comparison and publication cases come with L0-07, L0-08, L1-03, L1-05
   and L2.
5. For each run, in every outcome, the facts the ledger row needs (L0-08):
   the outcome (finished, failed, timed out, budget spent, pod lost or
   interrupted), pod ID, GPU type, cloud type, start and termination times,
   the hourly price the API reports and the GPU-hours.

## Verification and evidence

The fake-API tests with each seeded case. One real smoke run, within a
budget the owner approves, that runs `local-training derive` on the tiny
fixture model and shows the pod terminated afterwards.

## Stop conditions

Never create or change the RunPod account, its keys, billing or spending
limits; ask the owner. Never add a training step to `ops`, and never
implement a measurement statistic, bound, verdict or label there; `ops`
only counts and tabulates the framework's results.

## Acceptance

- Every pod case of RUN-01 fails as its row states, against the fake API.
- The smoke run's pod is terminated, and its facts are recorded.
