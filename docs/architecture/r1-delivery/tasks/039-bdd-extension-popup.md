---
id: "039-bdd"
trail: E
repository: github.com/bajor/unpolar
depends_on: []
verifies: "039"
status: Merged
merged_into: "039"
---
# 039-bdd. Behavioral spec for 039: Extension popup

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `039` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `039`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that
[039](039-extension-popup.md) shows truthful site status from the native
state and changes it only through typed commands, with no browser policy or
model state of its own (and no `Allow` button / collection controls in R1),
under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 039](039-extension-popup.md) and the sources its Read first lists
- [Choosing sites](../../06-plugin-architecture.md#choosing-sites)

## Behavior checks

Every behavioral check carries `@task-039`; B1 to B5 and B7 also carry
`@REQ-SITE-CHOICE`. B1 to B4 and B7 use fixture catalogs and drive the popup
through the accessibility tree.

- **B1.** Given a tab on a fixture site, when the popup opens, then the
  current site comes first, then the other catalog sites, each with its read
  scope and status, and then the switch for all filtering.
- **B2.** Given the popup, when the user turns a site off with its labeled
  switch, then the popup shows the revision the native store committed.
- **B3.** Given a stale response, and separately a conflicting revision,
  when the user switches a site, then the popup shows the conflict and the
  committed state, not the requested one.
- **B4.** Given a missing agreement, and separately denied Safari access,
  when the popup opens, then it shows the matching line of the section 6
  wording table and no site as `On`, and the denied site's switch stays on.
- **B5.** Given a tab whose page no live catalog site matches, when the popup
  opens in real Safari, then it says the page is unsupported and shows no
  current-site entry for it (`@device`).
- **B6.** Given the popup, when its controls are listed through the
  accessibility tree, then none concerns models, training, sync or export.
- **B7.** Given a fake native bridge that reports a fixture site `On` with no
  active filter, and then with three active questions, when the popup opens
  each time, then it shows the wording table's no-filter line and active
  question count of 3 (`ADR-0066`), with zero collection wording or controls;
  and given `Paused(needsPreparation)` / `Unavailable(needsPreparation)`, then
  the background sets the Safari toolbar badge (`"!"`) via
  `browser.action.setBadgeText` and clears it once `ready`.
- **B8.** Given a fake native bridge reporting `Paused(locked)`,
  `Paused(warmingUp)`, and a newly added site marked `"New"` in `DeviceSiteState`,
  when the popup renders each state, then each matches its exact wording-table
  row from section 6 (localized via `_locales/{en,pl}/messages.json`) and
  `"New"` clears once `MarkSeen` completes.

## Architecture checks

- **A1.** Given a fake native bridge that returns a status the fixture state
  would not produce, when the popup opens through the real background, then
  it shows that status, because the popup decides nothing itself.
- **A2.** Given the popup and the extension in use, when browser storage is
  inspected, then it holds no preference.
- **A3.** Given the commands the popup sends, when CON-01 runs, then Swift
  decodes each as the preference message of task 020.

## Seeded deviations

On disposable branches:

- Show the requested state before the native reply: B3 fails.
- Send an off command when Safari denies a site access: B4 fails.
- Add a model control to the popup: B6 fails.
- Show a collection or model-import control in the popup: B6 fails.
- Omit the no-filter status line when a site is `On` with zero filters: B7 fails.
- Cache preferences in browser storage: A2 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B8, A1 to A3 and the deviations above. Real-site X and Instagram switching is
verified by task `075`, not here; imported-site `Allow` controls wait for R2+.
