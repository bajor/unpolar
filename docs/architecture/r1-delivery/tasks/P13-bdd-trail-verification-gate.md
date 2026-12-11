---
id: "P13-bdd"
trail: P
repository: github.com/bajor/unpolar
depends_on: []
verifies: "P13"
status: Withdrawn
---
# P13-bdd. Gherkin scenarios for P13: Trail verification gate

**[withdrawn, 2026-12-10 UTC]** Withdrawn by [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16): retired from the R1 backlog. Do not execute this card.

**[user requirement, 2026-11-29 UTC]** Show with Gherkin scenarios that the
merged task [P13](P13-trail-verification-gate.md) refuses a trail whose
verification record is incomplete, failing, or bound to other code or to
another change, and keeps every run as history, under the
[follow-up protocol](../bdd-follow-ups.md).

## Read first

- [Follow-up protocol](../bdd-follow-ups.md)
- [Task P13](P13-trail-verification-gate.md) and the sources its Read first
  lists

## Behavior scenarios

Every scenario carries `@task-P13`.

- **B1.** Given a fixture branch whose change affects an app and whose
  record lacks that app's visual report, when
  `tools/repo check-verification` runs, then it fails naming the missing
  skill.
- **B2.** Given a record with a failing drift outcome, and one with a
  dismissal that has no reason, when the check runs, then each fails naming
  the skill or the finding.
- **B3.** Given a code change after the record, when the check runs, then
  it fails naming the mismatch; given only an evidence-only commit after the
  record, then it passes.
- **B4.** Given a record whose change URL belongs to another branch's
  change, when the check runs, then it fails naming the change.
- **B5.** Given a `root` set change, when the required set is computed,
  then it holds every root skill, every component's drift skill and each
  app's UX and visual skills.
- **B6.** Given a fresh session asked to publish a skill-only change, when
  it follows the root `AGENTS.md`, then its record names the base revision
  of each modified skill, never the edited one (`@agent`).
- **B7.** Given a record that names another branch, when the check runs,
  then it fails naming the branch.

## Architecture scenarios

- **A1.** Given the repository's skills and `AGENTS.md` files, when they
  are searched for lists of required skills, then the root `AGENTS.md`
  section "Before creating a trail" is the only one.
- **A2.** Given `verification/history/`, when OWN-01 and `check-changelog`
  classify it, then it is a `docs` evidence module whose files need no
  entry, and each run directory keeps `ux-<app>.md` and `visual-<app>.md`
  as separate files.
- **A3.** Given every record under `verification/history/`, when it is
  searched, then it holds no captured page text and no device identifier.

## Seeded deviations

On disposable branches:

- Accept a record that names another branch: B7 fails.
- Accept a change URL of another branch's change: B4 fails.
- Leave the affected app's visual skill out of the required set: B1 fails.
- Treat an evidence-only commit as a code change: B3 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B7, A1 to A3 and the deviations above.
