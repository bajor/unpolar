---
id: "066-bdd"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: []
verifies: "066"
status: Merged
merged_into: "066"
---
# 066-bdd. Behavioral spec for 066: Model artifact contract

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `066` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `066`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that the
merged task [066](066-model-artifact-contract.md) refuses every bad artifact
with its own typed reason before any weights load, and admits a manifest
that meets the contract, under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 066](066-model-artifact-contract.md) and the sources its Read first
  lists

## Behavior checks

Every behavioral check carries `@task-066`; B1, B2 and B5 also carry
`@REQ-MODEL-CHOICE` and `@REQ-MODEL-ATOMIC`, B3 `@REQ-RUNTIME-PROMPTS` and B4
`@REQ-BASAL-MODELS`.

- **B1.** Given a fixture manifest whose artifact bytes are one byte over its
  profile's cap, when `ArtifactValidation` runs through `ModelAdmission`,
  then it refuses with the over-cap reason (MODEL-01).
- **B2.** Given four fixture manifests, with a wrong profile, a missing or
  contradicting contract field, an option code that is not a single token
  and a calibration file of another format, when each is validated, then
  each is refused with its own typed reason.
- **B3.** Given manifests that declare a category head, a baked question list
  or prompt text of their own, when each is validated, then each is refused
  with its reason.
- **B4.** Given a manifest whose `runtime` DecisionKit does not contain, and
  one whose lineage does not end at a base in the basal register, when each
  is validated, then each is refused with its reason.
- **B5.** Given a manifest that meets every rule, when it is validated, then
  it is admitted; given DEC-02's manifest cases, then each gets the outcome
  its case states.
- **B6 (`MODEL-04`, `@REQ-ONE-TRAINING`).** Given an `ios-decision` manifest
  with `derivation: trim` or `student` missing `derived_from`, recipe digest, or
  derivation record digest, carrying a `training_dataset_sha256`, or naming an
  architecture different from its registered parent base, when
  `ArtifactValidation` runs, then each is refused with its typed `MODEL-04`
  reason.

## Architecture checks

- **A1.** Given only a manifest and its files' digests, with no model file
  present, when it is validated, then validation completes with the same
  outcome as with the files present, so no weights are read.
- **A2.** Given the package manifest, when the dependencies of
  `ModelAdmission` are listed, then `BasalRuntime` is not among them, so
  validation needs no runtime.
- **A3.** Given the commit under test, when PURE-01 runs, then
  `DecisionContract` and `ModelAdmission` import no clock, IO or platform
  framework.

## Seeded deviations

On disposable branches:

- Admit a manifest one byte over its cap: B1 fails.
- Return one shared reason for a wrong profile and a missing field: B2 fails.
- Admit an `ios-decision` derived manifest carrying `training_dataset_sha256` or missing `derived_from`: B6 fails.
- Make `ModelAdmission` depend on `BasalRuntime`: A2 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B6, A1 to A3 and the deviations above.
