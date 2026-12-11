---
id: "023-bdd"
trail: C
repository: github.com/bajor/unpolar
depends_on: []
verifies: "023"
status: Merged
merged_into: "023"
---
# 023-bdd. Behavioral spec for 023: Safari lifecycle qualification

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `023` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `023`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that
[023](023-safari-lifecycle-qualification.md) rests the R1 activation and
freshness design on observed Safari behavior (macOS side-by-side, cached
background, concurrent native message delivery, and iOS `windows.WINDOW_ID_NONE`
handling), with zero `optional_host_permissions` in R1, under the
[inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 023](023-safari-lifecycle-qualification.md) and the sources its Read
  first lists

## Behavior checks

Every behavioral check carries `@task-023`; B3 to B5 also carry `@REQ-SITE-CHOICE`.
Each uses the fixture-only canary on task 020a's isolated fixture host on the
two required floor devices (`floor-mobile` + `floor-mac`, ADR-0065).

- **B1.** Given `floor-mobile` and `floor-mac`, when the popup opens on the
  fixture host, then popup access and `permissions.contains` reporting match
  the contract of section 6, and `optional_host_permissions` remains absent in
  the R1 manifest (`@device`).
- **B2.** Given concurrent native messages dispatched from JS (`sendNativeMessage`)
  and iOS `windows.WINDOW_ID_NONE` vs active window IDs, when observed in real
  Safari, then delivery order/pairing behavior matches section 30.9 item 11
  (`@device`).
- **B3.** Given the Mac app beside a visible Safari window, when a site
  switch changes in the app, then the fixture page applies it through the
  mechanism task 003 selected, within that mechanism's bound (`@device`).
- **B4.** Given a live cached background, when a new tab opens on the
  fixture host, then the tab uses the current state, not the cached one
  (`@device`).
- **B5.** Given `floor-mobile`, when the user returns to Safari from
  another app after a change, then the page refreshes through the selected
  mechanism (`@device`).
- **B6.** Given the containing app is not running, when the fixture host is
  browsed, then the canary behaves as in B1 to B5 (`@device`).

## Architecture checks

- **A1.** Given each row of the
  [device coverage matrix](../../29-device-performance.md#295-device-coverage),
  when the qualification record is read, then the row is observed or labeled
  missing, never implicitly supported.
- **A2.** Given an assumption the observations contradicted, when the
  authoritative contract is read, then it is updated or carries an
  owner-approved amendment, and neither constant polling nor a broader host
  grant replaces it.
- **A3.** Given a finished canary run, when the canary's storage and logs are
  inspected, then they hold no persistent capture and no text beyond the
  synthetic fixtures.

## Seeded deviations

On disposable branches:

- Let a new tab read the cached background state: B4 fails.
- Mark an unobserved matrix row as supported: A1 fails.
- Add constant polling to the contract as a fallback: A2 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B6, A1 to A3 and the deviations above.
