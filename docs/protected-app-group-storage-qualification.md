# R1 Protected App Group Storage Qualification Record (Task 031)

Authoritative qualification record for protected App Group storage in
`github.com/bajor/unpolar` (`031`, `031-bdd`, `REQ-SENSITIVE-BY-DEFAULT`,
`PRIV-03`, `PURE-01`, `DEP-01`, `TYPE-01`, `LINT-01`, `ADR-0064` decision 10),
paired with machine-readable
[protected-app-group-storage-qualification.json](protected-app-group-storage-qualification.json).

## Protected Storage Boundary (`Deliver 1`–`3`, `B5`, `A1`–`A3`)

- **Platform App Group split (`platform/apple/shared/store/AppGroupStore.swift`):**
  - `Sensitive/`: holds `ConsentRecord`, `UserPreferences`, `FilterRevision`,
    `DecisionSettings`, `DeviceSiteState`, and `PreparationStamp`. Applies
    `NSFileProtectionComplete` on iOS/iPadOS (directory, committed files,
    `.floor` watermarks, and staging temp files before payload bytes are
    written) and `isExcludedFromBackup = true` on all Apple platforms.
    `041a` reset (exercised across each store's `resetAtomically` API)
    atomically overwrites each of `UserPreferences`, `FilterRevision`,
    `DecisionSettings`, and `DeviceSiteState` with `previousRevision + 1`,
    leaving `ConsentRecord` and `PreparationStamp` intact.
  - `RuntimeState/`: holds solely the non-sensitive atomic in-flight crash
    marker (`in-flight-marker.v1.json`, card `076`), protected with
    `NSFileProtectionCompleteUntilFirstUserAuthentication` on iOS/iPadOS and
    `isExcludedFromBackup = true` on all Apple platforms so screen locking
    never blocks marker cleanup.
  - **Fail-closed typed outcomes (`AppGroupStoreOutcome` / `AppGroupStoreIOError`):**
    separates `.unavailable(AppGroupResolutionFailure)`, `.locked`, and
    `.error(AppGroupStoreIOError)` with zero fallback to app-private, caches,
    temp, or log locations. Debug `#if DEBUG` fixture override remains strictly
    compiled out in Release (`SITE-01`/`REL-01`).
  - **Non-printable sensitive types (`B5`):** removed `CustomStringConvertible`
    and `CustomDebugStringConvertible` from `ConsentRecord`,
    `UserPreferencesRecord`, `StoredDomainFilter`, `FilterRevisionRecord`,
    `DecisionSettingsRecord`, `DeviceSiteStateRecord`, and
    `PreparationStampRecord`, and added paired `DefaultStringInterpolation`
    overloads (`priv03ForbiddenInterpolationA`/`B`) for all 7 types so Swift
    rejects both `Logger.info("\(record)")` and plain `"\(record)"`
    interpolation at compile time — including through `Composition` typealiases
    and pattern-bound variables (`TYPE-01`). `tools/repo check-privacy` (`PRIV-03`) +
    `.swiftlint.yml` (`LINT-01`) reject printable conformances (both direct
    types and `Composition` typealiases) and `Logger`/stringification leaks.
  - **Adapter-only isolation (`A1`, `A2`, `A3`):** `tools/repo check-privacy`
    (`PRIV-03`, wired into `make check-privacy`, `make check-fast`, and CI
    Stage-B foundation) + `PURE-01` + `DEP-01` reject app-private store paths
    (both source adapters and `--private-container` audits naming the offending
    store) and confine file-protection and backup APIs strictly to adapter
    targets (`features/*/swift/Adapters/` and `platform/apple/shared/store/`).
    Error diagnostics carry only symbolic error codes and never synthetic record
    text.

## Device & Cross-Process Evidence (`B1`–`B5`, `A1`–`A3`)

| Row ID | Device (`Hardware ID`) | OS / Safari | Status | Process Boundary | Results |
|---|---|---|---|---|---|
| `floor-ipad` | iPad Air M3 (`iPad15,3`) | iPadOS `27.2.1` (`24B156`), Safari `27.2.1` (wireless LAN) | **observed** | Real `Unpolar.app` + real `UnpolarIOSSafariExtension.appex` sharing `group.app.unpolar.shared` | `UnpolarIOSProtectedStorageTests` **2/2 PASS**: `B1`/`B2` real `.appex` wrote all 6 `Sensitive/` stores + `RuntimeState/in-flight-marker.v1.json` and containing app read exact records across distinct PIDs; before and after reopening both processes, every `Sensitive/` dir/file/staging temp file had `NSFileProtectionComplete` + `isExcludedFromBackup=true`, every `RuntimeState/` dir/file/staging temp file had `NSFileProtectionCompleteUntilFirstUserAuthentication` + `isExcludedFromBackup=true`, `0` SQLite sidecars, `0` open FDs, `041a` reset kept `ConsentRecord` & `PreparationStamp` at `rev=1` while advancing the 4 filter-settings stores to `rev=2`, cleanup `leftover=0`; `B4`/`A3` both `.appex` and app returned typed `.unavailable` and `.locked` via an in-App-Group POSIX `chmod 0o000` boundary proxy (`true_hardware_keybag_lock_observed: false` — locking the iPad screen terminates attached XCUITest sessions) with `0` private-container leaks (including `Library/Logs` and `Library/Preferences`) and clean diagnostics |
| `floor-mac` | MacBook Air M4 16 GB (`Mac16,12`) | macOS `26.5.2` (`25F84`), Safari `26.5.2` | **observed_signed_host_and_workers** | Signed `UnpolarMacOSTests` (`TEST_RUNNER_UNPOLAR_REQUIRE_SIGNED_APP_GROUP=1`, fail-closed) inside signed `Unpolar.app` resolving real `$(TeamIdentifierPrefix)app.unpolar.shared` via `SecTaskCopyValueForEntitlement` + 2-process macOS OS workers + `tmutil isexcluded` (`UnpolarMacOSProtectedStorageTests` Safari GUI XCUITest built cleanly; `floor-mac` Safari GUI is optional in R1 per `ADR-0073`) | Signed `UnpolarMacOSTests` **14/14 PASS** confirming isolated probe inside real signed App Group container (`Sensitive/` & `RuntimeState/` dirs/files/staging temp files) reports `isExcludedFromBackup=true`, `fileProtectionClass=nil` (`claimsIOSProtectionOnMacOS=false`), all stores (`AppGroupStore` and all 6 feature adapters) map macOS `EACCES`/`EPERM` to `.ioFailure` (never claiming `.locked` on macOS), `0` SQLite sidecars, `041a` reset boundary, `0` private-container leaks, cleanup `leftover=0`; 2-process OS workers pass `B1`/`B3`/`B4`/`A3`, `tmutil isexcluded` reports `[Excluded]` on both `Sensitive/` and `RuntimeState/`, `swiftc` rejects `Logger.info("\(record)")`, plain `"\(record)"`, Composition typealias interpolation, and pattern-bound interpolation (`B5`), and all 3 seeded deviations fail |

### Reproducing Signed `floor-mac` B3 Verification

```sh
TEST_RUNNER_UNPOLAR_REQUIRE_SIGNED_APP_GROUP=1 xcodebuild test \
  -project Unpolar.xcodeproj \
  -scheme UnpolarMacOS \
  -destination 'platform=macOS,arch=arm64' \
  -only-testing:UnpolarMacOSTests \
  CODE_SIGN_STYLE=Automatic \
  CODE_SIGN_IDENTITY="Apple Development" \
  DEVELOPMENT_TEAM="<TEAM_ID>" \
  -allowProvisioningUpdates
```

Unsigned ad-hoc Debug runs (CI and `make check-apple`) mark the signed B3 test
as **skipped** via Swift Testing `.enabled(if:)`, never silently passing it.

## Seeded Deviations Verified (`031-bdd`)

1. **Create atomic temp/final files without backup exclusion:** `B2`/`B3` audit
   failed as specified (`isExcludedFromBackup == false` caught).
2. **Fall back to the private container when the group is missing:** `B4` failed
   as specified and `PRIV-03` (`A1`) named the leaked sensitive store file in
   the private container.
3. **Add `CustomStringConvertible` conformance to a sensitive type:** `B5`
   failed as specified in both `tools/repo check-privacy` (`PRIV-03`) and
   `swiftlint --strict` (`LINT-01`).
