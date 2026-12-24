---
id: "002"
trail: A
repository: github.com/bajor/unpolar
depends_on: ["001-bdd", "COL-01"]
status: Withdrawn
release: R2
---
# 002. Reconcile undo, removal and statistics

**Withdrawn, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): unpolar has no Premium and collects no data in any release, so this card does not run. The following material records the earlier design.

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R2, which ships after R1 and before the owner's talk in June 2027 ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and does not run in R1.

**[design choice]** Resolve conflicting observable behavior before building storage.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Product feedback intent](../../02-product-business-architecture.md#collected-data-filters-and-the-single-feedback-action)
- [Erasure rules](../../09-data-architecture.md#erasure-retention-and-undo)
- [Data screen](../../31-privacy-consent-and-legal-notices.md#317-collected-data-see-remove-and-count)
- [F01](../../research/2026-11-14-architecture-review.md#f01-undo-removal-or-exclusion)

## Deliver

1. Align flows and gates with the owner's rule that undo removes the mark and its
   OK sample. Do not silently substitute exclusion with retained payloads.
2. Define single-row removal, pair incompleteness, remove-all and minimal tombstones.
   Specify which counters remain, what their labels mean and weekly time buckets.
3. Resolve deletion availability around withdrawal without forcing new consent
   merely to erase data. Seek an owner decision where intent does not settle it.
4. Update the authoritative data rules, VIEW-01/PAIR-01 cases and UI references
   together; keep historical review text as history with a current resolution.
5. Include the [retention policy](../../09-data-architecture.md#retention-policy):
   default-off expiry is user-authorized removal, with separate expired counts.

## Verification and evidence

Use one explicit trace: mark, sample fill, undo, replay, new mark, remove one row,
then remove-all. Every document must yield identical payload, pair and counter
states, including a late sample after deletion. Run documentation checks.

## Stop conditions

Do not preserve sensitive text for log immutability or guess what history the user
expects removed. An unresolved privacy/product choice blocks the storage tasks.

## Acceptance

The same deletion and statistics expectations can be implemented and tested without
passing one gate by failing another.
