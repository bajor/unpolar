# Safari Web Extension native-handler memory measurement

Status: physical iPhone, iPad and Mac measurements obtained on 2026-11-10 UTC.
Exact iPhone and iPad kill attribution/limits remain unconfirmed because no
matching termination reports were available. Mac foreground lifetime is qualified only
through the shorter gaps, as detailed below.
No simulator measurements are included. No architecture files were edited and
nothing was committed.

## Environment

| Item | Observed value | Provenance |
|---|---|---|
| Mac | MacBook Air, Apple M4, `Mac16,12`, 16 GiB installed RAM | **[read from system]** `system_profiler`, `sysctl` |
| macOS | 26.5.2, build `25F84` | **[read from system]** `sw_vers` |
| Safari on Mac | 26.5.2 | **[read from bundle]** Safari Info.plist |
| Xcode | 26.6, build `17F113` | **[read from tool]** `xcodebuild -version` |
| SDKs used | macOS 26.5, iOS 26.5 | **[read from tool]** `xcodebuild -showsdks` |
| Physical iPhone | iPhone Air, `iPhone18,4` | **[read from device]** devicectl |
| iPhone OS | iOS 27.2, build `24B119` | **[read from device]** live wired device-details query |
| Added physical iPad | iPad Air 11-inch (M3), `iPad15,3` | **[read from device]** live wired device-details query |
| iPad OS | iPadOS 26.6.2, build `23G90` | **[read from device]** live wired device-details query |
| Signing team | `R7RD4B94MW` | **[read from certificates/builds]** both installed identities use this team |

The phone was paired, wired, unlocked by its owner, and had Developer Mode
enabled. An initial network connection failed; the wired connection succeeded.
External storage briefly disappeared and was reconnected before builds resumed.

Build products and primary evidence are on the verified external volume:
`/Volumes/Vimap H3 t7/apple-development/`. Some MCP logs and Xcode-managed
provisioning/cache metadata were also written to their normal internal locations.
This experiment does not claim zero internal writes.

## Method and units

- **MB = 1,000,000 bytes. MiB = 1,048,576 bytes.** Tables use decimal MB.
- Each allocation step is **[configured] 4 MiB**, or 4,194,304 bytes.
  The allocation cap is **[configured] 2 GiB**, or 2,147,483,648 bytes.
- The Apple Safari Web Extension converter created the containing-app and
  extension targets for iOS and macOS. The background is non-persistent and
  has `nativeMessaging` permission. The only allowed test host is example.com.
- **[read from build logs]** The reported handlers used the Release build
  configuration and development signing. No model was loaded. The iPad used
  manually created development profiles including that device; the handler,
  scripts and containing-app source match the saved iPhone harness byte-for-byte.
- JavaScript sends `start` through the background; it becomes an `idle`
  native message. Native `TASK_VM_INFO.phys_footprint` is sampled before
  process identity lookup, serialization, or file logging on that request.
- Each ramp is one native-message request. Anonymous private memory is mapped
  in steps and every byte is randomized with `arc4random_buf`, touching every
  page and avoiding compressible zero-fill. Every step records its footprint,
  allocated bytes, PID, kernel process start time and timestamp to App Group
  JSONL, then calls `fsync` before proceeding. Logging errors abort the request.
- A `ramp-cap-reached` record proves the configured cap was completed. The
  allocations are then unmapped. A truncated log alone does not prove a
  memory-limit kill; a matching termination report is required.
- `ping` performs no ramp allocation. It returns PID and the process start
  time from `sysctl(KERN_PROC_PID)`. The page, rather than a persistent
  background timer, schedules gaps of **[configured] 1, 5, 15, 30, 60 and
  120 seconds**. Native timestamps establish actual gaps.
- App Group identifiers differ by platform: `group.org.unpolar.HandlerMemoryProbe`
  on iOS, `R7RD4B94MW.org.unpolar.HandlerMemoryProbe` on Mac.
- A control popup was added while diagnosing iPhone webpage injection. The
  successful iPhone and iPad records identify **`entry_point=content-script`**:
  the reported runs used the requested page-to-background-to-native-handler flow,
  not direct execution of the extension binary or a containing-app allocation.
- No debugger was attached during the reported measurements.

## Results

The first isolated Mac suite is `baseline-1794337834503`. Its PID was
**[measured] 26098**, with kernel start time **[measured]
1794337834.810598 Unix seconds**. All ramp steps and completion markers survived.

