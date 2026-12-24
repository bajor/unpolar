---
id: "046-bdd"
trail: F
repository: github.com/bajor/unpolar
depends_on: ["046"]
verifies: "046"
status: Withdrawn
release: R2
---
# 046-bdd. Gherkin scenarios for 046: Minus and undo controls

**Withdrawn, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): unpolar has no Premium and collects no data in any release, so this card does not run. The following material records the earlier design.

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R2, which ships after R1 and before the owner's talk in June 2027 ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and does not run in R1.

**[user requirement, 2026-11-29 UTC]** Show with Gherkin scenarios that the
merged task [046](046-minus-and-undo-controls.md) gives each item one
accessible minus and undo interaction bound to the right item, reports only
the outcome the store confirmed, and adds no other feedback control, under
the [follow-up protocol](../bdd-follow-ups.md). Journeys drive Safari and the
extension through the accessibility tree on task 020a's fixture route.

## Read first

- [Follow-up protocol](../bdd-follow-ups.md)
- [Task 046](046-minus-and-undo-controls.md) and the sources its Read first
  lists

## Behavior scenarios

Every scenario carries `@task-046`; B1, B3, B5 and A1 also carry
`@REQ-MINUS-UNDO`, and B7 `@REQ-COLLECTION-CHOICE`.

- **B1.** Given X on and a synthetic post, when the user activates its minus
  control with the keyboard, and in another run with VoiceOver, then one
  capture for that post's identity and revision is stored, and the control
  shows it saved only after the durable receipt.
- **B2.** Given a fake bridge that answers late, fails, or never answers a
  capture, when the user activates minus, then the control shows pending
  until a receipt arrives, shows failed on the failure and never shows saved
  without a durable receipt; a metadata-only receipt is shown as
  metadata-only.
- **B3.** Given a repeated activation, and a retry after a lost reply, when
  the receipts arrive, then the store holds one operation for the post.
- **B4.** Given a late reply that arrives after the post's node was recycled
  for another post, when it is applied, then only the original post's status
  changes.
- **B5.** Given a saved mark, when the user activates undo, then the store's
  pair removal runs, and a store query returns neither the mark nor its
  sample.
- **B6.** Given an active page, when the site is turned off, then every minus
  and undo control is removed, and every post stays visible and unchanged.
- **B7.** Given X on and the collection choice `unanswered`, and separately
  `off`, when a feed loads, then no post offers a minus control; and given
  a saved mark, when the user turns collection off, then the minus and undo
  controls are removed and a store query still returns the mark.

## Architecture scenarios

- **A1.** Given a fixture page with controls, when the accessibility tree is
  read, then each item offers minus and, after a mark, undo, and no plus,
  category, label, confidence or training control.
- **A2.** Given the messages the controls send, when the fake bridge decodes
  them with the `shared/contracts` schemas, then each is a typed capture or
  removal message that CON-01's fixtures accept.
- **A3.** Given no model installed, when the user marks and undoes a post
  against the fake bridge, then both complete, and the bridge receives no
  inference request.

## Seeded deviations

On disposable branches:

- Show saved while the request is only queued: B2 fails.
- Give a retry a new operation identity: B3 fails.
- Make undo hide the mark without the removal command: B5 fails.
- Leave the controls on the page after the site is turned off: B6 fails.
- Render the minus control while collection is `unanswered`: B7 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B7, A1 to A3 and the deviations above.
