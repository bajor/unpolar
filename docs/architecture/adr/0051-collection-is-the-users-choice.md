---
type: ADR
status: Superseded
amends: "0041 (item 5: the minus control and its OK sample work on every site that is on)"
amended_by: "0055 (deferred until after the mid-2027 milestone), 0058 (Premium only, R2 or later), 0063 (decision 4: the collection choice is per device and never syncs), 0071 (collection choice is free for everyone in R2)"
superseded_by: "0081 (no collection in any release)"
---
# ADR-0051: Collecting marks is the user's choice

**Amended on 2026-12-09 by [ADR-0063](0063-icloud-syncs-only-collected-data.md):** the collection choice is per device and never syncs, which replaces decision 4. The text below is kept as decided then.

**Amended on 2026-12-06 UTC by [ADR-0058](0058-premium-collection-and-training.md):**
collection and fine-tuning are Premium-only product features in R2 or later.
Earlier free collection/self-hosted product scope and Premium-after-R2 timing
below are historical; other decisions stand.

## Context

Until 2026-12-01 every user who accepted the agreement collected: each site
that is on showed the minus control, kept a list of scrolled-past items for
OK samples and stored what the user marked
([section 2.0](../02-product-business-architecture.md#collected-data-filters-and-the-single-feedback-action),
[ADR-0041](0041-sites-on-by-default.md) item 5). Collected rows exist only to
train a personal model later, which ships in R2
([ADR-0049](0049-training-ships-in-r2.md)). A user who only wants to filter
with a starting model gets no use from them, and they are data that can
reveal political opinions (REQ-SENSITIVE-BY-DEFAULT).

**[user requirement, 2026-12-01]** The owner made collection a choice in R1.
A user who does not collect has no minus control, uses the model as it is,
writes and edits their filters as before, and does not fine-tune. On the
same day the owner chose that onboarding asks with neither answer selected,
that the choice syncs with the configuration, and that turning collection
off keeps the rows already collected and offers to remove them.

## Decision

**[user requirement, 2026-12-01; design choice where marked]**

1. **One choice with three values [design choice].** `UserPreferences` holds
   `CollectionChoice`: `unanswered`, `on` or `off`. A fresh install is
   `unanswered`. A user changes it only with `SetCollection(on | off)`; a
   merge of different answers ends it `off`, and a configuration erasure
   returns it to `unanswered`
   ([section 7](../07-module-catalog-contracts.md#important-boundaries)).
   `unanswered` and `off` collect nothing.
2. **The app asks while there is no answer.** After the agreement,
   onboarding asks whether unpolar should collect what the user marks, with
   neither answer selected, before it shows the sites; it asks again at the
   next launch after a configuration erasure, and shows an answer already
   synced from another device instead of asking
   ([section 31.5](../31-privacy-consent-and-legal-notices.md#315-notices-and-consent-before-first-use)
   item 6). Settings shows the switch from then on.
3. **No collection means no collection path on the page.** While the choice
   is not `on`, a plugin shows no minus control and keeps no scrolled-past
   list, and the native write boundary refuses a capture. Reading,
   inference and dimming do not depend on the choice. A plugin with no work,
   collection not `on` and no active filter it can ask, reads nothing
   ([section 6](../06-plugin-architecture.md#activation-on-a-page)).
4. **It syncs as a switch.** The choice is part of the configuration
   (REQ-CONFIG-SYNC). Two devices that answered differently before they
   synced end `off`, by the existing rule for switches
   ([section 9](../09-data-architecture.md#configuration-sync-and-restorable-history)).
5. **Turning it off keeps the data.** The rows already collected stay on the
   Collected data screen under the retention policy, and the confirmation of
   the switch offers, in the same step, to remove every collected row, as
   the screen's remove-everything action does
   ([section 31.7](../31-privacy-consent-and-legal-notices.md#317-collected-data-see-remove-and-count)).
   It does not offer to erase filters or sites, so the choice ends `off`.

## Consequences

- REQ-COLLECTION-CHOICE is the rule's one home; REQ-MINUS-UNDO,
  REQ-CONFIG-SYNC and REQ-DATA-VISIBILITY refer to it.
- PAIR-01, CFG-01 and LEGAL-01 test it
  ([section 20](../20-enforcement.md#203-gate-catalog)), and R1 cards 038 to
  043, 046, 048, 074 and 084 deliver it.
- A user who never collects has nothing to export in R2. They can still
  import a model they trained elsewhere (REQ-USER-MODELS).
- A restore keeps the current choice [design choice], so restoring an
  earlier configuration to recover a filter never starts or stops
  collection, as a restore never changes which model runs.

## Alternatives

- **Collection on by default with an off switch.** It keeps today's
  behavior, but it collects sensitive data from users who never chose it.
- **Collection off by default.** Private, but few users would find the
  switch, so personal training would rarely have data.
- **A boolean setting.** It cannot tell a user who has not answered from one
  who said no, so onboarding could not know whether to ask.
- **One choice per device.** A Mac could keep collecting after the user
  turned collection off on the iPhone.
- **Delete the rows when collection is turned off.** Deleting is
  irreversible; offering it in the same confirmation gives the user the same
  result in one step without surprising anyone who meant to pause.