| Physical destination | Idle footprint MB | Ramp 1 MB | Ramp 2 MB | Ramp 3 MB | Jetsam per-process limit | Entitlement-enabled ceiling |
|---|---:|---:|---:|---:|---|---|
| MacBook Air, macOS 26.5.2 | **[measured] 2.851392** | **[measured] 2152.106048, cap reached** | **[measured] 2152.138816, cap reached** | **[measured] 2152.073280, cap reached** | Not measured: no termination at the cap | Not measured: requested entitlement omitted from signed macOS extension |
| iPhone Air, iOS 27.2 | **[measured] 2.459224, first logged message** | **[measured] 187.188968, last durable sample** | **[measured] 187.188968, last durable sample** | **[measured] 187.205328, last durable sample** | Unavailable: no matching termination report | Signing rejected the requested extension entitlement |
| iPad Air 11-inch (M3), iPadOS 26.6.2 | **[measured] 2.294464, first logged message** | **[measured] 187.138872, last durable sample** | **[measured] 187.106080, last durable sample** | **[measured] 187.138872, last durable sample** | Unavailable: no matching termination report | Signing rejected the requested extension entitlement |

Mac idle was **[measured] 2.719299 MiB**. Mac ramp final footprints were
**[measured] 2052.408264, 2052.439514 and 2052.377014 MiB**.
**No Mac limit was reached by the 2 GiB allocation cap.** These footprints are
observed lower bounds on a terminating ceiling, not measurements of that ceiling.
They do not establish an iOS or iPadOS limit.

### Physical iPhone detail

The selected suite is `baseline-1794342600512`. Its initial idle reply came
from a fresh handler, PID **[measured] 5107**, kernel start time **[measured]
1794342600.519789 Unix seconds**. Idle was **[measured] 2.314049 MiB**.
The earlier first logged message from PID **[measured] 5103** was
**[measured] 2.459224 MB (2.345299 MiB)**. The main table and budget use that
earlier first-message value, not the slightly lower selected-suite repeat.

| Run | PID [measured] | Last completed step [measured] | Allocated MiB [measured] | Last footprint MiB [measured] |
|---|---:|---:|---:|---:|
| 1 | 5107 | 44 | 176 | 178.517311 |
| 2 | 5109 | 44 | 176 | 178.517311 |
| 3 | 5111 | 44 | 176 | 178.532913 |

All three logs end before the allocation cap, without a completion marker or
recorded application exception. Each following run required a different PID
and kernel start time. These are reproducible **last successful footprints
before handler replacement**, not a report-confirmed exact memory limit.
The next increment was configured to allocate another 4 MiB, but its footprint
was not recorded. Do not round these samples into a claimed OS limit.

The complete device crash-log inventory, including subdirectories, contained
no matching JetsamEvent or extension crash report for PIDs **[measured] 5107,
5109 or 5111**. The available JetsamEvents predate the experiment. Therefore
the report's per-process-limit and reason fields are **unavailable**, not
estimated and not inferred from the old reports.

Later repeated Mac page loads are retained as raw evidence but are not used in
this table. A subsequent run had duplicate messages while two spike build
copies were registered under the same extension ID. That run is excluded from
controlled lifetime conclusions; the duplicate spike registration was removed.

### Physical iPad Air 11-inch (M3) detail

The follow-up suite is `baseline-1794348572840`. Its first idle reply came
from PID **[measured] 774**, with kernel start time **[measured]
1794348572.851498 Unix seconds**. Idle was **[measured] 2,294,464 bytes
(2.188171 MiB)**. The records identify the content-script entry point.

| Run | PID [measured] | Last completed step [measured] | Allocated MiB [measured] | Last footprint MiB [measured] |
|---|---:|---:|---:|---:|
| 1 | 774 | 44 | 176 | 178.469536 |
| 2 | 778 | 44 | 176 | 178.438263 |
| 3 | 780 | 44 | 176 | 178.469536 |

Each run contains the complete consecutive step sequence through its last
sample, then ends without a cap-completion marker or recorded application
exception. The next run uses a different PID and kernel start time. As with
the iPhone, these are last successful footprints before handler replacement,
not an exact OS limit confirmed by a termination report.

The recursive post-test report inventory contains no matching report for
PIDs **[measured] 774, 778 or 780**. Its only JetsamEvent predates the test.
Per-process limit and reason fields therefore remain unavailable. The similar
iPhone/iPad samples do not establish a common configured limit: these devices
also run different OS versions, so this comparison does not isolate hardware
effects from OS effects.

## Entitlement experiment

