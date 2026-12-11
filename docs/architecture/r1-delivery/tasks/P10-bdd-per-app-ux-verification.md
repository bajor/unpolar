---
id: "P10-bdd"
trail: P
repository: github.com/bajor/unpolar
depends_on: []
verifies: "P10"
status: Merged
merged_into: "P10"
---
# P10-bdd. Behavioral spec for P10: Per-app UX verification

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `P10` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `P10`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that
[P10](P10-per-app-ux-verification.md) gives each app a UX skill that fails
unjustified custom controls, lost focus, hidden actions and divergent
interactions in the right app's report, under the
[inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task P10](P10-per-app-ux-verification.md) and the sources its Read first
  lists

## Behavior checks

Every behavioral check carries `@task-P10`.

- **B1.** Given a disposable branch with a custom toggle that has no
  `UX-DECISIONS.md` entry, when a fresh session runs `ios-app-ux` and
  `macos-app-ux`, then each app's report fails it with screen, element and
  rule (`@agent`).
- **B2.** Given a seeded view that loses focus after a row is removed, and
  one with a swipe-only delete, when each app's UX skill runs, then its
  report names the screen, the element and the focus or reachability rule
  (`@agent`).
- **B3.** Given a site switch built differently in the popup and in the
  app, when the skill runs, then the report fails the rule of one
  interaction for one need (`@agent`).
- **B4.** Given a justified custom control with its `UX-DECISIONS.md`
  entry, and the unmodified shells, when the skills run, then both pass
  (`@agent`).
- **B5.** Given an R1 screen need that has not yet been built in the shell
  (such as filter editor before `074`), when the skill runs, then the report
  lists that need as not present, never as passing (`@agent`).

## Architecture checks

- **A1.** Given `platform/apple/ios/.agents/skills/ios-app-ux/` and
  `platform/apple/macos/.agents/skills/macos-app-ux/`, when GEN-01 and
  SKL-02 run, then each has its discovery links and matches a
  `verification_skills` pattern.
- **A2.** Given each report from B1 to B4, when it is read, then each check
  has pass or fail with screen, element, rule and evidence, in one UX
  report per app (`@agent`).

## Seeded deviations

On disposable branches:

- In a skill-only change, make `ios-app-ux` ignore `UX-DECISIONS.md`:
  B1 fails.
- Remove `macos-app-ux` from `verification_skills`: A1 fails.
- In a skill-only change, report a need without a screen as passing:
  B5 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1, A2 and the deviations above.
