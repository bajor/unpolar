---
id: "050-bdd"
trail: F
repository: github.com/bajor/unpolar
depends_on: []
verifies: "050"
status: Merged
merged_into: "050"
---
# 050-bdd. Behavioral spec for 050: X and Instagram pre-inference lifecycle and isolation

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `050` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16) and scoped strictly to pre-inference extraction and observation isolation (inference, active-filter, dim/reveal, and global-disablement isolation run in [task 050b](050b-x-instagram-inference-isolation.md) after task `075`). Implement `B*`/`A*` directly inside card `050`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-12-08 UTC]** Verify [050](050-x-lifecycle-failures.md)
under the [inline test protocol](../bdd-follow-ups.md) with single-site and
paired bidirectional Vitest / XCUITest checks on task 020a's isolated fixture
route.

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 050](050-x-lifecycle-failures.md) and its Read first sources

## Behavior checks

Every behavioral check carries `@task-050` and `@REQ-SITE-CHOICE`; B3 also
carries `@REQ-INFORMED-CONSENT`. (On the `020a` fixture route, tests inject the
pre-inference `ModelReadiness = .ready` and `hasActiveFilter = true` test stub
from `045a`, excluded from Release by `SITE-01`/`REL-01`.)

- **B1.** Given pending DOM observation, when the page navigates via SPA,
  goes back/forward, edits post text, or recycles a virtualized DOM node
  (`boundingClientRect.top` order), then stale extraction snapshots are
  dropped and never overwrite the replacement item's identity.
- **B2.** Given the same post open in two tabs or windows, when each tab
  becomes active, then extraction and activation state stay with the active
  session, and no inactive tab submits item batches.
- **B3.** Given active observation, when the background/native handler stops,
  or the user withdraws the agreement or disables the site in the app, then
  on the next page activation observation stops, stale snapshots are dropped,
  and private/profile isolation holds.
- **B4.** Given both X and Instagram on with Safari access, when access to
  one is revoked and its page is activated, then observation stops there and
  its popup row shows `NeedsSafariAccess` with its switch still on; the other
  site continues observing normally when its tab is active.
- **B5.** Given unreadable markup on one site, `EmptyText` / out-of-scope grids
  on Instagram, and supported fixtures on the other, when each tab is
  activated, then only broken markup transitions to `Degraded` without a
  fallback extractor while the other site continues observing normally.
- **B6.** Given X and Instagram posts sharing identical source-local IDs, when
  both plugins extract and emit host-bound observations, then site-scoped
  identities never collide or leak snapshots between sites or tabs.

## Architecture checks

- **A1.** Given a native handler that never replies to a pre-inference handshake
  or batch message, when bounded waiting ends, then requests stay within
  bridge limits and no global retry loop starts.
- **A2.** Given B1 to B6 with extension/native diagnostics captured, when
  output is searched, then none holds fixture post text or raw page snapshots.
- **A3.** Given the pre-inference fallback/failure states for each plugin, when
  inspected, then `EmptyText`, out-of-scope grids, and `Degraded` match section
  6 without depending on `DecisionKit`, filters, or dim/reveal (which task
  `050b` verifies).

## Seeded deviations

On disposable branches:

- Reuse a recycled DOM node's stale item identity: B1 fails.
- Stop observation on both sites when one loses access or turns `Degraded`:
  B4 or B5 fails.
- Classify Instagram `EmptyText` or Explore grids as `Degraded`: B5 fails.
- Share raw source-local item IDs across sites without site namespacing: B6 fails.
- Retry handshake without a bound: A1 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B6, A1 to A3 and the deviations above, for both plugin directions, with
inference/filter/dim/reveal isolation explicitly deferred to task `050b`.
