---
id: "034"
trail: D
repository: github.com/bajor/unpolar-premium
depends_on: ["033-bdd", "P2-01-bdd"]
status: Deferred
tier: Premium
release: R2-or-later
---
# 034. Implement the durable capture transaction

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for the release after the owner's talk in June 2027 and does not run in R1.

**[design choice]** A saved receipt means an authorized atomic local commit.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Capture flow](../../10-critical-data-flows.md#capture-synchronize-and-export)
- [Capture window](../../09-data-architecture.md#capture-window)
- [Capture boundary](../../07-module-catalog-contracts.md#important-boundaries)

## Deliver

1. Compose bounded selected input, native redaction and canonical cutting before
   durable encoding. Accept explicit metadata-only outcomes without raw-text fallback.
2. Commit payloads, operation identity and required local pending-effect metadata
   in one store transaction. Do not build a sync queue or external delivery adapter.
3. Return a durable receipt only after successful commit, with typed failure and
   cancellation outcomes that distinguish whether an effect committed.

## Verification and evidence

Use actual-store integration fixtures for a complete pair, pending pair and
metadata-only mark. Interrupt before/after commit and inspect durable rows after
restart. Run with no model installed and assert raw text never appears on disk.

## Stop conditions

Do not acknowledge a merely queued write, save over-window text for later cutting,
or make collection wait for inference. Unmeasured active profile values fail.

## Acceptance

Each successful receipt identifies exactly one durable authorized operation, and
failure cannot leave a partially committed pair or sensitive raw payload.
