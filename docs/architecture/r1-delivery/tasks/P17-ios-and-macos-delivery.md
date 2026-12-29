---
id: "P17"
trail: P
repository: github.com/bajor/unpolar
depends_on: ["017a", "P16", "019"]
owner_gate: true
status: Planned
---
# P17. Deliver the iOS and macOS apps through independent local-signed release pipelines

**[user requirement, 2026-11-18; amended by ADR-0070 and ADR-0092]** iOS and
macOS have independent delivery pipelines (local owner signing, local device
verification skill, and GitHub-hosted preflight/manifest validation in
`release-ios.yml` / `release-macos.yml` calling reusable `release.yml`, with
zero self-hosted GitHub Actions runners per
[ADR-0092](../../adr/0092-local-only-device-testing-and-withdraw-self-hosted-runners.md)).
This task absorbs task 024 and the build-once part of task 063.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Release payload](../../24-github-actions-automation.md#241-workflows)
- [Queues and hardware](../../24-github-actions-automation.md#243-runners-and-hardware)
- [Release evidence](../../22-apple-verification.md#225-release-evidence-and-acceptance)
- [Store decision](../../adr/0026-app-store-device-restriction.md)

## Dependencies

- `017a` + `P16`: verified local physical floor devices (`floor-mobile`,
  `floor-mac`), local signing access in the owner's macOS Keychain, and release
  manifest/notes generators (self-hosted `017b`/`017c` withdrawn by
  [ADR-0092](../../adr/0092-local-only-device-testing-and-withdraw-self-hosted-runners.md)).
- `019`: the TypeScript workspace and extension `manifest.json` icon sources
  validated by `make release-validate`.
- Owner authorization for signing, App Store Connect records and TestFlight.
- Parallel branch: Group A (`001`) lives in `github.com/bajor/unpolar-architecture`
  and does not depend on this task, while `008` in `github.com/bajor/unpolar`
  depends on `P08` (and `012` on `P15`), so missing App Store Connect signing
  records block only this task, `063`, and `065`.

## Deliver

1. Align delivery with the single manual/tagged release policy of section
   24.1 ([ADR-0064](../../adr/0064-architecture-review-hardening.md),
   [ADR-0070](../../adr/0070-github-hosting-and-github-actions-cicd.md),
   [ADR-0092](../../adr/0092-local-only-device-testing-and-withdraw-self-hosted-runners.md)):
   independent iOS and macOS GitHub-hosted preflight workflows
   (`.github/workflows/release-ios.yml` and `.github/workflows/release-macos.yml`
   calling reusable `.github/workflows/release.yml` on `ubuntu-latest` /
   `macos-26` with `unpolar_target: ios|macos` and zero `self-hosted` runners)
   trigger only on `workflow_dispatch` or a release tag from `main` — never
   automatically publishing to TestFlight on every `main` merge, and never
   running unmerged code. Both workflows run `make check-device-caps`
   (`DEV-01`) and verify committed release manifest/device-evidence digests,
   while `063` wires `make check-conformance` (`DEC-01`) into local macOS
   release verification once `072a` pins `DecisionKit`.
2. Build once locally on the owner's Mac per section 24.1 and ADR-0092:
   provide deterministic local commands (`make release-archive`,
   `tools/repo release-payload {seal,fetch,--manifest-only,--component}`,
   task P16 manifest seal, `make release-validate` including `AppIcon`,
   `UILaunchScreen`, `ITSAppUsesNonExemptEncryption`,
   `LSApplicationCategoryType`, and `manifest.json` icons,
   `make release-device-verify` under `tools/device-lock`,
   `make release-upload`, and `make release-beta-publish`) paired with a
   protected project-local verification skill
   (`.agents/skills/release-local/SKILL.md` registered in `skills.lock.json`
   and `tools/repo/protected-paths.yaml` under `verification_skills`),
   verifying the sealed payload digest at the start of every step. Signing keys
   remain strictly in the owner's local macOS Keychain; GitHub-hosted runners
   hold zero signing material. Verify the section 24.1 assumption (that the
   local device export differs from the App Store Connect / TestFlight export
   only in its signature; otherwise move TestFlight internal upload before
   local physical device verification).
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
