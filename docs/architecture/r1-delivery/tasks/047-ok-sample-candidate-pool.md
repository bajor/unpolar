---
id: "047"
trail: F
repository: github.com/bajor/unpolar
depends_on: ["046-bdd", "COL-01"]
status: Withdrawn
release: R2
---
# 047. Implement the bounded OK-sample candidate pool

**Withdrawn, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): unpolar has no Premium and collects no data in any release, so this card does not run. The following material records the earlier design.

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R2, which ships after R1 and before the owner's talk in June 2027 ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and does not run in R1.

**[design choice]** Collect only the selected sample with a mark, not a feed history.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Sampling contract](../../06-plugin-architecture.md#siteplugin-contract)
- [Approved owner/randomness boundary](004-pending-sample-ownership.md)
- [Transient data policy](../../09-data-architecture.md#persistence-and-egress-policy)

## Deliver

1. Track bounded in-memory candidates that entered and left the viewport unmarked,
   on the authorized site/session. Exclude the marked item and already marked candidates.
2. Use the approved policy owner and explicit random input to choose uniformly from
   the eligible bounded pool. Keep selection separate from extraction/persistence.
3. Carry only selected sample data into the durable capture path. Clear raw
   candidates at the approved lifecycle boundary; do not hash or deduplicate content.

## Verification and evidence

Use deterministic random draws and viewport traces for pool bounds, eligibility,
selection boundaries, empty pool and later marking of a previous sample. Verify
unselected candidates appear in neither store nor logs; do not use probabilistic
tests that intermittently fail to claim uniformity.

## Stop conditions

Do not persist the pool, send one native status query per item, or choose a
different randomness owner because the bridge budget is inconvenient.

## Acceptance

Each nonpending mark selects one permitted sample under the approved deterministic
contract, while all other candidate text stays bounded and transient.
