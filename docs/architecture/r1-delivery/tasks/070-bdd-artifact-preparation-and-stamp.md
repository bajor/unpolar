---
id: "070-bdd"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: []
verifies: "070"
status: Merged
merged_into: "070"
---
# 070-bdd. Behavioral spec for 070: Artifact preparation and the stamp

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `070` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `070`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that the
merged task [070](070-artifact-preparation-and-stamp.md) prepares an
artifact into the directory its caller names, and that a stamp mismatch in
any field yields `NeedsPreparation` without reading model bytes, under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 070](070-artifact-preparation-and-stamp.md) and the sources its Read
  first lists

## Behavior checks

Every behavioral check carries `@task-070`; B2 and B3 also carry `@REQ-MODEL-ATOMIC`.

- **B1.** Given a tiny fixture model in a read-only bundle directory and an App
  Group stamp directory the caller names, when `ModelPreparation` runs, then it
  verifies the digests, runs the self-check and writes only the tiny 5-field
  stamp into the App Group directory without copying weights (ADR-0064 decision 11).
- **B2.** Given five stamps, each differing from the caller's constants in
  exactly one bound field (`artifactDigest`, `ArtifactValidation` version,
  runtime binary digest, tokenizer digest or `n_ubatch`), when each is compared,
  then each yields `NeedsPreparation` (MODEL-03); changing `OS build` or `app
  build number` alone keeps the stamp `Usable` (ADR-0064 decision 11).
- **B3.** Given an artifact with no stamp, when it is compared, then it
  yields `NeedsPreparation` and is never usable.
- **B4.** Given a fixture artifact whose digest does not match, and one
  whose option code fails the self-check, when preparation runs on each,
  then it writes no stamp and reports the failure.
- **B5.** Given a stamp that matches every constant, when it is compared,
  then the artifact is usable.

## Architecture checks

- **A1.** Given a stamp and the caller's constants, when they are compared
  with the model files removed from the container, then the outcome equals
  the outcome with the files present, so no model bytes are read.
- **A2.** Given a container directory the caller names, when preparation
  runs, then it writes only inside that directory.

## Seeded deviations

On disposable branches:

- Leave `n_ubatch` out of the comparison: B2 fails.
- Treat a missing stamp as a match: B3 fails.
- Read the model file to check its digest during the comparison: A1 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1, A2 and the deviations above.