Only the extension entitlement input changes. The containing app does not
request `com.apple.developer.kernel.increased-memory-limit`.

### Physical iPhone build

**[read from build log]** Xcode rejected the entitlement on the iOS extension:

```console
error: Entitlement com.apple.developer.kernel.increased-memory-limit not found
and could not be included in profile. This likely is not a valid entitlement
and should be removed from your entitlements file.
(in target 'HandlerMemoryProbe Extension (iOS)' from project 'HandlerMemoryProbe')
```

The exact unwrapped diagnostic is in `ios-entitlement-build.log`. No entitlement
variant was installed, and no runtime ceiling comparison can be made. This is
an observed provisioning result for this team/toolchain/extension, not proof
that the entitlement is invalid for every Apple application.

### Mac build

**[read from signed binary and build log]** The source entitlement file includes
the key with value `true`, and the build succeeds. However, Xcode's
`ProcessProductPackaging` output and the signed `.appex` both omit the key.
Therefore a filename or `variant=entitlement` label cannot establish that the
entitlement was active. No valid entitlement-enabled ceiling is reported.
Signing/provisioning restrictions were not bypassed to force it into a binary.

### iPad Air M3 build

**[read from build log]** The separate iPad attempt also rejected
`com.apple.developer.kernel.increased-memory-limit` on the extension, with the
same diagnostic quoted under the iPhone build. The complete error is preserved
in `ipad-m3/entitlement-build.log`. The request was made only on the `.appex`,
not the containing app. No entitlement variant was installed on the iPad, so
there is no entitlement-enabled runtime ceiling to compare. This describes
these profiles and toolchain, not universal entitlement support on iPad.

## Lifetime between messages

The first Mac suite kept PID **[measured] 26098** and start time
**[measured] 1794337834.810598** across every requested gap, including
**[configured] 120 seconds**. However, foreground state was not controlled
throughout that suite while setup work continued, so it is exploratory evidence
only. Later isolated runs recorded page visibility and sampled the foreground
Mac application and main-display sleep state externally.

### iPhone: complete requested sequence

Run `baseline-1794342600512-lifetime` kept PID **[measured] 5115** and kernel
start time **[measured] 1794342662.512207 Unix seconds** for every ping.
There were no interleaved native probe records during the sequence. All pings
reported the page visible and zero hidden transitions. The operator was asked
to keep Safari foreground and the display on and reported suite completion.

| Requested gap seconds [configured] | Actual gap seconds [measured] | Same PID and start time [measured] |
|---:|---:|---|
| 1 | 1.008327 | Yes |
| 5 | 5.019660 | Yes |
| 15 | 15.017711 | Yes |
| 30 | 30.069408 | Yes |
| 60 | 60.075426 | Yes |
| 120 | 120.139458 | Yes |

This demonstrates survival in this foreground sequence without a loaded model.
It does not guarantee survival under model residency, backgrounding, screen
locking, memory pressure, or a longer idle period.

### iPad Air M3: complete requested sequence

Run `baseline-1794348572840-lifetime` kept PID **[measured] 783** and kernel
start time **[measured] 1794348672.136187 Unix seconds** for every ping.
There were no interleaved native probe records during this sequence. Every
ping reported the page visible and zero hidden transitions. The operator
confirmed `suite-complete` while instructed to keep iPad Safari foreground
and the screen on. Device lock-state checks during and after the run also
reported the iPad unlocked; they are not continuous display-power telemetry.

| Requested gap seconds [configured] | Actual gap seconds [measured] | Same PID and start time [measured] |
|---:|---:|---|
| 1 | 1.008503 | Yes |
| 5 | 5.010871 | Yes |
| 15 | 15.018900 | Yes |
| 30 | 30.037817 | Yes |
| 60 | 60.036361 | Yes |
| 120 | 120.041681 | Yes |

The same no-model, foreground-only limitations stated for the iPhone apply.

### Mac: observed survival, foreground qualification incomplete

The last isolated run, `baseline-1794342955231-lifetime`, kept PID
**[measured] 35795** and start time **[measured] 1794341286.567203** throughout.

| Requested gap seconds [configured] | Actual gap seconds [measured] | Same identity [measured] | Foreground sampling [measured] |
|---:|---:|---|---|
| 1 | 1.007425 | Yes | Safari only |
| 5 | 5.008315 | Yes | Safari only |
| 15 | 15.015708 | Yes | Safari only |
| 30 | 30.064055 | Yes | Safari only |
| 60 | 60.063167 | Yes | Safari and Rex; not qualified |
| 120 | 120.059923 | Yes | Safari and Rex; not qualified |

