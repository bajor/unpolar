---
id: "038-bdd"
trail: E
repository: github.com/bajor/unpolar
depends_on: []
verifies: "038"
status: Merged
merged_into: "038"
---
# 038-bdd. Behavioral spec for 038: Preference revisions and status

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `038` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `038`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that
[038](038-preference-revisions-and-status.md) keeps one revisioned state in
which every site is on until the user turns it off and an explicit off survives
catalog changes, refuses stale writes and computes the same status for both
interfaces, under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 038](038-preference-revisions-and-status.md) and the sources its Read
  first lists
- [Choosing sites](../../06-plugin-architecture.md#choosing-sites)

## Behavior checks

Every behavioral check carries `@task-038` and `@REQ-SITE-CHOICE`. Commands go
through the feature's public API against the protected store, with a
fixture catalog.

- **B1.** Given fresh preferences, current consent, granted access and a
  catalog of two fixture sites, when status is read, then filtering is on
  and both sites are `On`, with no site choice stored.
- **B2.** Given preferences at a revision, when a command carries an older
  expected revision, then it is rejected with an explicit conflict and the
  stored state is unchanged.
- **B3.** Given a stored choice for a site ID this version does not know,
  when the catalog loads, then the ID is kept and stays inactive.
- **B4.** Given each combination of consent, global switch, site switch,
  Safari access (granted, denied, unknown) and plugin health, when status is
  computed, then it follows the order of section 6.
- **B5.** Given `ModelReadiness` as `needsPreparation` (or `unavailable(reason)`),
  current consent, granted access and a site switched on, when status is
  computed, then it is `Paused(needsPreparation)` (or
  `ModelUnavailable(reason)`), not `On`; only `ready` yields `On`.
- **B6.** Given the app and extension processes committing conflicting
  commands with their clocks an hour apart, when both commit, then one
  succeeds and the other gets a conflict, whatever the clocks say.
- **B7.** Given one fixture site stored off, when the catalog gains a new
  site, drops the stored-off site and later lists it again, then the new
  site is on, the returning site is still off, and no catalog change wrote a
  revision.
- **B8.** Given a newly added catalog site marked `"New"`, when `MarkSeen(SiteId[])`
  runs outside the serial inference executor, then the `"New"` badge clears in
  `DeviceSiteState` with zero bump to `preferencesRevision` or any other
  effective state revision component.

## Architecture checks

- **A1.** Given SITE-01's property tests, when they run, then they pass, and
  a fixture catalog site that starts off fails them, as does a stored off
  that a catalog change drops.
- **A2.** Given the browser workspace, when it is scanned for browser storage,
  then no preference storage exists (the extension reads preference state only
  through the native route), and the only `browser.storage.session` use is
  task 075's bounded per-origin/per-tab LRU of opaque `(siteId, itemId)`
  session-reveal keys (zero raw text, zero preference state).
- **A3.** Given the stored preferences, when their location is inspected,
  then they are in the protected App Group store of task 031.

## Seeded deviations

On disposable branches:

- Start a site without a stored choice off: B1 fails.
- Let the later wall-clock write win: B6 fails.
- Return `On` when `ModelReadiness` is `needsPreparation` or `unavailable`: B5 fails.
- Drop a stored off when its site leaves the catalog: B7 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B8, A1 to A3 and the deviations above. Imported-site supersession cases wait
for R2; no collection-choice case exists in any release (ADR-0081).
