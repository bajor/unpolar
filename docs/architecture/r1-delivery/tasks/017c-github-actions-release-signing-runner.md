---
id: "017c"
trail: P
repository: github.com/bajor/unpolar
depends_on: ["017b", "P16"]
owner_gate: true
status: Withdrawn
withdrawn_by: "ADR-0092"
---
# 017c. Provision isolated GitHub Actions `release-signing` runner [Withdrawn]

**[Withdrawn, 2026-12-27 UTC, [ADR-0092](../../adr/0092-local-only-device-testing-and-withdraw-self-hosted-runners.md)]**
Withdrawn by owner decision alongside `017b`: signing keys and release builds
stay 100% local on the owner's Mac (`P17` / `063` local release scripts and
verification skill) with zero self-hosted GitHub Actions runners. `P17` rewired
directly to `017a` + `P16` + `019`.

---

**[design choice, [ADR-0067](../../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md), [ADR-0070](../../adr/0070-github-hosting-and-github-actions-cicd.md)]**
Keep release signing credentials on an isolated self-hosted GitHub Actions
`release-signing` Mac separate from PR runners (`ubuntu-latest`, `macos-26`)
and `device-lab` (`017b`) runners, gated strictly by protected GitHub
Environment `release-signing` (deployment branches: `main` and release tags
only). Splitting `017c` from `017b` ensures a pending signing host or App Store
credential enrollment gates only release delivery (`P17`, `063`) rather than
blocking inference, filter, or UI development (`078a`–`079`).

## Read first

- [Agent protocol](../agent-protocol.md)
- [Task 017b](017b-github-actions-device-lab-runners.md)
- [Task P16](P16-release-manifest-and-notes.md)
- [Runners and hardware](../../24-github-actions-automation.md#243-runners-and-hardware)

## Deliver

1. Verify the owner-supplied isolated self-hosted GitHub Actions Mac with
   labels `[self-hosted, macOS, ARM64, release-signing]` and protected GitHub
   Environment `release-signing` (deployment branches `main` and release tags
   only), with App Store Connect / `Apple Distribution` (supporting TestFlight
   external beta delivery per [ADR-0069](../../adr/0069-r1-testflight-beta-and-website-invitations.md)
   and future App Store exports) **and** `Apple Development` signing access plus
   provisioning profiles carrying the `floor-mobile` and `floor-mac` UDIDs
   (required for `device-lab` exports and `xcodebuild build-for-testing`
   `.xctestproducts` in `release.example.yml`), confirming no PR or `device-lab`
   workflows can run on it.
2. Run a non-publishing signing-readiness canary on a sealed empty/fixture
   payload (dry-run `xcodebuild -exportArchive` for both App Store Connect /
   TestFlight and `device-lab` exports plus `build-for-testing` codesign access,
   verifying zero secret or identity leakage in GitHub Actions logs).
3. Validate a minimal `release-signing` canary workflow YAML with `actionlint`
   and `ruby -ryaml` confirming `runs-on: [self-hosted, macOS, ARM64, release-signing]`
   and `environment: release-signing` routing before `P17` creates and validates
   the full `release-ios.yml`, `release-macos.yml`, and `release.yml` workflows.

## Inline behavioral tests (`@task-017c`, `@REQ-DEVICE-FLOOR`, `@REQ-OPEN-SOURCE`)

- **B1 (Signing runner isolation):** The `release-signing` runner exists
  separately from PR and `device-lab` runners (`ubuntu-latest`, `macos-26`,
  `device-lab`) and rejects non-release/PR jobs via Environment branch policy.
- **B2 (Signing readiness canary):** A dry-run codesign / App Store Connect
  `exportArchive` canary on `release-signing` succeeds with zero private
  credentials, signing identities, or keychain tokens printed in logs.
- **A1 (Workflow validation):** The `release-signing` canary workflow YAML
  parses cleanly and passes `actionlint` pinned to `release-signing` (full
  `release-ios.yml` / `release-macos.yml` / `release.yml` validation runs in
  `P17`).

## Seeded deviations

- Route a release signing job onto `macos-26` or `device-lab`: **B1** and **A1**
  fail.
- Print a signing identity or provisioning profile secret into GitHub Actions
  logs: **B2** fails.

## Stop conditions

Never install GitHub Actions runners or enroll Apple Distribution certificates
or credentials autonomously; the owner supplies the isolated runner and signing
route. If the `release-signing` runner is not provisioned yet, stop and record
the blocker in `HANDOFF.md`.

## Acceptance

The isolated self-hosted GitHub Actions `release-signing` runner is online,
passes the signing-readiness dry-run canary with zero credential leakage, and
unblocks `P17` and `063`.
