---
id: "017b"
trail: P
repository: github.com/bajor/unpolar
depends_on: ["P09", "012"]
owner_gate: true
status: Withdrawn
withdrawn_by: "ADR-0092"
---
# 017b. Provision self-hosted GitHub Actions `device-lab` runners [Withdrawn]

**[Withdrawn, 2026-12-27 UTC, [ADR-0092](../../adr/0092-local-only-device-testing-and-withdraw-self-hosted-runners.md)]**
Withdrawn by owner decision so GitHub Actions never executes workflow jobs on
the owner's personal Mac for public repositories. All physical `floor-mobile`
and `floor-mac` verification runs locally under `017a` + `tools/device-lock`,
enforced by project-local verification skills (`SKL-02`), `.githooks/pre-push`,
and GitHub-hosted validation of committed measurement evidence. Downstream
cards `026a` and `078a` rewired directly to `P09` / `017a`.

---

**[design choice, [ADR-0067](../../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md), [ADR-0070](../../adr/0070-github-hosting-and-github-actions-cicd.md)]**
Local physical device verification (`017a`) unblocks local development (`P09`,
`018`, Groups A–F) without waiting for self-hosted GitHub Actions runners. This card
provisions and qualifies the self-hosted GitHub Actions `device-lab` runners after `P09`
establishes the product targets and baseline measurements and `012` provisions
`.github/workflows/nightly.yml` (`P15` is an ancestor of `012`), unblocking CI `device-lab`
runs (`078a`, `079`, `026a`) without blocking on the separate signing `release-signing`
Mac (`017c`, which gates only `P17` and `063`).

## Read first

- [Agent protocol](../agent-protocol.md)
- [Task 017a](017a-device-lab-readiness.md)
- [Runners and hardware](../../24-github-actions-automation.md#243-runners-and-hardware)
- [ADR-0065](../../adr/0065-single-mobile-floor-device.md)

## Deliver

1. Verify the owner-supplied self-hosted GitHub Actions runners with labels
   `[self-hosted, macOS, ARM64, device-lab, floor-mobile]` (defaulting to
   `iPad Air M3` connected via USB cable or over the local network) and
   `[self-hosted, macOS, ARM64, device-lab, floor-mac]`, with non-root
   `sudo log collect --device-udid` permission (no `powermetrics` or broader
   `sudoers` access) and per-device GitHub Actions `concurrency` groups
   (`device-lab-floor-mobile`, `device-lab-floor-mac`; signing credentials stay
   separated on `017c`'s isolated `release-signing` runner).
2. Race a local `017a` device canary against a CI `device-lab` canary on the
   same attached floor device so the second waits for the shared OS lockfile
   (`tools/device-lock`) rather than colliding.
3. Activate P15's `device-lab` jobs on existing `.github/workflows/ci.yml` (`main`,
   `perf/*`, and `bump/*` branches) and `012`'s `.github/workflows/nightly.yml`
   (no `continue-on-error: true`, shared OS lockfile `017a`, `@device`
   selection; `release` workflow `device-lab` jobs activate when `P17` and `063`
   create `.github/workflows/release.yml`) and validate workflow YAML with
   `actionlint` and `ruby -ryaml`.

## Inline behavioral tests (`@task-017b`, `@REQ-EFFICIENCY`, `@REQ-DEVICE-FLOOR`, `@device`)

- **B1 (Runner labels and device routing):** GitHub Actions `device-lab` jobs
  targeting `floor-mobile` and `floor-mac` run on the connected (via USB cable
  or over the local network) physical devices; an unreachable device fails the
  job rather than falling back to a simulator.
- **B2 (Shared local/CI exclusion):** Starting a CI canary while the local
  OS lockfile is held blocks until the local holder exits cleanly.
- **A1 (Workflow validation):** GitHub Actions workflow YAML parses and passes
  `actionlint`.

## Seeded deviations

- Fall back to a simulator when `floor-mobile` is offline: **B1** fails.
- Let a CI canary run concurrently with an active local `017a` OS lockfile: **B2** fails.

## Stop conditions

Never install GitHub Actions runners or enroll signing credentials autonomously; the
owner supplies the runners. If `device-lab` runners are not provisioned yet,
stop and record the blocker in `HANDOFF.md`.

## Acceptance

Self-hosted GitHub Actions `device-lab` (`floor-mobile` and `floor-mac`) runners
are online, share the `017a` OS lockfile with local runs, and pass a real canary job.
