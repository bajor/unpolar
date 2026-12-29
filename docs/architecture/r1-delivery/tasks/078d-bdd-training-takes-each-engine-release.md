---
id: "078d-bdd"
trail: I
repository: github.com/bajor/unpolar-post-training
depends_on: ["078d"]
verifies: "078d"
status: Deferred
release: R6
---
# 078d-bdd. Gherkin scenarios for 078d: Take each engine release in the training repository

**Moved to R6 (formerly R3 in ADR-0081; renumbered by ADR-0084 and ADR-0089)** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md), superseding the 2026-12-06 R2 deferral of [ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): the project's open model tuning and the publication of its models ship in R6; this card does not run in R1, R2, R3, R4 or R5.

**[design choice]** Show with Gherkin scenarios that the merged task
[078d](078d-training-takes-each-engine-release.md) moves
`model-import.lock.json` to each newer MINOR release on its own and leaves a
MAJOR release for a maintainer, under the
[follow-up protocol](../bdd-follow-ups.md).

## Read first

- [Follow-up protocol](../bdd-follow-ups.md)
- [Task 078d](078d-training-takes-each-engine-release.md) and the sources its
  Read first lists

## Behavior scenarios

Every scenario carries `@task-078d`.

- **B1.** Given a new MINOR fixture release, when the pin-bump pipeline runs
  and MODEL-08, TOOL-01 and the build pass, then the lock change merges with
  no human step.
- **B2.** Given a new MAJOR fixture release, when the lock change builds,
  then the protected-path block holds it for a maintainer.
- **B3.** Given a release whose `decisions check` fails on the fixture
  models, when the lock change builds, then it is not merged and a finding
  names the check.

## Architecture scenarios

- **A1.** Given a bump commit, when its lock is read, then the tag, the
  contract `VERSION` and every tree hash match the release, so MODEL-08
  passes without a hand edit.
- **A2.** Given a lock diff that also touches `product.lock.json`, when the
  block step runs, then it holds the change (PIN-01).

## Seeded deviations

On disposable branches:

- Let the bump skip the tree hashes: A1 fails.
- Merge a MAJOR on its own: B2 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B3, A1, A2 and the deviations above.
