---
id: "P17-bdd"
trail: P
repository: github.com/bajor/unpolar
depends_on: []
verifies: "P17"
status: Merged
merged_into: "P17"
---
# P17-bdd. Behavioral spec for P17: iOS and macOS delivery pipelines

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `P17` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `P17`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that the
merged task [P17](P17-ios-and-macos-delivery.md) delivers each app from one
sealed payload that every later step verifies, signs only on the release
queue, and refuses an archive whose device settings differ from
`distribution`, under the [inline test protocol](../bdd-follow-ups.md). This
card also covers redirect card 024, the first-submission device eligibility
that P17 absorbed. The scenarios run the pipelines' commands on fixtures
and read the pipeline files; installing the TestFlight builds is a
`@device` scenario under the owner's authorization, and the hosted runs
and uploads stay recorded evidence of task P17
([inline test rules](../bdd-follow-ups.md#inline-test-rules)).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task P17](P17-ios-and-macos-delivery.md) and the sources its Read first
  lists

## Behavior checks

Every behavioral check carries `@task-P17`; B2 and B3 also carry
`@REQ-DEVICE-FLOOR`.

- **B1.** Given a sealed fixture payload whose digest differs from its
  seal, when the payload verification that starts each later step runs,
  then it fails before the step uses the payload.
- **B2.** Given a fixture archive whose `UIRequiredDeviceCapabilities` adds
  a key that `distribution` lacks, and one whose deployment target or Mac
  architecture differs, when the first-submission comparison runs, then
  each fails before upload (DEV-01).
- **B3.** Given a later update that relaxes a capability key, and one that
  adds a key, when the comparison runs, then the first passes and the
  second fails.
- **B4.** Given an unchanged sealed payload, when it is verified twice, then
  both verifications pass and name the same digest.
- **B5.** Given the owner's recorded TestFlight authorization and the
  TestFlight builds of both apps, when they are installed on the required floor
  devices (`floor-mobile` — iPad or iPhone, ADR-0065 — plus `floor-mac`), then
  each installs and launches, and the floor iPad install shows the capability
  key admits it (`@device`, `@release`).
- **B6.** Given an ordinary merge to `main`, when delivery pipeline triggers
  are evaluated, then **neither** `unpolar-ios-delivery` nor
  `unpolar-macos-delivery` triggers automatically (ADR-0064 decision 16);
  manual invocation or a platform release tag from `main` triggers only the
  requested platform pipeline(s), and no trigger fires for an unmerged branch.

## Architecture checks

- **A1.** Given `unpolar-ios-delivery` and `unpolar-macos-delivery`, when
  their steps are read, then signing runs only on the release queue, and no
  step of the PR pipeline references signing material.
- **A2.** Given both pipelines, when their steps are read, then the archive
  is built once, the manifest and the notes come from task P16's commands,
  and every step after the seal starts with the payload verification of B1.
- **A3.** Given both pipelines, when the beta publication step is read,
  then it sits behind an owner block step, invokes `make release-beta-publish`
  (`CHANNEL=testflight TESTFLIGHT_GROUP=external`, qualified via fixture/dry-run
  against a sealed payload per [ADR-0069](../../adr/0069-r1-testflight-beta-and-website-invitations.md)),
  and no other step publishes an external beta or submits to the App Store.

## Seeded deviations

On disposable branches:

- Let the payload verification accept a digest mismatch: B1 fails.
- Allow an update to add a capability key: B3 fails.
- Move the beta publication step out from behind the owner block: A3 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B6, A1 to A3 and the deviations above.
