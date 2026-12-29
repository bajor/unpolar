---
id: "078d"
trail: I
repository: github.com/bajor/unpolar-post-training
depends_on: ["066b-bdd", "078b", "BYOM-01"]
status: Deferred
release: R6
---
# 078d. Take each engine release in `unpolar-post-training` (R6)

**Moved to R6 (formerly R3 in ADR-0081; renumbered by ADR-0084 and ADR-0089)** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md), superseding the 2026-12-06 R2 deferral of [ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): the project's open model tuning and the publication of its models ship in R6; this card does not run in R1, R2, R3, R4 or R5.

**[design choice]** The training repository checks models with the newest
engine the app can take, under the same rule as the app
([ADR-0052](../../adr/0052-engine-releases-flow-into-the-app.md) decision 5).

## Read first

- [Agent protocol](../agent-protocol.md)
- [ADR-0052](../../adr/0052-engine-releases-flow-into-the-app.md) and [ADR-0036](../../adr/0036-separate-training-repository.md)
- [Task 066b](066b-training-repository-and-pin.md), which added `model-import.lock.json`
- [Task 078c](078c-take-each-engine-release.md), the same pipeline in the product
- [The training repository's gates](../../20-enforcement.md#207-the-training-repository)

## Deliver

1. Add a pin-bump pipeline to this repository, run every hour and by hand,
   that moves `model-import.lock.json` to the newest DecisionKit release on
   the branch `bump/decisionkit`: the tag, the contract `VERSION` and the
   tree hash per contract path, one commit per release.
2. Apply PIN-01 here: its protected-path block stays out only when the diff
   touches only the lock, the tag is a release on the inference `main` and
   newer than the locked one, and the contract `VERSION` is unchanged.
3. When MODEL-08, TOOL-01 and this repository's build pass, merge with
   `entire trail merge` after `--dry-run --json`; otherwise post a finding
   and leave the change open.

## Verification and evidence

With fixture releases: a MINOR release merges after the build passes; a MAJOR
release stays blocked for a maintainer; a release whose `decisions check`
fails on the fixture models stays open with a finding. Validate the pipeline
YAML with `validate_pipeline`.

## Stop conditions

Never pass `--force`, never edit the lock by hand to pass a check, and never
let a `package` run use a report from another tag (MODEL-08).

## Acceptance

The training repository's lock follows each MINOR release of DecisionKit with
no human step, and a MAJOR release waits for a maintainer.
