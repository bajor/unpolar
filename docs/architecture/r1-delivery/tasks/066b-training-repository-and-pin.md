---
id: "066b"
trail: I
repository: github.com/bajor/unpolar-training
depends_on: ["066a-bdd", "BYOM-01"]
status: Deferred
tier: Free
release: R2
---
# 066b. Create the training repository pinned to the contract

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R2, which ships after R1 and before the owner's talk in June 2027 ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and does not run in R1.

**[design choice]** The framework is a separate repository that runs the published checks from a pinned tag, and never its own copy of them.

## Read first

- [Agent protocol](../agent-protocol.md)
- [ADR-0036](../../adr/0036-separate-training-repository.md), [ADR-0037](../../adr/0037-inference-repository.md) and [the repository set](../../05-monorepo.md#51-repository-set)
- [The open-source training framework](../../08-ml-architecture.md#811-open-source-training-framework)
- [The training repository's gates](../../20-enforcement.md#207-the-training-repository)
- Its agent template, `agents/unpolar-training/AGENTS.md` in the architecture
  repository, which becomes that repository's root `AGENTS.md`

## Deliver

1. Create `github.com/bajor/unpolar-training` with Apache-2.0, its `AGENTS.md` and
   `CLAUDE.md`, the `local-training` Python package skeleton, its own
   `licenses.yaml`, hooks, `Makefile` and GitHub Actions workflow with the linux and
   macOS queues, and its pinned generic skills with their lock.
2. Add `model-import.lock.json` with the inference tag, the contract `VERSION`
   and a tree hash per contract path, and `product.lock.json` with the product
   commit whose REQ table its tests are checked against. Add the MODEL-08 check
   that fails a missing, stale or edited pin, a lock on an untagged revision,
   and a `package` run whose report comes from another tag.
3. Implement `derive`, `check` and `package` for the R1 iOS default only:
   `check` builds `decisions` from the pinned inference tag and runs
   `decisions check`, and `package` refuses a release without its passing
   report. Leave `scrub`, `cluster`, `train` and `measure` to R2.

## Verification and evidence

MODEL-08's training-side fixtures, each with the seeded failure recorded; TOOL-01 on the guide's example with a tiny fixture model; the repository's own FMT-01, LINT-01, TYPE-01, TEST-01, CMT-01, SIZE-01, HYG-01, SKL-01, LIC-01 and OSS-01 runs. State explicitly that no model weights enter git (HYG-01).

## Stop conditions

This task needs the owner's explicit authorization to create a repository, like task P01. Do not reimplement a check that the contract publishes, do not widen the contract locally, and do not add R2 commands or a dependency from the product repository back to this one.

## Acceptance

The repository exists, its lock names a tagged contract version, `check` runs the inference repository's own checks from that tag, and `package` cannot write a release without them.
