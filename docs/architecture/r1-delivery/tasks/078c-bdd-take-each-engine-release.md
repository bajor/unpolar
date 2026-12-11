---
id: "078c-bdd"
trail: I
repository: github.com/bajor/unpolar
depends_on: []
verifies: "078c"
status: Merged
merged_into: "078c"
---
# 078c-bdd. Behavioral spec for 078c: Take each engine release in the app

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `078c` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `078c`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-12-04 UTC]** Verify with behavioral tests that the
merged task [078c](078c-take-each-engine-release.md) moves the app's
DecisionKit pin to each newer release, merges a MINOR release only when every
gate passes on the floor devices, and leaves a MAJOR or failing release
unmerged, under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 078c](078c-take-each-engine-release.md) and the sources its Read first
  lists

## Behavior checks

Every behavioral check carries `@task-078c`.

- **B1.** Given a new MINOR fixture release, when `unpolar-pin-bump` runs and
  every gate passes on the floor devices, then the change merges with no
  human step (`@device`).
- **B2.** Given a new MAJOR fixture release, when the bump change builds, then
  the protected-path block holds it for a maintainer.
- **B3.** Given a MINOR fixture release whose engine breaks PERF-01 on
  `floor-mobile` (ADR-0065), when the bump change builds, then it is not merged
  and a finding names PERF-01 (`@device`).
- **B4.** Given no release newer than the pin, when `unpolar-pin-bump` runs,
  then it makes no commit and no change.
- **B5.** Given an open bump change and a newer release, when
  `unpolar-pin-bump` runs, then it adds one commit to the same branch.

## Architecture checks

- **A1.** Given a bump diff that also touches a file other than the
  DecisionKit requirement and its resolved entry, when `policy-gate` runs,
  then the block returns (PIN-01).
- **A2.** Given a tag that is older than the pin, not on the inference
  `main`, or missing/mismatched on the public HTTPS mirror
  `github.com/bajor/unpolar-inference`, when `check-pins --bump` runs,
  then it fails.
- **A3.** Given a change to the `@unpolar/sites` pin in `package.json` /
  `pnpm-lock.yaml` or `modules.yaml` `sites`, when it changes, then
  `policy-gate` holds it for a maintainer (`POL-01`, `ADR-0052`, `ADR-0068`).

## Seeded deviations

On disposable branches:

- Let `check-pins --bump` ignore `contract/VERSION`: B2 fails.
- Merge a bump whose build is red: B3 fails.
- Add a feature file to a bump commit: A1 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1 to A3 and the deviations above.
