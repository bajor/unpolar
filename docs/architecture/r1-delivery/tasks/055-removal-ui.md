---
id: "055"
trail: G
repository: github.com/bajor/unpolar
depends_on: ["054-bdd", "COL-01"]
status: Withdrawn
release: R2
---
# 055. Implement row removal and remove-all UI

**Withdrawn, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): unpolar has no Premium and collects no data in any release, so this card does not run. The following material records the earlier design.

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R2, which ships after R1 and before the owner's talk in June 2027 ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and does not run in R1.

**[design choice]** UI deletion invokes the already verified native removal authority.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Removal contract](002-undo-and-removal-semantics.md)
- [Native commands](036-atomic-undo-and-removal.md)
- [Collected-data controls](../../31-privacy-consent-and-legal-notices.md#317-collected-data-see-remove-and-count)

## Deliver

1. Add accessible single-row/selection removal as specified, plus confirmed remove-all,
   using the existing feature commands and current expected generations.
2. Report durable completion/failure accurately, preserve the required other row
   after single-row removal and explain the resulting incomplete pair.
3. Connect withdrawal's approved deletion offer to the same command; do not create
   UI-specific erasure logic, another agreement or exclude-but-retain action.
4. Add the default-off retention choice and editable day count from
   [section 31.7](../../31-privacy-consent-and-legal-notices.md#317-collected-data-see-remove-and-count).
   Confirm destructive policy changes and show pending expiry without promising
   exact background execution. Disabling retention never restores erased rows.

## Verification and evidence

Run app journeys that remove one row, cancel/confirm remove-all and relaunch after
completion. Race a pending sample/retry with removal and inspect actual reopened
storage. Check accessibility and failure feedback without repeating every store unit test.

## Stop conditions

Optimistic disappearance is not proof of erasure. Do not claim success after a
queued command or clear unrelated records when one row was selected.

## Acceptance

The user controls durable removal from the real data screen, sees truthful outcomes
and cannot restore deleted content accidentally through late operations.
