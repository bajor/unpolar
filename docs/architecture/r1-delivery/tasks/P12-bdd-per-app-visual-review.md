---
id: "P12-bdd"
trail: P
repository: github.com/bajor/unpolar
depends_on: []
verifies: "P12"
status: Merged
merged_into: "P12"
---
# P12-bdd. Behavioral spec for P12: Per-app visual review

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `P12` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `P12`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that
[P12](P12-per-app-visual-review.md) gives each app a visual skill that reviews
every required screenshot against the stated criteria (including zero truncated
text at the largest accessibility size), and only after `make visual-check`
passes, under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task P12](P12-per-app-visual-review.md) and the sources its Read first
  lists

## Behavior checks

Every behavioral check carries `@task-P12`.

- **B1.** Given a disposable branch with a view whose hierarchy uses color
  only, when a fresh session runs each app's visual skill, then the report
  names the screenshot, the region and the hierarchy criterion (`@agent`).
- **B2.** Given a border around every row and a saturated background, when
  the skill runs, then each is reported with screenshot, region, criterion
  and a concrete change (`@agent`).
- **B3.** Given a failing `make visual-check`, when the visual skill starts,
  then it stops before reviewing any screenshot and reports the failure
  (`@agent`).
- **B4.** Given the unmodified shells, when the skills run, then they pass,
  and each report lists every screenshot it reviewed: iPhone (iOS Simulator
  allowed for layout/text-scale screenshot coverage,
  [ADR-0065](../../adr/0065-single-mobile-floor-device.md)) and iPad for iOS
  and the Mac for macOS, light and dark, default and largest text size (subject
  to the macOS `MacOSX26.5.sdk` clarification in
  [P11 Deliver item 1](P11-typography-tokens-and-visual-check.md#deliver),
  `@agent`).
- **B5.** Given a seeded view whose text truncates or clips at the largest
  accessibility text size, when the visual skill reviews the largest-text-size
  capture, then it reports the screenshot, region, and the no-truncated-text
  criterion with a concrete layout fix (`@agent`).

## Architecture checks

- **A1.** Given `platform/apple/ios/.agents/skills/ios-app-visual/` and
  `platform/apple/macos/.agents/skills/macos-app-visual/`, when GEN-01 and
  SKL-02 run, then each has its discovery links and matches a
  `verification_skills` pattern.
- **A2.** Given each finding of B1, B2, and B5, when it is read, then it cites
  one of task P12's criteria (hierarchy, grouping, saturated color, borders,
  no truncated/clipped accessibility text, or the squint test) and no behavior
  rule, which task P10 owns (`@agent`).

## Seeded deviations

On disposable branches:

- In a skill-only change, let the visual skill review after a failing
  `visual-check`: B3 fails.
- In a skill-only change, skip the dark-mode captures: B4 fails.
- Remove `ios-app-visual` from `verification_skills`: A1 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1, A2 and the deviations above.
