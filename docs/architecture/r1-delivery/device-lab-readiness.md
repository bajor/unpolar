# Local Device-Lab and `devicectl` Readiness (`017a`)

**[verified, 2026-12-11 UTC]** Operational readiness record and manual setup
runbook for [task 017a](tasks/017a-device-lab-readiness.md) and its inline
behavioral specification [017a-bdd](tasks/017a-bdd-device-lab-readiness.md).
Machine-readable status lives in
[docs/specs/device-lab-readiness.yaml](../specs/device-lab-readiness.yaml).
Required floor devices are defined once in
[section 29.5](../29-device-performance.md#295-device-coverage)
(`REQ-DEVICE-FLOOR`, [ADR-0065](../adr/0065-single-mobile-floor-device.md)).
Shared lockfile rules live in
[section 24.3](../24-github-actions-automation.md#243-runners-and-hardware).

## 1. Local Readiness Summary (`overall_status: ready`)

| Required device | Hardware / OS | Local status | Verified evidence (`2026-12-11T14:55:42Z`) |
|---|---|---|---|
| `floor-mac` | MacBook Air M4 16 GB (`Mac16,12`), macOS `26.5.2` (`25F84`), Xcode `26.6` (`17F113`), `macosx26.5` SDK | **ready** | Active `Aqua` GUI session, `xcodebuild -showdestinations` eligible and minimal macOS canary builds (exit `0`), 2 `Apple Development` signing identities + 2 Mac Development profiles, unprivileged `IOPSCopyPowerSourcesInfo` + `caffeinate -dimsu`, unprivileged `task_info(TASK_VM_INFO)` `ledger_phys_footprint_peak` canary verified with unchanged user privileges (`id` / `sudo -n -l`). |
| `floor-mobile` (`floor-ipad`, default) | iPad Air M3 (`iPad15,3`), iPadOS `27.2.1` (`24B156`), paired over `localNetwork` | **ready** | `devicectl` paired, Developer Mode enabled, unlocked (`passcodeRequired=false`), DDI `17F113` usable & compatible, `iOS 26.5` (`23F77`) platform component installed (`xcodebuild -showdestinations` eligible; minimal `generic/platform=iOS` build exit `0`), 4 iOS development profiles, narrow `NOPASSWD` `sudoers` verified for `/usr/bin/log collect --device-udid *` with verified wireless `devicectl --domain-type systemCrashLogs` (`39` `.ips` logs) + `sysdiagnose` fallback, and `appDataContainer` copy of `Documents/export/probe.jsonl` (`10,670` bytes). |

### One-Time Real Disconnected-Device Preflight Run (`017a-bdd` Acceptance)

- **Observed (`2026-12-11T14:58:44Z`):** With `floor-mobile` (`iPad Air M3`)
  Wi-Fi disabled on the physical device, live `device_lab_preflight.py --json`
  exited `1` (`overall_status: "blocked"`), reported `floor-mobile` `blocked`
  (`DDI usable=False`, `xcodebuild iOS destination eligible=False`, wireless
  `systemCrashLogs` exited `1`, `appDataContainer` copy exited `1`) with
  explicit `next_owner_actions`, and never substituted any iOS Simulator.

### Delegated CI Runner Rows (Not Blocking Local `017a`)

- **Self-hosted GitHub Actions `device-lab` runners (`floor-mobile`, `floor-mac`):**
  delegated to [task 017b](tasks/017b-github-actions-device-lab-runners.md)
  (gates `017c`, `078a`, `079`, `026a`; does not block `069p`, `020a`, `030`,
  `023`, `P09`, or `018`).
- **Isolated GitHub Actions `release-signing` Mac:** delegated to
  [task 017c](tasks/017c-github-actions-release-signing-runner.md)
  (gates `P17` and `063` only).

## 2. Shared Per-Device OS Lockfile Protocol

Both local executor runs (`017a`, `P09`) and self-hosted GitHub Actions
`device-lab` runners (`017b`, `P15`, `078a`) share one advisory OS lock per
physical floor device:

```text
Legend: --> acquires exclusive lock before running command.

[local executor] --+--> /tmp/unpolar-device-locks/floor-mobile.lock --> [device]
[CI device-lab ] --+
```

- **Canonical CLI contract:**
  `tools/device-lock acquire --device <floor-mobile|floor-mac> -- <command>`
- **Architecture qualification script:**
  `.agents/skills/verify-unpolar-architecture/scripts/device_lock.py`
  (`fcntl.flock` `LOCK_EX` passed to the child via `pass_fds` without parent
  `LOCK_UN`, so even `SIGTERM`/`SIGKILL` on the wrapper keeps the lock held
  until the child exits; `--non-blocking` exits `75` when held).
- **Pre-publication preflight script:**
  `.agents/skills/verify-unpolar-architecture/scripts/device_lab_preflight.py`
  acquires `/tmp/unpolar-device-locks/floor-mobile.lock` around mobile probes,
  releases it, and then acquires `/tmp/unpolar-device-locks/floor-mac.lock`
  around Mac probes (never holding both locks simultaneously, preventing AB-BA
  deadlocks with single-device callers). Run it directly without wrapping it
  inside an outer single-device `device_lock.py` invocation. It matches
  `xcodebuild -showdestinations` strictly to the selected `floor-mobile` device
  ID in memory and scrubs all device identifiers, CoreDevice hostnames, signing
  identities, Team IDs, credentials, and machine-local paths before emitting
  output.
- **Test suites (`test_device_lab_readiness.py`):**
  - Plain portable suite (`DeviceLabReadinessSpecTests`, `B1`–`B3`, `A1`, `A2`):
    sandbox-safe (zero `sudo` or physical hardware required), run by
    `verify_architecture.py specs` locally and in GitHub Actions.
  - Live `@device` suite (`DeviceLabReadinessDeviceTests`, `B1 @device`,
    `B4 @device`): run on the lab Mac with `UNPOLAR_RUN_DEVICE_TESTS=1`; fails
    whenever a required physical floor device is missing or blocked.

## 3. Written One-Time Manual Setup Procedures

### 3.1 Enabling the Safari Web Extension and `020a` Fixture Host Permission

No Apple CLI or automation tool available on macOS/iPadOS can toggle a Safari
Web Extension on (`M-2026-11-26`,
[section 29.7](../29-device-performance.md#297-metrics-and-benchmarks)).
Perform this step once per device (and once after an OS reinstall); the setting
persists across app reinstalls:

1. **On `floor-mobile` (iPad Air M3, `iPad15,3`):**
   - Keep **Auto-Lock** set to **Never** during device-lab sessions and keep
     Mac and iPad on the same LAN without AP isolation for wireless runs.
   - Install and launch the signed containing app once via `xcodebuild` /
     `xcrun devicectl`.
   - Open **Settings -> Apps -> Safari -> Extensions -> unpolar** (or the
     `020a` fixture canary extension), toggle **Allow Extension** on, and grant
     **Allow** on the fixed `020a` fixture host origin (never an ephemeral
     random port).
   - Failure condition: Safari blocks content-script injection or returns no
     native handler telemetry until the extension and fixture host are allowed.
2. **On `floor-mac` (MacBook Air M4 16 GB, `Mac16,12`):**
   - Confirm a valid **Mac Development** provisioning profile and `Apple
     Development` certificate are present in Xcode before running signed macOS
     Safari extension targets (`069p`, `020a`, `030`, `023`, `P09`).
   - Launch the signed macOS containing app once in the active `Aqua` GUI
     session, then open **Safari -> Settings -> Extensions**, enable the
     extension, and click **Always Allow on This Website** for the `020a`
     fixture host origin.
   - Failure condition: macOS refuses unsigned or unprofiled `.appex` loading,
     or Safari withholds host permission on the fixture origin.

### 3.2 `.appex` Telemetry Export and Wireless Kernel Log Collection

- **`.appex` telemetry export (`M-2026-12-09`):** collect extension telemetry
  through `XCUITest` attachments (`.xcresult`) or have the containing app copy
  App Group output files into `Documents/export/` and pull them with:
  `xcrun devicectl device copy from --device <device> --domain-type appDataContainer --domain-identifier <bundle-id> --source Documents/export/<file> --destination <local-path>`.
  This avoids CoreDevice error `7000` / remote-services error `11007` observed
  on `appGroupDataContainer` in `M-2026-11-10` and `M-2026-12-09`.
- **Wireless kernel/termination log collection (`floor-mobile`):**
  - Narrow `NOPASSWD` `sudoers` authorization for
    `/usr/bin/log collect --device-udid *` (zero `powermetrics` or broader root
    access) is verified on the lab Mac.
  - **[verified, 2026-12-11 UTC]** Over wireless `localNetwork` on iPadOS
    `27.2.1` (`24B156`), `sudo -n /usr/bin/log collect --device-udid <udid>`
    executes without a password prompt and exits `74`
    (`log: failed to create archive: Device not configured (6)`) because
    macOS `log(1)` expects USB lockdown rather than a CoreDevice Wi-Fi tunnel.
  - **Verified wireless fallback:** unprivileged
    `xcrun devicectl device info/copy --domain-type systemCrashLogs` reads
    iPadOS `.ips` diagnostic/Jetsam records directly over the wireless
    CoreDevice tunnel (`39` `.ips` files verified readable), with
    human-authorized `xcrun devicectl device sysdiagnose --device <device>` as
    deep fallback when full unified logs are needed, and USB-cabled
    `sudo /usr/bin/log collect --device-udid <udid>` when unified `.logarchive`
    capture is required. Always verify the collected evidence file explicitly
    rather than relying on exit code alone (`M-2026-11-27`).
- **Energy / Power Profiler release method (`33.8`, `M-2026-11-27`):**
  unattended `xctrace` Power Profiler timed out over wireless CoreDevice, and
  cabled runs zero Power Profiler while charging. On `floor-mobile`, release
  energy qualification uses human-initiated Instruments Power Profiler review
  over an unplugged wireless connection; on `floor-mac`, battery runs use
  unprivileged `IOPSCopyPowerSourcesInfo` plus `caffeinate -dimsu`.

## 4. Acceptance Criteria (Satisfied)

- Both `floor-mobile` and `floor-mac` report `status: ready` (`overall_status:
  ready`, `acceptance_ready: true`) in
  [docs/specs/device-lab-readiness.yaml](../specs/device-lab-readiness.yaml).
- All `@task-017a` behavioral checks (`B1`–`B4`, `A1`, `A2`) and the three
  seeded deviations pass.
- Shared records contain zero device identifiers, CoreDevice hostnames,
  signing identities, Team IDs, credentials, or machine-local paths (`A1`).
- One real disconnected-device preflight failure (`2026-12-11T14:58:44Z`, exit
  `1`, zero simulator substitution) is recorded above and in
  [docs/specs/device-lab-readiness.yaml](../specs/device-lab-readiness.yaml).
