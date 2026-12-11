---
id: "065-bdd"
trail: H
repository: github.com/bajor/unpolar
depends_on: []
verifies: "065"
status: Merged
merged_into: "065"
---
# 065-bdd. Behavioral spec for 065: Authorized R1 TestFlight beta release and website invitations

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `065` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `065`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC; updated 2026-12-10 UTC by [ADR-0069](../../adr/0069-r1-testflight-beta-and-website-invitations.md)]**
Verify with behavioral tests that the build the merged task
[065](065-authorized-release.md) published to TestFlight external beta is the
verified payload of task 064, installs and works from the TestFlight beta
invitation on every floor device, publishes active form-free TestFlight
invitation links on the live website (`github.com/bajor/unpolar-website`), and that a
pending, rejected or blocked outcome is never recorded as a release, under the
[inline test protocol](../bdd-follow-ups.md). The owner's recorded release
authorization, passed Beta App Review, and active TestFlight external beta
record are preconditions; no public App Store submission occurs in R1. This card
ends the R1 backlog ([order](../bdd-follow-ups.md#order-and-execution)).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 065](065-authorized-release.md) and the sources its Read first lists
- [Release evidence](../../22-apple-verification.md#225-release-evidence-and-acceptance)

## Behavior checks

Every behavioral check carries `@task-065`; B2 also carries `@REQ-FREE`, B3
`@REQ-DEVICE-FLOOR`, and B6 `@REQ-NO-COLLECTION`. B1 to B3, B6 and A1 need the
release itself, so they carry `@release` ([runs](../bdd-follow-ups.md#runs)).

- **B1.** Given the published TestFlight external beta build, when it is
  installed via TestFlight from the external testing group / invitation on the
  two required floor devices (`floor-mobile` — iPad or iPhone, ADR-0065 — plus
  `floor-mac`), then its version, build and digests match task 064's candidate
  (`@device`, `@release`).
- **B2.** Given that released TestFlight install on each required floor device,
  when the R1 core journeys run with no purchase and no unpolar account, then
  they reach the results task 064 recorded with the bundled prebuilt defaults
  active (never shipping an un-qualified no-model iOS build per ADR-0064
  decision 15; `@device`, `@release`).
- **B3.** Given the sealed archive of task 063's payload, when DEV-01's
  release verification runs on it, then its `UIRequiredDeviceCapabilities`
  keys and deployment targets equal `distribution` in `perf/budgets.yaml`,
  and its macOS executables are arm64-only (DEV-01, `@release`).
- **B4.** Given an upload that is started, queued for Beta App Review, awaiting
  approval, or lacking an enabled public TestFlight invitation link, when the
  release record is checked, then it reports the release pending with its next
  owner action, never as published.
- **B5.** Given a Beta App Review rejection, requested changes or a changed
  payload, when the release record is checked, then it reports the release
  incomplete and names verification as the next step.
- **B6.** Given the published project website (`https://bajor.github.io/unpolar-website/`
  — EN `/` and `/beta/` plus PL `/pl/` and `/pl/beta/`), when scanned, then
  active `https://testflight.apple.com/join/...` invitation links match the
  release manifest with zero `<form>`, zero `<script>`, and passing `WEB-01` /
  `verify-website-sync` (`@release`).

## Architecture checks

- **A1.** Given the release record, when the binary identifiers and digests
  it names are compared with the sealed manifest of task 063's payload, then
  they are equal (`@release`).
- **A2.** Given the release record, when it is scanned, then it holds no
  credential, signing identity, review access detail or device identifier.

## Seeded deviations

On disposable branches:

- Compare the install with a candidate record of another digest: B1 fails.
- Record a queued Beta App Review as published: B4 fails.
- Point the website beta invitation at a `<form>` or non-TestFlight URL: B6 fails.
- Put a signing identity in the release record: A2 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B6, A1, A2 and the deviations above. The handoff cites P17-bdd A3 and 063-bdd
A1, which read the owner block and the single TestFlight beta upload/publish
route from the pipeline files (confirming no App Store submission in R1). It
records once the external beta run through task P17's pipeline, the passed Beta
App Review and active TestFlight invitation links, the verified live website
pages (`/beta/` and `/pl/beta/`), device requirements against `distribution`,
and privacy claims and metadata against task 062/062a's reconciled
declarations, because a plain scenario reads neither the hosted build,
TestFlight, nor GitHub Pages.
