---
id: "034-bdd"
trail: D
repository: github.com/bajor/unpolar
depends_on: ["034"]
verifies: "034"
status: Withdrawn
release: R2
---
# 034-bdd. Gherkin scenarios for 034: Durable capture transaction

**Withdrawn, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): unpolar has no Premium and collects no data in any release, so this card does not run. The following material records the earlier design.

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R2, which ships after R1 and before the owner's talk in June 2027 ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and does not run in R1.

**[user requirement, 2026-11-29 UTC]** Show with Gherkin scenarios that the
merged task [034](034-durable-capture-transaction.md) returns a receipt only
for one committed, authorized operation, and that no failure leaves a partial
pair or raw text on disk, under the [follow-up protocol](../bdd-follow-ups.md).

## Read first

- [Follow-up protocol](../bdd-follow-ups.md)
- [Task 034](034-durable-capture-transaction.md) and the sources its Read
  first lists
- [Capture flow](../../10-critical-data-flows.md#capture-synchronize-and-export)

## Behavior scenarios

Every scenario carries `@task-034`; B1 also carries `@REQ-MINUS-UNDO`, B3
carries `@REQ-PII-REDACTION` and B5 carries `@REQ-RUNTIME-PROMPTS`. Each
commits through the feature's capture command against the real store, with
no model installed.

- **B1.** Given a mark with its sample, when the capture command returns a
  receipt, then the store holds exactly one operation with both redacted
  payloads.
- **B2.** Given a mark with no sample yet, when it is captured, then the
  store holds the mark and its pending-effect metadata in one operation.
- **B3.** Given redaction fails for the item, when it is captured, then a
  metadata-only mark is committed and no file holds the raw text.
- **B4.** Given the process killed before the commit, when the store is
  reopened, then no row of the operation exists and no receipt was
  returned; given it killed after the commit, then the operation is whole.
- **B5.** Given a selection longer than the storage window, when it is
  captured, then the stored text is cut before encoding, and the whole
  selection is never stored; and, separately, with the capture tokenizer
  unavailable, the mark is stored metadata-only and no row holds the whole
  selection.
- **B6.** Given a capture cancelled before its commit, and another cancelled
  after it, when each command returns, then its typed outcome states whether
  the effect committed, and the store agrees.

## Architecture scenarios

- **A1.** Given the store after B1 to B6, when every file, journal and
  sidecar is searched for the synthetic raw text, then none holds it
  (PRIV-01).
- **A2.** Given the commit under test, when DEP-01 runs, then the capture path
  uses the redactor of task 027 and the cut of task 028, defines neither
  again, and depends on no inference, sync or export module, as the
  registry's `feedback-collection` edges declare.
- **A3.** Given an active profile value marked unmeasured, when BUDGET-04
  runs and a capture is attempted, then both fail and nothing is committed.

## Seeded deviations

On disposable branches:

- Return the receipt before the commit: B4 fails.
- Persist the raw text when redaction fails: B3 fails.
- Store the whole selection when the cut is unavailable: B5 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B6, A1 to A3 and the deviations above.