During the ping sequence, **[measured] 211** foreground samples included
**[measured] 62** Safari samples and **[measured] 149** Rex samples. The main
display was awake in every sample. The page also recorded one hidden
transition. Thus the Mac handler survived the long gaps, but the requested
Safari-foreground condition was not maintained for those gaps despite repeated
attempts. Completing that condition requires an uninterrupted foreground rerun;
it is not reported as passing.

## Evidence

Evidence directory, referred to below as `E`:

`/Volumes/Vimap H3 t7/apple-development/artifacts/extension-memory/`

| Evidence | Path relative to E |
|---|---|
| Mac first isolated suite, raw App Group log snapshot | `mac-baseline-complete.jsonl` |
| Live Mac App Group log | `/Users/m/Library/Group Containers/R7RD4B94MW.org.unpolar.HandlerMemoryProbe/probe.jsonl` |
| Original harness source snapshot | `source-baseline/` |
| Later harness source snapshot | `source-programmatic/` |
| Final harness source, including the successful iPhone handler and export app | `source-final/` |
| Raw-evidence SHA-256 hashes | `evidence-sha256.json` |
| Mac initial successful build | `mac-baseline-final-build.log` |
| Mac controlled-run build | `mac-baseline-controlled-build.log` |
| Mac entitlement input and packaging diagnostics | `mac-entitlement-build.log`, `mac-entitlement-final-build.log` |
| Actual signed Mac extension entitlement dump | `mac-increased-extension-signed.plist` |
| iPhone baseline successful build | `ios-programmatic-build.log` |
| Successful iPhone measurement build with control popup | `ios-popup-build.log` |
| iPhone App Group raw log, byte-for-byte app export | `ios-baseline-export.jsonl` |
| iPhone parsed sample summary | `ios-baseline-summary.json` |
| Export-only app build and transfer | `ios-log-export-final-build.log`, `ios-export-copy.json` |
| iPhone entitlement rejection | `ios-entitlement-build.log` |
| iPhone install and app launch | `ios-baseline-install.json`, `ios-baseline-launch.json` |
| iPhone live environment | `device-details-usb.json` |
| Mac environment | `environment.txt` |
| Device crash-log inventories | `crash-files-before.json`, `crash-files-after.json` |
| Device App Group inventory | `ios-appgroup-files.json` |
| Complete recursive device report inventory | `ios-crash-files-recursive.json` |
| Delayed repeat report inventory, still without a matching report | `ios-crash-files-delayed.json` |
| Xcode screenshot of the physical iPhone running the probe | `iphone-probe-running.png` |
| Final Mac ping records and foreground/display monitoring | `mac-lifetime-uninterrupted.jsonl`, `mac-foreground-uninterrupted.jsonl` |
| Final shared-source Mac build | `mac-final-source-build.log` |
| Actual iPhone extension entitlements | `ios-baseline-extension-signed.plist` |
| Final connection and scheme retry | `device-details-final.json`, `ios-destinations-retry.log`, `ios-entitlement-scheme-retry.log` |
| iPad live environment, paired with Developer Mode enabled | `ipad-m3/device-details-developer-mode.json` |
| iPad successful signed build and installation | `ipad-m3/baseline-manual-build.log`, `ipad-m3/baseline-install.json` |
| iPad profile/device validation and signed entitlements | `ipad-m3/embedded-profile-check.json`, `ipad-m3/signed-extension-entitlements.plist` |
| iPad raw App Group log, byte-for-byte app export | `ipad-m3/baseline-export.jsonl` |
| iPad parsed sample summary | `ipad-m3/baseline-summary.json` |
| iPad direct App Group transfer failure and successful export transfer | `ipad-m3/appgroup-copy.log`, `ipad-m3/export-copy.json` |
| iPad pre-test and post-test recursive report inventories | `ipad-m3/crash-files-before.json`, `ipad-m3/crash-files-after.json` |
| iPad entitlement signing rejection | `ipad-m3/entitlement-build.log` |
| iPad source comparison, signing-only project diff and evidence hashes | `ipad-m3/source-sha256.json`, `ipad-m3/project-signing.diff`, `ipad-m3/evidence-sha256.json` |
| iPad lock-state checks during and after the test | `ipad-m3/active-lock-state.json`, `ipad-m3/completed-lock-state.json` |

