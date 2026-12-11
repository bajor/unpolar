---
id: "047"
trail: F
repository: github.com/bajor/unpolar-premium
depends_on: ["046-bdd", "P2-01-bdd"]
status: Deferred
tier: Premium
release: R2-or-later
---
# 047. Implement the bounded OK-sample candidate pool

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for the release after the owner's talk in June 2027 and does not run in R1.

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
