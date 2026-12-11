---
id: "001"
trail: A
repository: github.com/bajor/unpolar-architecture
depends_on: []
status: Done
completed_at: 2026-12-11
completed_commit: "555b00a14ab0b1ed711d4247cd265188291d8b8d"
completed_ref: "https://github.com/bajor/unpolar-architecture/commit/555b00a14ab0b1ed711d4247cd265188291d8b8d"
---
# 001. Define the executable R1 delivery contract

**[design choice]** Define what an agent must prove, without changing product intent.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Release scope](../../25-roadmap.md#254-releases-after-bootstrap)
- [Gate applicability](../../20-enforcement.md#203-gate-catalog)
- [Module registry](../../05-monorepo.md#54-module-registry)

## Deliver

1. Map each delivered R1 requirement portion to its owner, observable acceptance
   case and existing gate. Keep requirement definitions only in docs/02.
2. Specify bootstrap gate introduction: a check precedes its consuming feature;
   partial foundation builds do not claim full R1 readiness. Final release checks
   require the complete R1 scope even when an omitted module would select no tests.
3. Reconcile the bootstrap and R1 areas across
   [section 25](../../25-roadmap.md#254-releases-after-bootstrap) and
   [section 02](../../02-product-business-architecture.md#stable-requirement-references)
   (updating those canonical tables in place inside `github.com/bajor/unpolar-architecture`,
   keeping Group A specification cards `001`–`005` and `026c` here and synced into
   `github.com/bajor/unpolar` via `architecture.lock.json` in task `008` per
   [ADR-0067](../../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md)). State
   which checks need real targets or physical canaries before they can run.
   Task P01 owns the connected, protected foundation merge in `github.com/bajor/unpolar`,
   and this task's verification runs under `verify-unpolar-architecture`.
4. Clarify R1-only UI states, defaults, performance cases and legal wording; full
   V1 examples must not cause export, training, collection, import or sync
   dependencies to enter R1, and R1's inference stays limited to the scheduled
   prebuilt defaults ([ADR-0034](../../adr/0034-inference-ships-in-r1.md), [ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)).
5. Apply [ADR-0058](../../adr/0058-premium-collection-and-training.md)
   *(amended 2026-12-11 by [ADR-0071](../../adr/0071-r2-custom-model-import-and-free-local-collection-export.md))*:
   collection, sync, local self-export, and BYOM are deferred to Free R2
   (`COL-01`/`BYOM-01`), while all Premium managed cloud training and billing
   move to R3 or later (`P2-01`). No kept R1 card can build their public
   product implementation.
6. Apply [ADR-0055](../../adr/0055-inference-only-until-dss-2027.md) and
   [ADR-0064](../../adr/0064-architecture-review-hardening.md): keep deferred
   collection, redaction, imported sites, model import and sync out of R1, and
   use the model-independent UTF-8 byte / Unicode character state window
   (`storage_char_limit`, `item_text_byte_cap`) locked in task 026c.

## Verification and evidence

- Check Markdown links, REQ references and every R1 acceptance-to-task mapping.
- Walk an early skeleton build and a final release through the selection policy;
  demonstrate why neither an empty suite nor a missing R1 capability can pass.
- Record unresolved decisions and measurement gates rather than guessed outcomes.

## Stop conditions

Do not invent requirements, interpret incomplete coverage as complete, or weaken
release enforcement to solve a bootstrap ordering problem.

## Acceptance

One coherent R1 contract identifies every obligation, task, gate and prerequisite,
with no R2 implementation required to reach R1, and with the inference scope of
group I kept separate from the collection contract.
