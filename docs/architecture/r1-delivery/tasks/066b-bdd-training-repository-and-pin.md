---
id: "066b-bdd"
trail: I
repository: github.com/bajor/unpolar-post-training
depends_on: ["066b"]
verifies: "066b"
status: Deferred
release: R6
---
# 066b-bdd. Gherkin scenarios for 066b: Training repository and its pin

**Moved to R6 (formerly R3 in ADR-0081; renumbered by ADR-0084 and ADR-0089)** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md), superseding the 2026-12-06 R2 deferral of [ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): the project's open model tuning and the publication of its models ship in R6; this card does not run in R1, R2, R3, R4 or R5.

**[user requirement, 2026-11-29 UTC]** Show with Gherkin scenarios that the
merged task [066b](066b-training-repository-and-pin.md) created a training
repository that runs the published checks only from its pinned contract tag,
refuses a stale or edited pin, and cannot package a release without a
passing report, under the [follow-up protocol](../bdd-follow-ups.md).

## Read first

- [Follow-up protocol](../bdd-follow-ups.md), especially
  [where scenarios live](../bdd-follow-ups.md#order-and-execution)
- [Task 066b](066b-training-repository-and-pin.md) and the sources its Read
  first lists

## Runner

This is the first follow-up in `github.com/bajor/unpolar-post-training`. Before writing
scenarios, qualify a maintained Gherkin runner for this repository the way
task P08 step 1 did: record its license and the maintainer's dependency
approval, and add `make check-scenarios`, with P08's failure rules and
BDD-01's `@task-` rule against the cards of the product commit
`product.lock.json` records, to this repository's hooks and build. Later
follow-ups in this repository reuse it.

## Behavior scenarios

Every scenario carries `@task-066b`; B2 and B3 also carry `@REQ-USER-MODELS`.

- **B1.** Given `model-import.lock.json` with a missing pin, a stale pin, an
  edited contract tree hash or a pin on an untagged revision, one per
  fixture, when the MODEL-08 check runs, then each fails naming the lock
  field.
- **B2.** Given a valid lock and the tiny fixture model, when
  `local-training check` runs, then it builds `decisions` from the pinned
  inference tag and reports the result of that tag's `decisions check`.
- **B3.** Given no passing `check` report, and separately a report made with
  another inference tag, when `local-training package` runs, then it writes
  no release and names the missing or mismatched report.
- **B4.** Given the command set this card delivers, when `local-training`
  lists its commands, then `derive`, `check` and `package` exist and
  `scrub`, `train` and `measure` do not.
- **B5.** Given a staged comment, a 1,001-line file and a model weight file,
  when the pre-commit hook runs, then CMT-01, SIZE-01 and HYG-01 refuse the
  commit naming each file.

## Architecture scenarios

- **A1.** Given a fixture inference tag whose `decisions check` refuses a
  manifest the previous tag admitted, when `local-training check` runs on
  that manifest under a lock that pins the new tag, then it reports the
  refusal, because no copy of a published check exists here.
- **A2.** Given the repository's manifests and locks, when its dependencies
  are listed, then the inference repository appears only as the tag in
  `model-import.lock.json` and the product only as the commit in
  `product.lock.json`
  ([ADR-0036](../../adr/0036-separate-training-repository.md)).
- **A3.** Given a change to `model-import.lock.json` or `product.lock.json`,
  when this repository's protected-path policy runs on it, then the build
  waits for a maintainer
  ([section 20.7](../../20-enforcement.md#207-the-training-repository)).
- **A4.** Given the repository root, when OSS-01 and LIC-01 run over it,
  then `LICENSE` is Apache-2.0 and the register they read is this
  repository's own `licenses.yaml` (REQ-OPEN-SOURCE).

## Seeded deviations

On disposable branches:

- Accept a lock on an untagged revision: B1 fails.
- Let `package` write a release without a passing report: B3 fails.
- Copy the previous tag's refusal rules into this repository: A1 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1 to A4 and the deviations above, and the runner's qualification is
recorded with its license and approval.
