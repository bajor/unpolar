---
id: "066b"
trail: I
repository: github.com/bajor/unpolar-post-training
depends_on: ["066a", "BYOM-01", "BYOM-05"]
status: Deferred
release: R6
---
# 066b. Extend `unpolar-post-training` with `local-training` skeleton and R6 contract pins (R6)

**Moved to R6 (formerly R3 in ADR-0081; renumbered by ADR-0084 and ADR-0089)** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md), superseding the 2026-12-06 R2 deferral of [ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): the project's open model tuning and the publication of its models ship in R6; this card does not run in R1, R2, R3, R4 or R5. **Note ([ADR-0077](../../adr/0077-r1-post-training-repo-bf16-q4-quantization-and-hf-publication.md), 2026-12-19 UTC):** late-R1 card [071c](071c-post-training-repository-and-runpod-runner.md) creates the canonical repository `github.com/bajor/unpolar-post-training` (formerly `unpolar-training`) for weight-preserving R1 post-training (BF16 vocab trim, single-step quantization on RunPod, and Hugging Face publication); in R6 this card extends that existing repository with the `local-training` fine-tuning skeleton and its pins (`product.lock.json`), and the L0 and L1 cards add `scrub`, `train` and `measure`.

**[design choice]** The framework is a separate repository that runs the published checks from a pinned tag, and never its own copy of them.

## Read first

- [Agent protocol](../agent-protocol.md)
- [ADR-0036](../../adr/0036-separate-training-repository.md), [ADR-0037](../../adr/0037-inference-repository.md) and [the repository set](../../05-monorepo.md#51-repository-set)
- [The open-source training framework](../../08-ml-architecture.md#811-open-source-training-framework)
- [The training repository's gates](../../20-enforcement.md#207-the-training-repository)
- Its agent template, [agents/unpolar-post-training/AGENTS.md](../../../agents/unpolar-post-training/AGENTS.md)
  and the R6 training invariants in [agents/unpolar-training/AGENTS.md](../../../agents/unpolar-training/AGENTS.md)

## Deliver

1. Extend the existing `github.com/bajor/unpolar-post-training` repository
   (created in late R1 by card
   [071c](071c-post-training-repository-and-runpod-runner.md) per
   [ADR-0077](../../adr/0077-r1-post-training-repo-bf16-q4-quantization-and-hf-publication.md)
   with Apache-2.0, `AGENTS.md`, `CLAUDE.md`, `licenses.yaml`, hooks,
   `Makefile`, GitHub Actions CI, and `skills.lock.json`) with the
   `local-training` Python package skeleton and Linux/macOS fine-tuning CI
   queues.
2. Add `model-import.lock.json` with the inference tag, the contract `VERSION`
   and a tree hash per contract path, and `product.lock.json` with the product
   commit whose REQ table its tests are checked against. Add the MODEL-08 check
   that fails a missing, stale or edited pin, a lock on an untagged revision,
   and a `package` run whose report comes from another tag.
3. Implement `derive`, `check` and `package` for R6 derived iOS models:
   `check` builds `decisions` from the pinned inference tag and runs
   `decisions check`, and `package` refuses a release without its passing
   report. Leave `scrub`, `train` and `measure` to the L0 and L1 cards.

## Verification and evidence

MODEL-08's training-side fixtures, each with the seeded failure recorded; TOOL-01 on the guide's example with a tiny fixture model; the repository's own FMT-01, LINT-01, TYPE-01, TEST-01, CMT-01, SIZE-01, HYG-01, SKL-01, LIC-01 and OSS-01 runs. State explicitly that no model weights enter git (HYG-01).

## Stop conditions

Do not reimplement a check that the contract publishes, do not widen the contract locally, and do not add the L0 and L1 commands or a dependency from the product repository back to this one (the repository itself already exists from late-R1 card `071c`).

## Acceptance

The repository exists, its lock names a tagged contract version, `check` runs the inference repository's own checks from that tag, and `package` cannot write a release without them.
