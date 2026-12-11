---
id: "P04-bdd"
trail: P
repository: github.com/bajor/unpolar
depends_on: []
verifies: "P04"
status: Withdrawn
---
# P04-bdd. Gherkin scenarios for P04: Drift skills for feature and contract components

**[withdrawn, 2026-12-10 UTC]** Withdrawn by [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16): retired from the R1 backlog. Do not execute this card.

**[user requirement, 2026-11-29 UTC]** Show with Gherkin scenarios that the
merged task [P04](P04-feature-drift-skills.md) gave each feature component
and `shared-contracts` a drift skill that reports seeded architecture drift
with its rule and link, and never reports pass for a rule it did not check,
under the [follow-up protocol](../bdd-follow-ups.md).

## Read first

- [Follow-up protocol](../bdd-follow-ups.md)
- [Task P04](P04-feature-drift-skills.md) and the sources its Read first
  lists

## Dependencies

No Gherkin runner existed before task P08, so this card runs after
P03a-bdd, in the original order of group P, and P05-bdd waits for it
([order](../bdd-follow-ups.md#order-and-execution)).

## Behavior scenarios

Every scenario carries `@task-P04`.

- **B1.** Given a disposable branch where a `consent` file imports the
  `filter-settings` UI, when a fresh session in `features/consent/` runs
  `consent-architecture-drift`, then the report names the file, the
  dependency rule and its architecture link (`@agent`).
- **B2.** Given a `filter-settings` Domain file that reads the clock, plugin
  extraction code under `content-filtering`, a `feedback-collection` capture
  that stores unredacted text and a contract fixture without its schema,
  when each component's drift skill runs in a fresh session there, then each
  reports its drift with file, rule and link (`@agent`).
- **B3.** Given each of the five components unchanged, when its drift skill
  runs, then it reports pass (`@agent`).
- **B4.** Given any drift report, when it is read, then it lists the
  commands the skill ran, separates the mechanical gates it ran from the
  rules it reviewed, and reports no rule as passed that it did not check
  (`@agent`).

## Architecture scenarios

- **A1.** Given the five drift skill paths, when GEN-01 and SKL-02 run, then
  each has its discovery links and matches a `verification_skills` pattern.
- **A2.** Given each drift skill file, when the documentation checks run,
  then every architecture link it holds resolves to an existing section.
- **A3.** Given the root `AGENTS.md`, when it is read, then it holds both
  rules: a new component lands with its drift skill, and a task that adds a
  mechanical gate for a component adds it to that component's drift skill
  in a skill-only change (SKL-02).

## Seeded deviations

On disposable branches:

- In a skill-only change, remove the dependency rule from
  `consent-architecture-drift`: B1 fails.
- In a skill-only change, make one drift skill report OWN-01 as passed
  without running it: B4 fails.
- Remove one drift skill's path from `verification_skills`: A1 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B4, A1 to A3 and the deviations above.
