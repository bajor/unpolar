---
id: "035"
trail: D
repository: github.com/bajor/unpolar-premium
depends_on: ["034-bdd", "P2-01-bdd"]
status: Deferred
tier: Premium
release: R2-or-later
---
# 035. Implement replay and concurrent-write recovery

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for the release after the owner's talk in June 2027 and does not run in R1.

**[design choice]** Survive process loss without duplicate rows or invented success.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Commit/retry authority](../../07-module-catalog-contracts.md#state-machines-and-side-effect-authority)
- [Recovery properties](../../11-versioning-architecture.md#required-pure-state-properties)
- [Approved identity rule](005-capture-contract-approval.md)

## Deliver

1. Reuse stable operation identity after lost replies; compare repeated payloads
   with the approved no-capture-hashing semantics. Reject identity reuse with changed input.
2. Serialize concurrent app/extension writers with the qualified mechanism and
   handle lock contention, disk-full and protected-data loss explicitly.
3. Recover an interrupted operation without a second payload store, data wipe or
   unbounded automatic retry. Preserve removal authority over old operations.

## Verification and evidence

Kill real participating processes around commit and acknowledgment, replay the
operation and inspect persistent state. Exercise conflicting duplicate input and
bounded retry exhaustion. A successful receipt must survive restart exactly once.

## Stop conditions

Do not switch to wall-clock conflict resolution, silently regenerate operation
IDs, discard corruption evidence or reset the database to make recovery pass.

## Acceptance

Acknowledged operations remain durable, retries are idempotent and concurrent
failures cannot duplicate, falsely acknowledge or resurrect user data.
