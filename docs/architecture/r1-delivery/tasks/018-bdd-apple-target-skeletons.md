---
id: "018-bdd"
trail: P
repository: github.com/bajor/unpolar
depends_on: []
verifies: "018"
status: Merged
merged_into: "018"
---
# 018-bdd. Behavioral spec for 018: App and extension skeletons

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `018` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `018`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that
[018](018-apple-target-skeletons.md) leaves native app, extension, and
`UnpolarBundledModel.framework` skeleton targets plus initial
`perf/budgets.yaml` and `perf/memory-ledger.yaml` building cleanly from the
public repository, inert, and free of Premium or cloud entitlements, under the
[inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 018](018-apple-target-skeletons.md) and the sources its Read first
  lists

## Behavior checks

Every behavioral check carries `@task-018`; B1 also carries `@REQ-OPEN-SOURCE`, and
B2 carries `@REQ-FREE` and `@REQ-NO-COLLECTION`.

- **B1.** Given a clean public clone without Premium secrets, when the
  declared iOS simulator and macOS destinations build with warnings as
  errors, then every app and extension target builds.
- **B2.** Given the built app on the iOS simulator and on the Mac, when it
  launches, then it asks for no purchase or account, the App Group
  container holds no collected record, and the app makes no external
  request.
- **B3.** Given the archive's products, when membership, nested extensions,
  the macOS XPC service (`app.unpolar.macos.inference-xpc`, `ADR-0072`),
  `UnpolarBundledModel.framework`, `Info.plist`, and entitlements are inspected,
  then they hold the approved platform App Group IDs (`group.app.unpolar.shared`
  on iOS/iPadOS; `$(TeamIdentifierPrefix)app.unpolar.shared` on macOS),
  `26.0` deployment targets (`DEV-01`), `AppIcon.appiconset`, `UILaunchScreen`
  (iOS/iPadOS), `ITSAppUsesNonExemptEncryption = NO`, `LSApplicationCategoryType`
  (macOS), `Localizable.xcstrings` (`en`, `pl`), valid `PrivacyInfo.xcprivacy`
  manifests (`C617.1`, `35F9.1`, `NSPrivacyTracking = false`) on app, extension,
  and `UnpolarBundledModel.framework`, no model weights yet, and no Premium or
  CloudKit/iCloud entitlement (`REL-01`).
- **B4.** Given a candidate record set without the `floor-mobile` row, when
  `make check-r1-performance` validates it, then it fails naming the
  missing `floor-mobile` row.

## Architecture checks

- **A1.** Given the build's shared settings and its logs, when they are
  searched, then no private signing identity appears.
- **A2.** Given the native target sources and `perf/` baseline files, when
  OWN-01 runs, then targets belong to `platform/apple/shared/`,
  `platform/apple/ios/`, and `platform/apple/macos/`, `perf/budgets.yaml` and
  `perf/memory-ledger.yaml` exist under `perf/` and are classified in `root_set`
  ([section 5.4](../../05-monorepo.md#54-module-registry)), and `xcodebuild
  -list` names an explicit scheme for each app.

## Seeded deviations

On disposable branches:

- Add an unscheduled model weight or CloudKit entitlement to the extension
  target: B3 fails.
- Let `make check-r1-performance` accept a record set missing `floor-mobile`:
  B4 fails.
- Commit a signing identity to a shared build setting: A1 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B4, A1, A2 and the deviations above. Task `P09` joins `018` and `017a` to
capture the first physical baselines on `floor-mobile` (iPad Air M3) and
`floor-mac` (MacBook Air M4 16 GB, `Mac16,12`).
