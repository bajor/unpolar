---
id: "031-bdd"
trail: D
repository: github.com/bajor/unpolar
depends_on: []
verifies: "031"
status: Merged
merged_into: "031"
---
# 031-bdd. Behavioral spec for 031: Protected App Group storage

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `031` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `031`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that
[031](031-protected-app-group-storage.md) keeps every sensitive atomic file in
the protected shared App Group store on each platform, without SQLite or
unprotected fallbacks, under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 031](031-protected-app-group-storage.md) and the sources its Read
  first lists
- [Sensitive by default](../../31-privacy-consent-and-legal-notices.md#sensitive-by-default)

## Behavior checks

Every behavioral check carries `@task-031`; B1 to B4 also carry
`@REQ-SENSITIVE-BY-DEFAULT`.

- **B1.** Given a synthetic record written by the extension process, when
  the app process opens the store, then it reads the same record from the
  same App Group container.
- **B2.** Given atomic file writes on `floor-mobile` (iPad Air M3,
  [ADR-0065](../../adr/0065-single-mobile-floor-device.md)), when every store
  file, directory and staging path is inspected before and after reopening,
  then every path under `Sensitive/` has `NSFileProtectionComplete` (`complete`),
  `RuntimeState/` has `NSFileProtectionCompleteUntilFirstUserAuthentication`,
  both subdirectories and their files are excluded from backup
  (`isExcludedFromBackup`), and zero SQLite WAL/SHM/journal files exist
  (`@device`).
- **B3.** Given writes on `floor-mac`, when the same paths are inspected,
  then each lies in the App Group container and is excluded from backup, and
  no record claims an iOS protection class for them (`@device`).
- **B4.** Given a locked device, and separately an unavailable group
  container, when a write is attempted, then it returns a typed locked or
  unavailable outcome, and no file appears in the app's private container,
  its caches or its logs (`@device`).
- **B5.** Given a sensitive storage type (`ConsentRecord`, `UserPreferences`,
  `FilterRevision`, `DecisionSettings`, `DeviceSiteState`, `PreparationStamp`), when checked by
  `TYPE-01`/`LINT-01` and `Logger` static checks, then the type does not conform to
  `CustomStringConvertible` / `CustomDebugStringConvertible` and passing it
  directly into `Logger` / string interpolation is rejected rather than relying
  on Swift reflection misconception.

## Architecture checks

- **A1.** Given a fixture store placed in the app's private container, when
  PRIV-03 runs, then it fails naming the store.
- **A2.** Given the commit under test, when PURE-01 and DEP-01 run, then the
  file protection and backup APIs are used only in adapter targets.
- **A3.** Given the diagnostics produced during B4, when they are read, then
  they hold no synthetic record text.

## Seeded deviations

On disposable branches:

- Create atomic temp/final files without backup exclusion: B2 fails.
- Fall back to the private container when the group is missing: B4 fails.
- Add `CustomStringConvertible` conformance to a sensitive type: B5 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1 to A3 and the deviations above.
