---
id: "031"
trail: D
repository: github.com/bajor/unpolar
depends_on: ["030", "020a"]
status: Done
completed_at: 2026-12-26
completed_commit: "1b7979022b4c9c9f1de942d7dcc2240dbeba290a"
completed_ref: "https://entire.com/gh/bajor/-/trails/225/changes/unpolar/42"
---
# 031. Implement protected App Group storage

**[design choice]** Protect every sensitive persistence path, not only the main file.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Sensitive-by-default rules](../../31-privacy-consent-and-legal-notices.md#sensitive-by-default)
- [Persistence policy](../../09-data-architecture.md#persistence-and-egress-policy)
- [PRIV-03](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Split the platform App Group (`group.app.unpolar.shared` on iOS/iPadOS;
   `$(TeamIdentifierPrefix)app.unpolar.shared` in macOS `.entitlements`,
   resolved at runtime via `SecTaskCopyValueForEntitlement`, backed by a Mac
   Development provisioning profile on `floor-mac` to avoid macOS TCC prompts)
   into two distinct subdirectories:
   - `Sensitive/` (`NSFileProtectionComplete` on iOS/iPadOS on directories,
     files, and atomic staging temp files) holding `ConsentRecord`,
     `UserPreferences`, `FilterRevision`, `DecisionSettings`, `DeviceSiteState`,
     and `PreparationStamp` (where `041a` local reset atomically overwrites
     only `UserPreferences`, `FilterRevision`, `DecisionSettings`, and
     `DeviceSiteState` with clean empty defaults carrying
     `revision = previousRevision + 1`, leaving `ConsentRecord` and
     `PreparationStamp` intact).
   - `RuntimeState/` (`NSFileProtectionCompleteUntilFirstUserAuthentication` on
     iOS/iPadOS) holding solely the non-sensitive atomic in-flight crash marker
     (card `076`), so screen locking never blocks marker cleanup.
   Apply `isExcludedFromBackup` (Time Machine exclusion verified on macOS) to
   both subdirectories (ADR-0064 decision 10).
2. Define typed unavailable/locked/error outcomes for production `AppGroupStore`.
   Do not fall back to app-private, caches, logs or a less-protected location
   when group access fails (keep unsigned OSS `swift test` isolation via
   injected temporary-directory DI in unit tests, and permit a `#if DEBUG` +
   `020a` launch-argument temp-directory override solely for unsigned macOS
   `XCUITest` on hosted `macos-26`, rejected in Release by
   `SITE-01`/`REL-01`).
3. Verify the native app and extension use the same logical store via real
   cross-process read/write tests (never relying merely on non-nil
   `containerURL(forSecurityApplicationGroupIdentifier:)` on macOS). Keep
   platform configuration at the adapter boundary and sensitive descriptions
   non-printable.

## Verification and evidence

Inspect real file locations, flags and protection classes on `floor-mobile`
and `floor-mac` (ADR-0065). Exercise a locked/unavailable-data boundary and
reopened store. Check staging temp files and diagnostics, not just a mocked
setter invocation.

## Stop conditions

Do not claim iOS protection semantics on Mac or enforce FileVault through an app
setting. Missing group/backup semantics require platform qualification.

## Acceptance

All observed sensitive persistence uses the approved shared protected boundary and
unavailability cannot cause an insecure alternative write.
