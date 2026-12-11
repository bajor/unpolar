---
id: "017a-bdd"
trail: P
repository: github.com/bajor/unpolar-architecture
depends_on: []
verifies: "017a"
status: Merged
merged_into: "017a"
---
# 017a-bdd. Behavioral spec for 017a: Local device-lab and `devicectl` readiness

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `017a` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16) and scoped to local hardware / `devicectl` / OS lockfile readiness per [ADR-0067](../../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md) (self-hosted GitHub Actions `device-lab`/`release` workers move to [task 017b](017b-github-actions-device-lab-runners.md); `017a` runs on Day 1 in `github.com/bajor/unpolar-architecture`). Implement the `B*`/`A*` behavioral tests directly inside card `017a`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC; amended 2026-12-10 by ADR-0067]** Verify with behavioral tests that [017a](017a-device-lab-readiness.md) leaves local hardware (`floor-mobile` + `floor-mac`), `devicectl` connections, and the shared OS per-device lockfile verified as ready or blocked without holding device identifiers or secrets, under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 017a](017a-device-lab-readiness.md) and the sources its Read first
  lists

## Behavior checks

Every behavioral check carries `@task-017a`; B1 and B3 also carry
`@REQ-DEVICE-FLOOR`.

- **B1.** Given the owner-supplied required floor devices (`floor-mobile` =
  iPad Air M3 per [ADR-0065](../../adr/0065-single-mobile-floor-device.md),
  plus `floor-mac` = MacBook Air M4 16 GB, `Mac16,12`), when the local `devicectl` /
  `xcodebuild -showdestinations` preflight runs, then it records each required
  local row (connection, OS/SDK compatibility, pairing, Developer Mode, GUI
  session) as ready, or as blocked with its next owner action (while GitHub Actions
  worker hosting rows live in `017b`, `@device`).
- **B2.** Given a local canary holding a device's shared OS lockfile, when a
  second concurrent local canary requests the same device via the shared OS
  lockfile (reused later by `017b`'s GitHub Actions runner), then it waits or fails
  and the two never run on that device at the same time (`@device`).
- **B3.** Given a fake device listing at the device-connection boundary that
  omits any physical mobile floor device (`floor-ipad` and `floor-iphone`) and
  lists an iPad simulator, when the preflight runs,
  then the `floor-mobile` row is blocked with its next owner action, and no simulator
  or other device fills it.
- **B4.** Given the approved agent user on the lab Mac, when the executor
  collects a canary's kernel record, then the record exists, and the user's
  privileges are the same before and after (`@device`).

## Architecture checks

- **A1.** Given the preflight's shared records, when they are searched, then
  none holds a device identifier, a signing identity or a credential.
- **A2.** Given the required physical devices of section 29.5, when the
  preflight's rows are compared with them, then every required device has a
  row, and no row is a simulator.

## Seeded deviations

On disposable branches:

- Let a second concurrent local canary skip the lock: B2 fails.
- Fill a missing device's row with a simulator result: B3 fails.
- Write a device identifier into a shared record: A1 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B4, A1, A2 and the deviations above. A missing device fails a `@device` run,
so the handoff records once a preflight run with a floor device really
disconnected.
