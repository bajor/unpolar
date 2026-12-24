---
id: "060-bdd"
trail: H
repository: github.com/bajor/unpolar
depends_on: []
verifies: "060"
status: Merged
merged_into: "060"
---
# 060-bdd. Behavioral spec for 060: Accessibility and compatibility

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `060` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `060`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC; amended 2026-12-10]** Verify that every
required matrix row and accessible R1 action verified by
[060](060-accessibility-and-compatibility.md) has evidence on the two floor
devices (`floor-mobile` + `floor-mac`, [ADR-0065](../../adr/0065-single-mobile-floor-device.md)),
and that a missing row blocks its tier, under the
[inline test protocol](../bdd-follow-ups.md). Tests drive the apps and popup
through the accessibility tree.

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 060](060-accessibility-and-compatibility.md) and the sources its
  Read first lists
- [Compatibility matrix](../../22-apple-verification.md#224-compatibility-matrix-and-performance-decisions)

## Behavior checks

Every behavioral check carries `@task-060`; B2 also carries
`@REQ-REVEAL-PRECEDENCE`.

- **B1.** Given each required row of the R1 compatibility matrix (physical
  `@device` rows for current OS on `floor-mobile` `iPad Air M3` portrait/landscape
  and `floor-mac` MacBook Air M4 `Mac16,12`, plus simulator rows for minimum OS
  `26.0` and iPhone compact-screen layout), when the R1 core journeys run there,
  then each row has a recorded result, and a missing required physical row
  blocks release (`@device`).
- **B2.** Given VoiceOver on a page with a dimmed item, when the user
  reaches the item, then it announces the covering filter's name and question
  and offers the reveal action, and after revealing, focus stays on the item.
- **B3.** Given keyboard-only use on the Mac, when the user accepts the
  agreement, follows Safari setup guidance, switches a site, edits/adds a
  filter from the starter library, reveals a dimmed post, and confirms local
  settings/filter reset, then each action is reachable and completes.
- **B4.** Given the largest accessibility text size, when the agreement,
  Safari setup guide, site settings, filter editor, "Try it", and extension
  popup open, then their text scales without truncation or overlap and every
  control stays reachable (subject to the macOS `MacOSX26.5.sdk` clarification
  in [P11 Deliver item 1](P11-typography-tokens-and-visual-check.md#deliver)).
- **B5.** Given Polish text and other Unicode content in an item and a filter
  question/answers, when they are shown and announced, then they are rendered
  and read cleanly.
- **B6.** Given X (`Light`, `Dim #15202b`, `Lights Out #000000`) and Instagram
  light/dark page themes independent of OS `prefers-color-scheme`, when dimmed
  overlays and Reveal controls render, then contrast passes across every page
  theme (`@REQ-AGENCY`).

## Architecture checks

- **A1.** Given a required physical row (`floor-mobile` current OS `iPad Air M3`
  or `floor-mac` `MacBook Air M4`) that has only a simulator result,
  when the matrix is evaluated, then the row is reported missing and its
  tier blocked.
- **A2.** Given the built app and extension, when their localizations are
  listed, then they are exactly the agreed locales.
- **A3.** Given the screens this task repaired, when `make visual-check`
  runs, then it passes, so their text sizes still come from the shared
  typography tokens.

## Seeded deviations

On disposable branches:

- Remove the reveal action's accessibility label: B2 fails.
- Give the filter editor a fixed font size or truncate an answer label at
  largest accessibility text size: B4 fails.
- Let the matrix count a simulator result as the physical `floor-mobile` row:
  A1 fails.
- Hardcode light-mode-only overlay/Reveal colors ignoring X `Dim`/`Lights Out`
  or Instagram page theme contrast: B6 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B6, A1 to A3 and the deviations above (the R2 model-management screen and
imported-site `Allow` controls are absent in R1, and no release has collection
controls). Human assistive checks
stay recorded once; granting access in Safari's own settings on iOS remains
a documented manual step.
