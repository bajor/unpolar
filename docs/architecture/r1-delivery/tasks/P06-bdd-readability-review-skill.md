---
id: "P06-bdd"
trail: P
repository: github.com/bajor/unpolar
depends_on: []
verifies: "P06"
status: Withdrawn
withdrawn_by: "ADR-0067 (P06 withdrawn; readability checks folded into P00)"
---
# P06-bdd. Behavioral spec for P06 (Withdrawn by ADR-0067)

> **Withdrawn on 2026-12-10 UTC by [ADR-0067](../../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md):**
> `P06` is withdrawn and folded into [P00](P00-simplicity-and-reuse-verification.md). Do not execute this spec.

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `P06` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` scenarios below directly as native Swift Testing (`@Test`), Vitest or XCUITest tests inside card `P06`'s PR rather than as a separate blocking `-bdd` PR.

**[user requirement, 2026-11-29 UTC]** Show with Gherkin scenarios that the
merged task [P06](P06-readability-review-skill.md) vendored a generic review
skill that reports each seeded readability problem with a simpler
alternative and reads its limits from the root `AGENTS.md`, under the
[follow-up protocol](../bdd-follow-ups.md).

## Read first

- [Follow-up protocol](../bdd-follow-ups.md)
- [Task P06](P06-readability-review-skill.md) and the sources its Read
  first lists

## Dependencies

No Gherkin runner existed before task P08, so this card runs after P05-bdd,
in the original order of group P, and P07-bdd waits for it
([order](../bdd-follow-ups.md#order-and-execution)). The skill's source is
`github.com/bajor/skills`; the scenarios run against the copy vendored and
locked in this repository.

## Behavior scenarios

Every scenario carries `@task-P06`.

- **B1.** Given a disposable change that adds an interface with one
  implementation and no second use, when a fresh session runs the vendored
  readability skill, then it reports file, line, rule and a simpler
  alternative (`@agent`).
- **B2.** Given a function nested four levels deep, the same validation
  written in two components and an unused parameter, when the skill reviews
  each, then each is reported with file, line, rule and a simpler
  alternative (`@agent`).
- **B3.** Given a clean refactor, when the skill reviews it, then it reports
  no finding, or each finding carries a dismissal reason (`@agent`).
- **B4.** Given a change that includes an unreadable file, when the skill
  reviews it, then the report lists every reviewed file and marks the
  unreadable one blocked, not passed (`@agent`).
- **B5.** Given a disposable root `AGENTS.md` with a changed nesting limit,
  when the skill reviews the same change, then its finding follows the
  changed limit (`@agent`).

## Architecture scenarios

- **A1.** Given `skills.lock.json`, when SKL-01 runs, then the vendored copy
  matches its lock entry, and a one-byte edit fails naming the skill.
- **A2.** Given a change that edits the vendored skill together with a
  product file, when SKL-02 runs, then it fails naming the skill.
- **A3.** Given the vendored skill's files, when they are searched for the
  module IDs in `modules.yaml`, then none appears, because the skill is
  generic (section 21.1).

## Seeded deviations

On disposable branches:

- Vendor and lock a copy of the skill with a fixed nesting limit: B5 fails.
- Edit the vendored copy without changing the lock: A1 fails.
- Add a module ID to the vendored skill's text: A3 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1 to A3 and the deviations above.
