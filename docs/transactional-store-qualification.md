# R1 Atomic App Group File Store Qualification Record (Task 030)

Authoritative qualification record for R1 device-local persistence in
`github.com/bajor/unpolar` (`030`, `030-bdd`, `ADR-0064` decision 10, `OWN-01`,
`DEP-01`, `PKG-01`, `PRIV-03`), paired with machine-readable
[transactional-store-qualification.json](transactional-store-qualification.json)
and architecture section
[12-technology-decisions.md](architecture/12-technology-decisions.md).

## Selected Mechanism and Feature Ownership (`A1`–`A3`)

- **Mechanism:** Small immutable revisioned UTF-8 JSON files (`PureJSON` strict
  canonical encoding, explicit `schemaVersion = 1` per entity for task `058`,
  named `<stem>.r<20-digit-slot>.json`) under App Group `Sensitive/`, written
  atomically via unique hidden temp file + `F_FULLFSYNC` (fail-closed `fsync`
  fallback) + POSIX `renamex_np(..., RENAME_EXCL)` onto the exclusive successor
  revision slot + parent directory `F_FULLFSYNC`, and read lock-free via
  `opendir`/`readdir`/`closedir` + `Darwin.open`/`read`/`close` in `.appex`
  with zero `NSFileCoordinator` XPC calls on the `.appex` read hot path.
- **Serialization authority:** Kernel-enforced `RENAME_EXCL` compare-and-swap
  on contiguous immutable successor slots (`state.slot + 1`, enforcing strict
  `nextRev == state.revision + 1` so `slot == revision`) paired with a
  fsynced monotonic `.floor` watermark published before stale-slot cleanup
  (post-rename `scanSlots` rejects only when `highestFloor >= targetSlot`,
  preventing false conflicts when a concurrent successor builds on `targetSlot`
  while still catching stale writers after long sleep + cleanup; zero `flock`,
  zero lock files, zero stale-lock lease races, zero SQLite WAL);
  containing-app writes wrap coordination in `NSFileCoordinator(.forMerging)`
  inside a one-shot `OSAllocatedUnfairLock`-guarded
  `ProcessInfo.performExpiringActivity` (iOS/iPadOS) or
  `ProcessInfo.beginActivity` (macOS). `PRIV-03` attributes
  (`isExcludedFromBackup` and iOS `.complete`) fail closed on error. Best-effort
  retention cleanup reclaims orphaned `.tmp.*` files (`>= 60 s`) and superseded
  revision slots (`>= 120 s`, strictly `<= highestFloor`) only after durable
  directory `F_FULLFSYNC`.
- **Rationale:** Prevents iOS `0xdead10cc` `SIGKILL` suspension terminations
  under `NSFileProtectionComplete` by ensuring zero open file descriptors or
  kernel locks survive after any `read`, `write`, or `beginRequest` returns,
  while eliminating lock-lease TOCTOU races across suspended processes.
- **Feature ownership (`A1`, zero generic repository/event module):**
  - `consent` (`features/consent/swift/`): `ConsentRecord`
    (`Sensitive/consent-record.v1.r<slot>.json`)
  - `filter-settings` (`features/filter-settings/swift/`): `UserPreferences`,
    `FilterRevision`, `DecisionSettings`, `DeviceSiteState`
    (`Sensitive/{user-preferences,filter-revision,decision-settings,device-site-state}.v1.r<slot>.json`,
    with bounded reads `B5` and strictly monotonic `previousSlot + 1` local
    reset even after corrupt payloads for `041a`)
  - `model-management` (`features/model-management/swift/`): 5-field
    `PreparationStamp` (`Sensitive/preparation-stamp.v1.r<slot>.json`,
    omitting OS and app build numbers per `ADR-0064` decision 11)
- **Dependencies (`A2`):** Zero new external dependencies added; store adapters
  import only Apple system frameworks (`Foundation`, `Darwin`, `os`) and
  internal feature/contract modules (`Package.swift` and `Package.resolved`
  remain `PKG-01`-protected).

## Cross-Process Qualification Evidence (`B1`–`B5`)

| Row ID | Device (`Hardware ID`) | OS / Safari | Status | Process Boundary | Results |
|---|---|---|---|---|---|
| `floor-ipad` | iPad Air M3 (`iPad15,3`) | iPadOS `27.2.1` (`24B156`), Safari `27.2.1` (wireless LAN) | **observed** | Real `Unpolar.app` + real `UnpolarIOSSafariExtension.appex` sharing `group.app.unpolar.shared` | `UnpolarIOSStoreQualificationTests` **3/3 PASS** (`82.304s`): `B1` (barrier-synchronized concurrent burst across distinct `app pid=14958` & `.appex extPid=14968` with verified `321ms` time overlap and `24` cross-process `RENAME_EXCL` CAS retries -> `1 + 25 + 25 = rev 51`, `0` lost, `0` torn, `0` FDs), `B2` (real `SIGKILL` `writerApp.terminate()` mid-burst with append-only ack log -> both `.appex extPid=14981` & restarted `app pid=14984` verify `rev=174 >= maxAcked=173`, `0` corruption, `0` FDs), `B3` (restart of both app & Safari/`.appex` reads all 6 entities unchanged), `B4` (unavailable container returns typed failure with `0` new files in `temporaryDirectory`, `Caches`, or `Documents`), `B5` (bounded reads `5/12` filters & `3/8` seen sites in both processes), cleanup `leftover=0` |
| `floor-mac` | MacBook Air M4 16 GB (`Mac16,12`) | macOS `26.5.2` (`25F84`), Safari `26.5.2` | **observed_host_workers** | Real 2-process macOS OS workers + signed `UnpolarMacOSTests` (`UnpolarMacOSStoreQualificationTests` Safari GUI XCUITest built cleanly with warnings-as-errors; skipped locally while `CGSSessionScreenIsLocked=true`; `floor-mac` GUI is optional in R1 per `ADR-0073`) | Real 2-process OS workers pass `B1` (barrier-synchronized overlapping burst across distinct PIDs, `50/50` unique commits, `0` torn reads, `0` FDs) + strict `+1` revision jump rejection & 2-process single-slot CAS race (`1` winner, `1` `revisionConflict`), `B2` (deterministic `SIGKILL` after `>= 5` acked commits logged + separate reopen process verifies `observedRev >= maxAcked`, `0` FDs), `B3`/`B5` (separate seed/verify worker processes check all 4 `filter-settings` stores and bounded reads `5/12` & `3/8`, `0` FDs), `B4` (unavailable with `0` new files in `temporaryDirectory` + `chmod 0o000` locked typed failure), plus signed `UnpolarMacOSTests` `12/12` PASS and SwiftPM & Xcode Debug/Release suites green |

## Seeded Deviations Verified (`030-bdd`)

1. **Serialize writers with an in-process lock only (`NSLock` + plain `rename`, no `RENAME_EXCL`):**
   real 2-process barrier-synchronized `B1` failed as specified
   (duplicate/clobbered revision commits).
2. **Acknowledge a record before its commit is durable (delayed async `renamex_np` after ack):**
   real 2-process `SIGKILL` `B2` with append-only ack log failed as specified
   when a separate reopen process observed `observedRev < maxAcked`.
3. **Write outside the protected store when protected storage is unavailable:**
   `B4` failed as specified (returned success via fallback temp write instead
   of typed `.unavailable`).
