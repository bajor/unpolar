---
id: "046"
trail: F
repository: github.com/bajor/unpolar
depends_on: ["045a-bdd", "COL-01"]
status: Withdrawn
release: R2
---
# 046. Implement accessible minus and undo controls

**Withdrawn, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): unpolar has no Premium and collects no data in any release, so this card does not run. The following material records the earlier design.

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R2, which ships after R1 and before the owner's talk in June 2027 ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and does not run in R1.

**[design choice]** Feedback is a local preference operation, never annotation.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Only feedback action](../../02-product-business-architecture.md#collected-data-filters-and-the-single-feedback-action)
- [SitePlugin lifecycle](../../06-plugin-architecture.md#siteplugin-contract)
- [Durable receipt](034-durable-capture-transaction.md)

## Deliver

1. Render one minus/undo interaction, only with active Premium access and the collection choice `on`
   (REQ-COLLECTION-CHOICE), bound to the item's stable identity and page
   revision, using the typed capture/removal commands and existing bridge.
2. Preserve operation identity through repeat activation/retry. Report pending,
   durable saved, metadata-only and failed outcomes truthfully.
3. Keep keyboard and assistive-technology access intact and remove controls on
   deactivation. Do not dim, blur or delete site content in R1.

## Verification and evidence

Assert observable keyboard/assistive actions, durable acknowledgment handling,
duplicate activation and late replies after node reuse. Check undo calls the same
authoritative pair removal, not a visual-only toggle. Avoid color/structure assertions.

## Stop conditions

No plus button, rhetoric category correction, manual label, confidence control or
training trigger belongs here. A transport queue is not a successful saved state.

## Acceptance

The user can mark and undo the correct item accessibly, with accurate durable
status and no duplicate operation or inference-dependent presentation, and sees
no minus control without active Premium access or while collection is not on.