`devicectl device copy from --help` lists both `appGroupDataContainer` and
`systemCrashLogs`. Direct App Group transfer failed with CoreDevice error 7000
and remote-services error 11007, `File paths cannot contain '..'`, even with
`--source probe.jsonl` or `--source .`. After the timed test finished, the
containing app read the shared log as `NSData` and atomically copied the same
bytes to `Documents/probe-export.jsonl`. `devicectl` successfully copied that
file through `appDataContainer`. On iPhone, installing the export-only app update
happened after the last ping, not during the measured lifetime sequence. The
iPad baseline app already contained this export code. Direct App Group transfer
failed with the same errors there; the containing app was opened again only
after the operator confirmed test completion, then its export was copied.

No old or unrelated JetsamEvent has been substituted for a probe report.

## Blockers and remaining work

1. The iPhone extension was initially greyed out; its owner enabled it. Web
   Inspector did not evaluate commands during diagnosis. An updated extension
   with a control popup was installed, after which the content-script test ran.
   The exact earlier injection failure was not established. Physical-device
   screenshots distinguish the loading screen from the actual test panel.
2. The installed Xcode scheme destination and Interface Builder reject the iOS
   platform with `iOS 26.5 Platform Not Installed`, despite listing its SDK.
   A normal native target build with explicit external products/intermediates
   works after replacing only the containing app's storyboards with a small
   programmatic UIKit log view. Installation and app launch on the phone passed.
3. Initial iOS App Group profiles were empty. The owner registered the App Group
   in Xcode, after which baseline native-extension signing passed.
4. The first MobileBuildMCP builds injected `-skipMacroValidation`. All usable
   subsequent measurement builds use the official CLI without that flag.
5. No matching iPhone or iPad termination report was available through the recursive
   `systemCrashLogs` inventories. The earlier local Xcode log lookup also supplied
   no matching iPhone report. Exact limit/reason
   remains blocked on a report for the measured PIDs, or another fresh ramp
   with scoped local device-console termination capture. No analytics-sharing
   preference was changed to try to generate reports.
6. The iPad owner completed pairing, post-restart Developer Mode confirmation,
   device registration and creation of two manual development profiles. The
   cached automatic profiles did not include the iPad, and the scheme build
   still stopped at the missing-platform error. The successful native target
   build used validated manual profiles for the app and extension. Four target
   configuration lines were added to accept explicit profile selectors; no
   handler, script or app-source changes were needed for the iPad measurement.
   The original iPhone and Mac evidence is preserved.
7. The user installed an Xcode connection component. A retry listed the physical
   iPhone as available, but the subsequent actual scheme build still failed:

```console
xcodebuild: error: Unable to find a destination matching the provided destination specifier:
        { platform:iOS, id:00008150-001C744E1442401C }

Ineligible destinations for the "HandlerMemoryProbe (iOS)" scheme:
{ platform:iOS, arch:arm64e, id:00008150-001C744E1442401C,
  name:android M, error:iOS 26.5 is not installed. Please download and install
  the platform from Xcode > Settings > Components. }
```

The complete diagnostic, including the generic-device entry, is preserved in
`ios-entitlement-scheme-retry.log`. Native target builds and `devicectl`
installation/launch worked and produced the reported physical measurements.

Verification: the measurement/export iOS builds, iPad manual-profile build and final Mac source build
succeeded; no warnings/errors were found in their final build logs. JavaScript
syntax checks, Python syntax checks, manifest JSON and entitlement/Info.plist
parsing passed. The source architecture repository remained clean. There are
no unit tests or CI claims for this throwaway measurement project.

## Model memory budget

**[computed, provisional planning calculation]** Define the requested safety
margin as 20% of total footprint, so headroom is `0.8 × ceiling − idle`.
Using the smallest iPhone last durable sample, **[measured] 187.188968 MB**,
minus **[measured] 2.459224 MB** first-message idle and the margin gives **[computed]
147.291950 MB (140.468550 MiB)** for model plus runtime working memory. This is
provisional because kill attribution and the exact OS limit are unconfirmed;
it is not a certified model file-size limit. For the iPad Air M3, the smallest
last durable sample, **[measured] 187.106080 MB**, minus **[measured]
2.294464 MB** idle and the same margin gives **[computed] 147.390400 MB
(140.562439 MiB)**, with the same qualification. For Mac, using the smallest
successfully tested footprint, **[measured] 2152.073280 MB**, gives **[computed]
1718.807232 MB (1639.182312 MiB)** after idle and margin. No terminating Mac
ceiling was reached, so that is headroom within a tested footprint, not an
exact maximum. Model loading, activations, allocator overhead and inference
workspaces must all fit inside the resulting working-memory budget.
