---
id: "056"
trail: G
repository: github.com/bajor/unpolar
depends_on: ["055-bdd", "COL-01"]
status: Withdrawn
release: R2
---
# 056. Implement local collection statistics

**Withdrawn, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): unpolar has no Premium and collects no data in any release, so this card does not run. The following material records the earlier design.

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R2, which ships after R1 and before the owner's talk in June 2027 ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and does not run in R1.

**[design choice]** Explain collection history without a second projection authority.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Statistics definition](../../31-privacy-consent-and-legal-notices.md#317-collected-data-see-remove-and-count)
- [Approved history semantics](002-undo-and-removal-semantics.md)
- [CollectionStatistics contract](../../07-module-catalog-contracts.md#important-boundaries)

## Deliver

1. Implement counts by approved current R1 status and separate marked/sample totals,
   plus the specified weekly history using explicit time/calendar inputs.
   Distinguish policy expiry from manual removal without retaining deleted text.
2. Query the authoritative local history with bounded/indexed operations. Prefer
   recomputable queries over a second independently updated materialized store.
3. Compose a simple native chart/readout with accessible text alternatives. Keep
   all results protected and local; omit exported/training statuses not present in R1.

## Verification and evidence

Compare visible counts to approved example histories after duplicate capture,
pending completion, undo, single removal and remove-all. Include date-boundary and
large retained-history cases without imposing a production retention ceiling.
Observe that opening/updating statistics causes no external request.

## Stop conditions

Do not add analytics, summaries for developers, category analysis or automatic
history expiry. Ambiguous removed/undone totals return to task 002.

## Acceptance

Statistics agree with durable local history under the approved semantics, remain
usable as history grows and never leave the user's device.
