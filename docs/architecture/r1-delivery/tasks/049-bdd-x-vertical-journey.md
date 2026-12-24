---
id: "049-bdd"
trail: F
repository: github.com/bajor/unpolar
depends_on: ["049"]
verifies: "049"
status: Withdrawn
release: R2
---
# 049-bdd. Gherkin scenarios for 049: X vertical journey

**Withdrawn, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): unpolar has no Premium and collects no data in any release, so this card does not run. The following material records the earlier design.

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R2, which ships after R1 and before the owner's talk in June 2027 ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and does not run in R1.

**[user requirement, 2026-11-29 UTC]** Show with Gherkin scenarios that the
merged task [049](049-x-vertical-journey.md) completes the X mark, sample
and undo path through real Safari and durable native storage while the
containing app is closed and no model is installed, under the
[follow-up protocol](../bdd-follow-ups.md). B1 to B5 use the real bridge and
store; a fake bridge or a screenshot does not count for them.

## Read first

- [Follow-up protocol](../bdd-follow-ups.md)
- [Task 049](049-x-vertical-journey.md) and the sources its Read first lists
- [Observable smoke verification](../../22-apple-verification.md#223-debugging-and-observable-smoke-verification)

## Behavior scenarios

Every scenario carries `@task-049`; B1 to B3 also carry `@REQ-MINUS-UNDO`
and `@REQ-PII-REDACTION`, and B4 `@REQ-NO-COLLECTION`.

- **B1.** Given a fresh install, when the user accepts the agreement,
  answers that unpolar should collect, grants Safari access, leaves X on by default, closes the containing app and marks
  a synthetic X post, then reopening the app shows a stored pair whose mark
  and sample are redacted and cut to the storage window.
- **B2.** Given that pair, when the user undoes it through the real control
  and the device restarts, then the store holds neither the mark nor its
  sample.
- **B3.** Given the floor iPhone, iPad and Mac, when B1 and B2 run on each,
  then each gives the same stored and removed results (`@device`).
- **B4.** Given no model installed, when B1 runs, then the product makes no
  network request beyond loading the fixture page, except Premium capture
  sync's requests for the collection records to the user's private CloudKit
  database.
- **B5.** Given an unchanged Release configuration, when the X journey runs
  through task 020a's declared release-compatible fixture access, then it
  completes (`@device`).

## Architecture scenarios

- **A1.** Given the Release configuration, when its resources and
  entitlements are inspected, then the journey's test query surface and the
  fixture host are absent (SITE-01, REL-01).
- **A2.** Given the files the journey writes for upload and its logs, when
  they are searched for the fixture post's text, then none holds it.
- **A3.** Given the local verification runbook's X steps, when a fresh
  session follows them from a clean install, then it reaches the stored and
  removed states of B1 and B2 (`@agent`).

## Seeded deviations

On disposable branches:

- Store the sample without cutting it to the storage window: B1 fails.
- Make undo hide the pair without removing it: B2 fails.
- Ship the test query surface in the Release configuration: A1 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1 to A3 and the deviations above. Only the GitHub Actions run holds the
uploaded artifacts, so the handoff records their search for the fixture
post's text once.
