---
id: "P17"
trail: P
repository: github.com/bajor/unpolar
depends_on: ["017c", "019"]
owner_gate: true
status: Planned
---
# P17. Deliver the iOS and macOS apps through independent GitHub Actions workflows

**[user requirement, 2026-11-18; amended by ADR-0070]** iOS and macOS have
independent GitHub Actions delivery workflows (`release-ios.yml` and
`release-macos.yml` calling reusable `release.yml`) with triggers, signing and
publishing. This task absorbs task 024 and the build-once part of task 063.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Release payload](../../24-github-actions-automation.md#241-workflows)
- [Queues and hardware](../../24-github-actions-automation.md#243-runners-and-hardware)
- [Release evidence](../../22-apple-verification.md#225-release-evidence-and-acceptance)
- [Store decision](../../adr/0026-app-store-device-restriction.md)

## Dependencies

- 017c: the self-hosted isolated GitHub Actions `release-signing` runner and signing route
  (transitively covering `017b`, `P16`, `P09`, `018`, `017a`).
- 019: the TypeScript workspace and extension `manifest.json` icon sources
  validated by `make release-validate`.
- Owner authorization for signing, App Store Connect records and TestFlight.
- Parallel branch: Group A (`001`) lives in `github.com/bajor/unpolar-architecture`
  and does not depend on this task, while `008` in `github.com/bajor/unpolar`
  depends on `P08` (and `012` on `P15`), so a missing signing route in `017c`
  blocks only this task, `063`,
  and `065` (`078a` and `079` depend on `017b`, not `017c` or `P17`).

## Deliver

1. Align delivery with the single manual/tagged release policy of section
   24.1 ([ADR-0064](../../adr/0064-architecture-review-hardening.md),
   [ADR-0070](../../adr/0070-github-hosting-and-github-actions-cicd.md)):
   independent iOS and macOS workflows (`.github/workflows/release-ios.yml` and
   `.github/workflows/release-macos.yml` calling reusable
   `.github/workflows/release.yml` with `unpolar_target: ios|macos`) trigger
   only on `workflow_dispatch` or a release tag from `main` — never
   automatically publishing to TestFlight on every `main` merge, and never
   running unmerged code. Both workflows implement and run
   `make check-device-caps` (`DEV-01`), while `063` wires `make check-conformance`
   (`DEC-01`) into the macOS workflow once `072a` pins `DecisionKit` (and
   `DEC-03` activates only in R2 per `ADR-0061`).
2. Build once per section 24.1: `make release-archive`, `tools/repo
   release-payload {seal,fetch,--manifest-only,--component}` backed by
   SHA-pinned `actions/upload-artifact`/`actions/download-artifact` and
   `manifest_sha256` job output (so downstream jobs fetch only their required
   component and verify its SHA-256 against `release-manifest.json` without
   copying 4x weights) / task P16 manifest seal, `make release-validate`
   (including `AppIcon`, `UILaunchScreen`, `ITSAppUsesNonExemptEncryption`,
   `LSApplicationCategoryType`, and `manifest.json` icons),
   `make release-upload`, and `make release-beta-publish` (behind protected
   GitHub Environment `release-approval` for task `065`, qualified via
   fixture/dry-run here; R1 concludes with external TestFlight beta rather than
   App Store submission per
   [ADR-0069](../../adr/0069-r1-testflight-beta-and-website-invitations.md)),
   verifying the sealed payload at the start of every later job. Verify the
   section 24.1 assumption (that the `device-lab` export differs from the App
   Store Connect / TestFlight export only in its signature; otherwise move
   TestFlight upload before `release-device-*`). Signing runs only on the
   isolated `release-signing` runner (`environment: release-signing`); PR
   runners hold no signing material.
3. Publish the sealed export strictly to an **internal TestFlight testing
   group** (`TESTFLIGHT_GROUP=internal`, avoiding External Beta App Review before
   `061a`/`062`/`062a`) with the task P16 notes. External TestFlight beta
   publication (`TESTFLIGHT_GROUP=external`) sits behind GitHub Environment
   `release-approval` and runs only in task 065 (with public App Store
   submission moved after R1).
4. First submission (from task 024 & section 33.12): before the first iOS
   upload, compare the archive's `UIRequiredDeviceCapabilities` (verify
   `iphone-performance-gaming-tier` admissibility on `floor-mobile` = iPad Air
   M3, section 33.12), deployment targets and arm64-only Mac build with
   `distribution`. A later update can relax a capability key but never add one.
5. Validate all release workflows with `actionlint` and `ruby -ryaml` and
   record their observed state.

## Verification and evidence

Trigger manual and release-tag runs from `main` for iOS, macOS and both, and
verify that ordinary `main` merges trigger neither delivery pipeline. Seed a
payload digest mismatch and a capability-key mismatch. Install the TestFlight
builds of the shells on the two required floor devices (`floor-mobile` — iPad
or iPhone, ADR-0065 — plus `floor-mac`).

## Stop conditions

Missing signing access, App Store Connect records or an unavailable required
floor device blocks this task. Do not change account permissions or raise the
device floor.

## Acceptance

- Ordinary `main` merges trigger neither delivery pipeline; manual or tagged
  invocations run only the requested platform pipeline(s).
- The digest mismatch fails the step that consumes the payload, and the key
  mismatch fails before upload.
- Both apps reach TestFlight from sealed payloads with manifest and notes, and
  install on the required floor devices (`floor-mobile` — iPad or iPhone,
  [ADR-0065](../../adr/0065-single-mobile-floor-device.md) — plus `floor-mac`);
  the floor iPad install proves the capability key admits it.
- No external TestFlight beta publication or App Store submission happens in this task.
