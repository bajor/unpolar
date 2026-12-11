---
id: "058-bdd"
trail: H
repository: github.com/bajor/unpolar
depends_on: []
verifies: "058"
status: Merged
merged_into: "058"
---
# 058-bdd. Behavioral spec for 058: Update and migration recovery

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `058` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `058`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC; amended 2026-12-10]** Verify that R1 updates
supported by [058](058-update-and-migration-recovery.md) recover cleanly from
interruption across atomic file stores (`ConsentRecord`, `UserPreferences`,
`FilterRevision`, `DecisionSettings`, `DeviceSiteState`, `PreparationStamp`),
keep existing filters and consent authority accurate, and never resume
filtering under outdated consent, under the
[inline test protocol](../bdd-follow-ups.md). Upgrade paths start from
declared development fixtures, not invented prior releases.

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 058](058-update-and-migration-recovery.md) and the sources its Read
  first lists
- [Persistence and recovery](../../09-data-architecture.md#persistence-and-egress-policy)

## Behavior checks

Every behavioral check carries `@task-058`; B3 also carries
`@REQ-INFORMED-CONSENT`, and B4 `@REQ-USER-FILTERS`.

- **B1.** Given each atomic store at declared fixture schema versions, when
  its migration is interrupted at a rename boundary and the app restarts, then
  the surviving atomic file equals either the complete previous state or the
  complete migrated state (zero half-written JSON).
- **B2.** Given a store file or message with an unsupported schema version or
  corrupt payload, when the app/extension opens it, then it maps explicitly to
  `SiteStatus.Paused(storageError)` (and explicit unsupported-version store
  outcome), leaves the store intact, and never silently treats it as an empty
  reset.
- **B3.** Given an app update that changes a consent document digest, when the
  updated app and extension start, then nothing is read or filtered until the
  user accepts the new document set, while local-reset controls stay reachable.
- **B4.** Given a valid `FilterRevision` migrated alongside updated
  app-build numbers (without changing model stamp fields), when the extension
  reloads after update, then all user filters, monotonic reset revisions, and
  site switches stay preserved and filtering resumes without re-preparing the
  model; and given an update changing a stamp-bound field (`artifactDigest`,
  runtime digest, tokenizer digest, or `n_ubatch`), then the extension transitions
  to `NeedsPreparation` with the toolbar badge until re-prepared
  ([ADR-0064](../../adr/0064-architecture-review-hardening.md)).
- **B5.** Given uninstall/reinstall across platforms, when iOS/iPadOS removes
  the app container cleanly and macOS retains a pre-existing
  `~/Library/Group Containers/<TeamID>.app.unpolar.shared/` store (both with
  pre-uninstall `041a` reset and without), then iOS/iPadOS starts clean-slate
  and macOS recovers surviving `FilterRevision` and `ConsentRecord` cleanly
  without silent corruption (`@REQ-SENSITIVE-BY-DEFAULT`).

## Architecture checks

- **A1.** Given the declared supported schema versions, when compared with the
  migration fixtures, then each has a fixture upgrade path starting from a
  development fixture rather than an invented prior release.
- **A2.** Given a migration of a fixture store containing recognizable
  synthetic filter text, when temp paths and logs are inspected, then no
  diagnostic log leaks filter text and no model is loaded during schema
  migration.
- **A3.** Given monotonic `previousRevision + 1` / `FilterRevision` counters across a
  restart and migration, when compared, then revision numbers never move
  backward.

## Seeded deviations

On disposable branches:

- Reset the store silently when its schema version is unknown: B2 fails.
- Re-enable filtering before the user accepts an updated consent digest: B3 fails.
- Copy sensitive filter text into a diagnostic log during migration: A2 fails.
- Silently reset or corrupt a surviving macOS App Group container across reinstall: B5 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1 to A3 and the deviations above (collection, retention, and redaction
migration stay deferred to R2 Free opt-in collection, `ADR-0071`).
