---
id: "048"
trail: F
repository: github.com/bajor/unpolar
depends_on: ["047-bdd", "COL-01"]
status: Withdrawn
release: R2
---
# 048. Implement pending-sample completion

**Withdrawn, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): unpolar has no Premium and collects no data in any release, so this card does not run. The following material records the earlier design.

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R2, which ships after R1 and before the owner's talk in June 2027 ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and does not run in R1.

**[design choice]** Complete a pending pair once, with durable ownership and removal precedence.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Pending policy](004-pending-sample-ownership.md)
- [Pair transitions](033-feedback-and-pair-transitions.md)
- [Removal behavior](036-atomic-undo-and-removal.md)

## Deliver

1. Connect eligible viewport events to the approved pending-pair owner, using the
   existing bounded handshake and typed pair/session/operation generations.
2. Commit sample completion through the same redaction, profile and authorization
   path as initial capture. Do not persist candidate text merely to wait for a mark.
3. Handle multiple pending marks, competing fills, reply loss, undo and lifecycle
   exit according to task 004. Preserve an explicit incomplete state when needed.
4. Leave a mark incomplete for good when collection is turned off before its
   sample is filled, also if collection is turned on again
   (REQ-COLLECTION-CHOICE).

## Verification and evidence

Replay a completion, kill the handler around acknowledgment and race fill against
undo/remove-all. Inspect durable state and reopened UI status. Exactly one sample
may remain attached; no later session can steal ownership or complete a removed pair.

## Stop conditions

Do not add a background scheduler, cross-device completion or silent new session
policy. An unfillable pending mark is visible incomplete data, not fabricated success.

## Acceptance

Pending pairs complete at most once under their approved lifecycle, survive reply
loss safely and remain honestly incomplete when completion is no longer permitted.
