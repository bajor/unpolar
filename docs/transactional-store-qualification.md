# R1 Atomic App Group File Store Qualification Record (Task 030)

Authoritative qualification record for R1 device-local persistence in
`github.com/bajor/unpolar` (`030`, `030-bdd`, `ADR-0064` decision 10, `OWN-01`,
`DEP-01`, `PKG-01`, `PRIV-03`), paired with machine-readable
[transactional-store-qualification.json](transactional-store-qualification.json)
and architecture section
[12-technology-decisions.md](architecture/12-technology-decisions.md).

## Selected Mechanism and Feature Ownership (`A1`–`A3`)

- **Mechanism:** Small immutable revisioned UTF-8 JSON files (`PureJSON` strict
  canonical encoding, explicit `schemaVersion = 1` per entity for task `058`)
  under App Group `Sensitive/`, written atomically via unique hidden temp file
  + `F_FULLFSYNC` (`fsync` fallback) + POSIX `rename(2)` + parent directory
  `F_FULLFSYNC`, and read lock-free via `Darwin.open`/`read`/`close` in
  `.appex` with zero `NSFileCoordinator` XPC calls on the `.appex` read hot
  path.
- **Serialization authority:** `expectedRevision` compare-and-retry gated by a
  short-lived per-write `O_CREAT | O_EXCL` commit lock (with stale-lock atomic
  reclamation on `SIGKILL` crash recovery and zero `flock` or SQLite WAL locks);
  containing-app writes wrap coordination in `NSFileCoordinator(.forReplacing)`
  inside `ProcessInfo.performExpiringActivity` (iOS/iPadOS) or
  `ProcessInfo.beginActivity` (macOS).
- **Rationale:** Prevents iOS `0xdead10cc` `SIGKILL` suspension terminations
  under `NSFileProtectionComplete` by ensuring zero open file descriptors or
  kernel locks survive after any `read`, `write`, or `beginRequest` returns.
- **Feature ownership (`A1`, zero generic repository/event module):**
  - `consent` (`features/consent/swift/`): `ConsentRecord`
    (`Sensitive/consent-record.v1.json`)
  - `filter-settings` (`features/filter-settings/swift/`): `UserPreferences`,
    `FilterRevision`, `DecisionSettings`, `DeviceSiteState`
    (`Sensitive/{user-preferences,filter-revision,decision-settings,device-site-state}.v1.json`,
    with bounded reads `B5` and monotonic `previousRevision + 1` local reset
    for `041a`)
  - `model-management` (`features/model-management/swift/`): 5-field
    `PreparationStamp` (`Sensitive/preparation-stamp.v1.json`, omitting OS and
    app build numbers per `ADR-0064` decision 11)
- **Dependencies (`A2`):** Zero new external dependencies added; store adapters
  import only Apple system frameworks (`Foundation`, `Darwin`, `os`) and
  internal feature/contract modules (`Package.swift` and `Package.resolved`
  remain `PKG-01`-protected).

## Cross-Process Qualification Evidence (`B1`–`B5`)

| Row ID | Device (`Hardware ID`) | OS / Safari | Status | Process Boundary | Results |
|---|---|---|---|---|---|
| `floor-ipad` | iPad Air M3 (`iPad15,3`) | iPadOS `27.2.1` (`24B156`), Safari `27.2.1` (wireless LAN) | **observed** | Real `Unpolar.app` + real `UnpolarIOSSafariExtension.appex` sharing `group.app.unpolar.shared` | `UnpolarIOSStoreQualificationTests` **3/3 PASS** (`85.206s`): `B1` (`25 + 20` concurrent commits across distinct app & `.appex` PIDs -> `rev=46`, `0` lost, `0` torn, `0` FDs), `B2` (real `SIGKILL` `app.terminate()` mid-burst + partial `.tmp.interrupted` -> intact `rev=166`, `0` corruption, `0` FDs), `B3` (restart of both app & Safari/`.appex` reads all 6 entities unchanged), `B4` (unavailable container returns typed failure, `0` fallback writes), `B5` (bounded reads `5/12` filters & `3/8` seen sites in both processes), cleanup `leftover=0` |
| `floor-mac` | MacBook Air M4 16 GB (`Mac16,12`) | macOS `26.5.2` (`25F84`), Safari `26.5.2` | **observed** | Real 2-process macOS OS workers + signed `UnpolarMacOSTests` (`UnpolarMacOSStoreQualificationTests` Safari GUI XCUITest built cleanly with warnings-as-errors; skipped locally while `CGSSessionScreenIsLocked=true`) | Real 2-process `B1` (`50/50` unique commits across distinct PIDs, `0` torn reads), `B2` (real `SIGKILL` mid-write + reopen intact), `B3` (restart durability), `B4` (unavailable + `chmod 0o000` locked typed failures, `0` fallback writes), `B5` (bounded reads), `0` open FDs (`fcntl(F_GETPATH)`), plus SwiftPM & Xcode Debug/Release suites green |

## Seeded Deviations Verified (`030-bdd`)

1. **Serialize writers with an in-process lock only:** real 2-process `B1`
   failed as specified (duplicate/clobbered revision commits).
2. **Acknowledge a record before its commit is durable:** `B2` failed as
   specified (acknowledged revision absent after reopen).
3. **Write outside the protected store when protected storage is unavailable:**
   `B4` failed as specified (returned success via fallback temp write instead
   of typed `.unavailable`).
