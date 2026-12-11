---
id: "078b-bdd"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: []
verifies: "078b"
status: Merged
merged_into: "078b"
---
# 078b-bdd. Behavioral spec for 078b: A release from every green main

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `078b` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16) and [ADR-0067](../../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md). Implement the `B*`/`A*` behavioral tests directly inside card `078b`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-12-04 UTC]** Verify with behavioral tests that
[078b](078b-release-from-every-green-main.md) tags a DecisionKit release from
each green merge that changes a shipped path, verifies the already-committed
`https://` `.binaryTarget` XCFramework URLs/checksums on
`github.com/bajor/unpolar-inference` without mutating `Package.swift`
post-tag (`ADR-0067`), raises MAJOR when the contract rises, and never releases
without device entries, under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 078b](078b-release-from-every-green-main.md) and the sources its Read
  first lists

## Behavior checks

Every behavioral check carries `@task-078b`.

- **B1.** Given a merge that keeps `contract/VERSION` and changes
  `Sources/**`, when the release step runs with every gate passing, then it
  tags the next MINOR.
- **B2.** Given a merge that raises `contract/VERSION`, when the release step
  runs, then it tags the next MAJOR.
- **B3.** Given a merge that changes only `docs/`, when the release step
  runs, then it makes no tag.
- **B4.** Given a merged tree with no passing `PERF-11` entry from
  `floor-mobile` (iPad Air M3, [ADR-0065](../../adr/0065-single-mobile-floor-device.md)),
  when the release step runs, then it makes no tag and `REL-02` names the
  device.
- **B5.** Given a release tag, when `decisions release-info` runs twice, then
  both outputs are identical and name the tag, the source commit, the
  contract `VERSION`, the binary digests, the history entry and the chart
  index.

## Architecture checks

- **A1.** Given the release step, when its configuration is read, then it
  names no consuming repository or pipeline
  ([ADR-0052](../../adr/0052-engine-releases-flow-into-the-app.md)).
- **A2.** Given any release tag, when Swift Package Manager resolves the
  package at it, then it accepts the tag as a version.

## Seeded deviations

On disposable branches:

- Tag a MINOR for a contract raise: B2 fails.
- Reuse the previous tag's history entry for a changed tree: B4 fails.
- Move an existing tag: REL-02 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1, A2 and the deviations above.
