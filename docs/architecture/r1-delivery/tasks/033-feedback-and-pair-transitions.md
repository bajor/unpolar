---
id: "033"
trail: D
repository: github.com/bajor/unpolar-premium
depends_on: ["032-bdd", "P2-01-bdd"]
status: Deferred
tier: Premium
release: R2-or-later
---
# 033. Implement pure feedback and pair transitions

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for the release after the owner's talk in June 2027 and does not run in R1.

**[design choice]** Represent valid local capture states explicitly and verify them.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Feedback contracts](../../07-module-catalog-contracts.md#important-boundaries)
- [Pure transitions](../../27-functional-core-verification.md#271-pure-transitions-and-explicit-effects)
- [Pending ownership](004-pending-sample-ownership.md)
- [Local FORM-01 scope](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Model mark, pending sample, complete pair, metadata-only result and removal
   using validated values/sum types. Keep source/session, pair and operation IDs distinct.
2. Implement pure transitions with explicit time, IDs, random draws, current consent
   and generations. Rejection leaves prior state unchanged with no unauthorized effect.
3. Add the real local-capture TLA+ model and corresponding implementation properties,
   including `RetentionTransition` and its final policy/erasure-generation checks,
   using task 025's qualified checker. Exclude sync, model and training state machines.
   Register this model with the generated FORM-01 job and the real transition
   targets with applicable MUT-01 jobs; demonstrate failure through CI, not only locally.

## Verification and evidence

Generate duplicate, reordered, pending-fill and undo-before-mark sequences. Check
one-sample authority, immutable inputs and stale-effect denial. Remove a critical
guard in an isolated candidate and retain the replayable property/formal counterexample.

## Stop conditions

Unsettled pair/removal semantics block the transition, not an extra boolean flag.
No rhetoric labels, category assignment or training eligibility computation enters R1.

## Acceptance

The implemented local state machine and bounded formal model preserve the same
approved invariants across meaningful generated interleavings.
