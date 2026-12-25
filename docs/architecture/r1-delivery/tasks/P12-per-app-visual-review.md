---
id: "P12"
trail: P
repository: github.com/bajor/unpolar
depends_on: ["P10", "P11"]
status: Done
completed_at: 2026-12-24
completed_commit: "9f74b89190c8ff106d2a80b177ae175a13641884"
completed_ref: "https://entire.com/gh/bajor/-/trails/179/changes/unpolar/35"
---
# P12. Add visual review of each app's screenshots

**[user requirement, 2026-11-18]** Review screenshots for hierarchy through
weight and contrast, grouping through spacing, restrained saturated color, and
borders only where spacing leaves grouping unclear. Use the squint test.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Observable smoke verification](../../22-apple-verification.md#223-debugging-and-observable-smoke-verification)
- [Compatibility matrix](../../22-apple-verification.md#224-compatibility-matrix-and-performance-decisions)

## Dependencies

- P10: the per-app capture route.
- P11: tokens and `make visual-check`.

## Deliver

1. Generate one skill per app with `create-verification-skill`:
   `platform/apple/ios/.agents/skills/ios-app-visual/` and
   `platform/apple/macos/.agents/skills/macos-app-visual/`.
2. Capture every existing R1 screen and the extension popup: iPhone (iOS
   Simulator allowed for layout/text-scale screenshot coverage, [ADR-0065](../../adr/0065-single-mobile-floor-device.md))
   and iPad for iOS, the Mac for macOS; light and dark; default and largest
   accessibility text size (subject to the macOS `MacOSX26.5.sdk` clarification
   in [P11 Deliver item 1](P11-typography-tokens-and-visual-check.md#deliver)).
3. Run `make visual-check` first; a failure stops the review.
4. Review each screenshot for: hierarchy through weight and contrast, not color
   alone; grouping through spacing; saturated color only for state or one
   primary action; borders only where spacing leaves grouping unclear; no
   truncated or clipped text at the largest accessibility text size; and the
   squint test on a blurred copy, where the primary action and groups must stay
   identifiable. Each finding names screenshot, region, criterion and a concrete
   change.
5. Output one visual report per app attached as GitHub Actions/trail evidence.
6. Add each skill's path to `verification_skills` (SKL-02, task P03a).

## Verification and evidence

On a disposable branch, seed views with hierarchy by color only, a border around
every row, a saturated background, and text truncated at the largest
accessibility size. Run each skill in a fresh session.

## Stop conditions

Screenshots support the review; they do not replace task P10's behavior checks.
Do not invent style rules beyond the criteria above.

## Acceptance

- Each app folder holds its visual skill, discovered in a fresh session there,
  and both paths are in `verification_skills`.
- Each seeded problem is reported with screenshot, region and criterion.
- The unmodified shells pass, and each report lists every screenshot reviewed.
