---
id: "P05-bdd"
trail: P
repository: github.com/bajor/unpolar
depends_on: []
verifies: "P05"
status: Withdrawn
---
# P05-bdd. Gherkin scenarios for P05: Drift skills for platform and performance components

**[withdrawn, 2026-12-10 UTC]** Withdrawn by [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16): retired from the R1 backlog. Do not execute this card.

**[user requirement, 2026-11-29 UTC]** Show with Gherkin scenarios that the
merged task [P05](P05-platform-drift-skills.md) gave the platform and
`perf` components drift skills that report decisions in composition code,
in-app device checks, broad host access and forbidden imports, and that,
with task P04, every module has one, under the
[follow-up protocol](../bdd-follow-ups.md).

## Read first

- [Follow-up protocol](../bdd-follow-ups.md)
- [Task P05](P05-platform-drift-skills.md) and the sources its Read first
  lists

## Dependencies

No Gherkin runner existed before task P08, so this card runs after P04-bdd,
in the original order of group P, and P06-bdd waits for it
([order](../bdd-follow-ups.md#order-and-execution)).

## Behavior scenarios

Every scenario carries `@task-P05`.

- **B1.** Given a disposable branch with a business decision in a
  `platform/apple/ios/` file, when a fresh session in that folder runs
  `platform-apple-ios-architecture-drift`, then the report names the file,
  the composition-only rule and its link (`@agent`).
- **B2.** Given a device-model check in the macOS app, when a fresh session
  runs `platform-apple-macos-architecture-drift`, then it reports the file
  and DEV-01 with its link (`@agent`).
- **B3.** Given `<all_urls>` in the extension manifest, and a `perf` import
  of a feature `Application` target, when each component's drift skill runs
  in a fresh session there, then each reports its drift with file, rule and
  link, the first under SITE-01 (`@agent`).
- **B4.** Given each of the five components unchanged, when its drift skill
  runs, then it reports pass, and its report separates the gates it ran
  from the rules it reviewed (`@agent`).

## Architecture scenarios

- **A1.** Given the ten modules tasks P04 and P05 name, when each is looked
  up in `modules.yaml`, then it has a drift skill folder, and each drift
  skill path matches a `verification_skills` pattern (SKL-02). The scenario
  does not cover `model-management`, which group I adds later, or
  `device-sync`, which belongs to Premium R2.
- **A2.** Given each of the five skill files, when the documentation checks
  run, then every architecture link it holds resolves to an existing
  section.

## Seeded deviations

On disposable branches:

- In a skill-only change, remove the `<all_urls>` rule from the
  web-extension drift skill: B3 fails.
- Delete the `perf` drift skill: A1 fails.
- Point a link of the macOS drift skill at a missing anchor: A2 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B4, A1, A2 and the deviations above.
