---
id: "056"
trail: G
repository: github.com/bajor/unpolar-premium
depends_on: ["055-bdd", "P2-01-bdd"]
status: Deferred
tier: Premium
release: R2-or-later
---
# 056. Implement local collection statistics

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for the release after the owner's talk in June 2027 and does not run in R1.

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
