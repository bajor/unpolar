---
id: "036"
trail: D
repository: github.com/bajor/unpolar
depends_on: ["035-bdd", "COL-01"]
status: Withdrawn
release: R2
---
# 036. Implement undo and removal atomically

**Withdrawn, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): unpolar has no Premium and collects no data in any release, so this card does not run. The following material records the earlier design.

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R2, which ships after R1 and before the owner's talk in June 2027 ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and does not run in R1.

**[design choice]** Erasure takes precedence over replay and pending completion.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Approved semantics](002-undo-and-removal-semantics.md)
- [Erasure rules](../../09-data-architecture.md#erasure-retention-and-undo)
- [Versioned recovery](../../11-versioning-architecture.md)

## Deliver

1. Implement undo of the pair, single-row removal and confirmed remove-all through
   the authoritative store transitions, with the approved non-content tombstones.
2. Invalidate pending fills and obsolete operation generations atomically with
   removal. Preserve the other row after a single-row removal where specified.
3. Implement the [retention policy](../../09-data-architecture.md#retention-policy)
   and bounded expiry through the same erasure path, including late fills, policy
   changes and catch-up. Keep it disabled by default; no extension timer or daemon.
4. Update actual projections and local capture FORM-01/properties. Do not add
   cloud deletion or external receipts.
   Update registered FORM-01 inputs and execute the affected MUT-01/FORM-01 CI jobs.

## Verification and evidence

Race deletion with replay, sample fill and two-process capture. Inspect reopened
store and relevant side files for removed payload reachability under the approved
erasure contract. Mutate the deletion-generation guard and show the regression fails.
Cover cutoff equality, default-off, policy disable/extension races, crash recovery
and stale timestamp replay with explicit time inputs. Expiry never resets pair age.

## Stop conditions

Do not promise physical secure erasure from flash/backups beyond observed platform
capabilities, retain text for an append-only log, or remove unrelated rows silently.

## Acceptance

User removal has the approved durable effect and no stale local request can bring
removed content back after interruption, retry or process restart.
