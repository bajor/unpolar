---
id: "005"
trail: A
repository: github.com/bajor/unpolar-architecture
depends_on: ["003", "M06"]
owner_gate: true
status: Done
completed_at: 2026-12-18
completed_commit: "283b03b34cfecf5858c9b152a388d01de5f82d8c"
completed_ref: "https://entire.com/gh/bajor/-/trails/99/changes/unpolar-architecture/59"
---
# 005. Inference contract and architecture approval

**[design choice]** Make the R1 specification ready to implement, not measured yet.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Capture window](../../09-data-architecture.md#capture-window)
- [Feedback intent](../../02-product-business-architecture.md#collected-data-filters-and-the-single-feedback-action)
- [Migration rules](../../11-versioning-architecture.md#migration-protocol)

## Deliver

**[2026-12-06, amended 2026-12-10 and 2026-12-11]** Former capture-hashing and
redaction steps (1 and 2) are deferred to R2 Free opt-in collection (`027`–`029`,
[ADR-0055](../../adr/0055-inference-only-until-dss-2027.md),
[ADR-0071](../../adr/0071-r2-custom-model-import-and-free-local-collection-export.md));
in R1 this card delivers steps 3 and 4.

1. *(Deferred to R2 Free)* Capture-time hashing and redaction/cutting order (`027`–`029`).
2. *(Deferred to R2 Free)* Durable capture profile encoding (`027`–`029`).
3. Separate decided R1 inference behavior from R2 Free opt-in collection
   measurements (deferred tasks 027 to 029). Keep R1 statuses and notices
   truthful about local inference only (no collection, sync or export).
4. Record the owner's architecture approval in `github.com/bajor/unpolar-architecture`
   ([HANDOFF.md](../HANDOFF.md) and [README.md](../README.md))
   for product work (`026c` tunes/confirms the locked `storage_char_limit` and
   `30.7` starter defaults in [section 09](../../09-data-architecture.md#capture-window),
   [section 30.7](../../30-inference-placement.md#307-fitness-for-the-task), and
   [budgets.example.yaml](../../specs/budgets.example.yaml); task `008` then syncs
   `architecture.lock.json` into `github.com/bajor/unpolar`). Task P01 populates
   `github.com/bajor/unpolar`; do not infer permission to archive `unpolar-architecture`
   ([ADR-0067](../../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md))
   or publish an external TestFlight beta / App Store release
   ([ADR-0069](../../adr/0069-r1-testflight-beta-and-website-invitations.md)).

## Verification and evidence

Run all architecture documentation checks and compare every R1 contract against
the release matrix. Record decision links and approval identity on the change.
No document edit closes a required device or performance experiment.

## Stop conditions

Without explicit approval, task 008 (via 026c), task 066 (engine contract), and
later product tasks are blocked.
Remaining R1 semantic conflicts must be reported; unrelated R2 findings do
not expand this task.

## Acceptance

The approved R1 contract has no conflicting capture rules, and the next actor has
documented architecture approval for product work.
