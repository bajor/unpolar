---
id: "P10"
trail: P
repository: github.com/bajor/unpolar
depends_on: ["P09"]
status: Done
completed_at: 2026-12-17
completed_commit: "8b0e7b16faae292079a643a4f463a02f934f284a"
completed_ref: "https://entire.com/gh/bajor/-/trails/70/changes/unpolar/17"
---
# P10. Add UX verification for each app

**[user requirement, 2026-11-18]** Each app is checked for native Apple
components and APIs wherever they meet R1 needs, with a concrete justification
for each custom replacement, and for platform conventions, usable defaults,
focus preservation, discoverability and shared interactions for related needs.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Apple app acceptance criteria](../../02-product-business-architecture.md#apple-app-acceptance-criteria)
- [Observable smoke verification](../../22-apple-verification.md#223-debugging-and-observable-smoke-verification)
- [Compatibility matrix](../../22-apple-verification.md#224-compatibility-matrix-and-performance-decisions)

## Dependencies

- 018: the iOS and macOS app shells with their extensions.
- 017a: local device route (`devicectl`) for physical accessibility captures.
- P03: vendored `create-verification-skill`. P09: device evidence convention.

## Deliver

1. Generate one skill per app with `create-verification-skill`:
   `platform/apple/ios/.agents/skills/ios-app-ux/` and
   `platform/apple/macos/.agents/skills/macos-app-ux/`. Each covers the app and
   its Safari extension UI on that platform, drives them through the
   accessibility tree on the simulator and the task 017a device route, and
   captures each screen it checks.
2. Native first: for each R1 inference need that has a screen (agreement,
   site switches, filter editor, starter library, Try it on typed text,
   decision-wait settings and dim/reveal controls;
   [ADR-0055](../../adr/0055-inference-only-until-dss-2027.md),
   [ADR-0064](../../adr/0064-architecture-review-hardening.md)), the skill
   checks that a native component or API is used where one meets the need.
3. Each custom replacement has an entry in the app's `UX-DECISIONS.md`: the
   need, the native option tried, its concrete shortfall and evidence. A custom
   replacement without an entry fails.
4. The skill also checks each platform's conventions, defaults that work
   without configuration, focus kept on or next to the acted-on element after
   toggle, reveal, filter edit/delete and refresh (VoiceOver and keyboard),
   every action reachable through a visible, labeled control, and one
   interaction for the same need across the app and its extension UI.
5. Output one UX report per app with pass or fail per check, screen, element,
   rule and evidence, attached as GitHub Actions/trail evidence.
6. Add each skill's path to `verification_skills` (SKL-02, task P03a).

## Verification and evidence

On a disposable branch, add seeded views to each shell: a custom toggle with no
entry, focus lost after removing a row, a swipe-only delete, and a site switch
built differently in the popup and the app. Add one justified custom control.

## Stop conditions

Do not mistake visual styling for UX behavior; that is task P12. A need without
a screen yet is reported as not present, not as passing.

## Acceptance

- Each app folder holds its UX skill, discovered in a fresh session there,
  and both paths are in `verification_skills`.
- Each seeded problem is reported in the right app's report with screen,
  element and rule.
- The justified custom control and the unmodified shells pass.
