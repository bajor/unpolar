---
id: "004"
trail: A
repository: github.com/bajor/unpolar
depends_on: ["003-bdd", "P2-01-bdd"]
status: Deferred
tier: Premium
release: R2-or-later
---
# 004. Define pending OK-sample ownership

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for the release after the owner's talk in June 2027 and does not run in R1.

**[design choice]** Give each pair one durable owner and one completion policy.

## Read first

- [Agent protocol](../agent-protocol.md)
- [SitePlugin sampling](../../06-plugin-architecture.md#siteplugin-contract)
- [Capture contract](../../07-module-catalog-contracts.md#important-boundaries)
- [F11](../../research/2026-11-14-architecture-review.md#f11-the-pending-ok-sample-has-no-owner)
- [Pure inputs](../../27-functional-core-verification.md#271-pure-transitions-and-explicit-effects)

## Deliver

1. Define who owns pending pairs, candidate eligibility and injected random draws.
   Reconcile pure Swift policy with the browser adapter's transient candidate pool.
2. Decide whether completion is session-scoped. Prefer that simpler policy only
   with owner acceptance; otherwise specify bounded recovery without a background
   orchestrator. Do not silently narrow the current product rule.
3. Cover multiple pending marks, reload/navigation, undo, disablement, lost replies
   and competing fills. State candidate reuse rules and incomplete-row presentation.
4. Update Capture, PAIR-01 and the data-screen states with the same cases.

## Verification and evidence

Supply deterministic traces for an empty pool, several pending marks, duplicate
completion and undo-before-fill. Each yields at most one sample per mark and no
payload resurrection. Document uniform selection from the bounded eligible pool.

## Stop conditions

Do not persist the unmarked candidate pool or add cross-device completion in R1.
An unspecified owner, randomness boundary or session policy blocks task 033.

## Acceptance

Pending and incomplete pairs are implementable with a clear lifecycle, bounded
transient memory and exactly one authoritative completion decision.
