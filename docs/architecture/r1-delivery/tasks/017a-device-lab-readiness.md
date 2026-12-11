---
id: "017a"
trail: P
repository: github.com/bajor/unpolar-architecture
depends_on: ["M06"]
owner_gate: true
status: Done
completed_at: 2026-12-11
completed_commit: "34af495a6228b4252bb63025df6ee63ec127dce8"
completed_ref: "https://entire.com/gh/bajor/-/trails/18/changes/unpolar-architecture/11"
---
# 017a. Verify owner-supplied local device-lab and devicectl readiness

**[design choice; amended by ADR-0067 and ADR-0070]** Establish observed
**local** hardware, OS lockfile, and `devicectl` prerequisites in
`github.com/bajor/unpolar-architecture` right after migration `M06` before
their first physical consumers (`069p`, `020a`,
`030`, `023`, `P09`, and via `017b` -> `017c`, `078a`, `079`, `026a`). Local
qualification never stalls on self-hosted GitHub Actions runner setup
(`device-lab` moves to
[task 017b](017b-github-actions-device-lab-runners.md) and isolated `release-signing`
moves to [task 017c](017c-github-actions-release-signing-runner.md)).

## Read first

- [Agent protocol](../agent-protocol.md)
- [Required physical devices](../../29-device-performance.md#295-device-coverage)
- [Runners and isolation](../../24-github-actions-automation.md#243-runners-and-hardware)
- [Apple preflight](../../22-apple-verification.md#222-native-preflight-builds-and-result-inspection)

## Deliver

1. The product owner supplies the two required physical floor devices (`floor-mobile`
   = iPad Air M3 per [ADR-0065](../../adr/0065-single-mobile-floor-device.md),
   and `floor-mac` = MacBook Air M4 16 GB, `Mac16,12`), connected via **either
   a USB cable or the local network** (paired `devicectl` / Xcode wireless
   debugging; no USB-only requirement except unplugged wireless runs for battery
   and Power Profiler), and local developer
   signing access. Record each local prerequisite as ready or blocked with its
   next owner action; reported availability is not an executed check.
2. Verify actual local connections via `xcrun devicectl list devices` and `xcodebuild
   -showdestinations`, OS/SDK compatibility, pairing, Developer Mode, active
   GUI session, and exclusive per-device OS lockfile scheduling on the lab Mac.
3. Verify the local pre-publication executor path under the approved agent user,
   confirming local runs acquire the shared per-device OS lockfile (which GitHub Actions
   self-hosted runners in `017b` will share), unprivileged `IOPSCopyPowerSourcesInfo` +
   `caffeinate -dimsu` for `floor-mac` battery telemetry (zero `powermetrics` or
   expanded `sudo` permissions), approved kernel/process log collection
   (`ledger_phys_footprint_peak`), an unplugged wireless
   `sudo log collect --device-udid` canary on `floor-mobile` (with documented
   `sysdiagnose` fallback if Wi-Fi log collection drops on iPadOS), and
   `.appex` telemetry export via `XCUITest` attachments (`.xcresult`) or
   containing-app copy to `Documents/export/` +
   `xcrun devicectl device copy from --domain-type appDataContainer` (avoiding
   CoreDevice error `7000/11007` on `appGroupDataContainer`, `M-2026-12-09`)
   without changing host privileges or personal settings.
   Record the one-time manual setup step enabling the Safari Web Extension and
   approving the `020a` fixture host permission on `iPad Air M3` and `floor-mac`
   (including the Mac Development provisioning profile for `floor-mac`).
4. Use non-product platform canaries now; task 018 adds runnable app targets,
   task P09 locks the first local physical baseline, task 017b separately
   qualifies self-hosted GitHub Actions `device-lab` runners, and task 017c
   separately qualifies the isolated `release-signing` runner.
   Keep device identifiers and signing identities out of shared evidence.

## Verification and evidence

Record local `devicectl` and lockfile canary results for both required floor
devices and demonstrate mutual exclusion between two concurrent local canary
invocations acquiring the OS lockfile. Missing local access/device rows block
local physical baselines (`P09`), while GitHub Actions `device-lab` rows live in
`017b` and release signing-runner rows live in `017c`. No simulator can fill a
required physical row.

## Stop conditions

Missing setup is an explicit owner action, not permission to install agents,
broaden root access, expose signing credentials or change the supported devices.

## Acceptance

Accept when both local floor devices (`floor-mobile`, `floor-mac`), local
development signing, and the shared OS per-device lockfile canary are ready
for `069p`, `020a`, `030`, `023`, and `P09`. Record any pending GitHub Actions `device-lab` items
as delegated to [task 017b](017b-github-actions-device-lab-runners.md) (which gates
`017c`, `078a`, `079`, and `026a`, not `069p`, `020a`, `030`, `P09`, or `018`), and any pending isolated
`release-signing` items as delegated to
[task 017c](017c-github-actions-release-signing-runner.md) (which gates `P17` and
`063`).
