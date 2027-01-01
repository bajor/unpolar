---
id: "041-bdd"
trail: E
repository: github.com/bajor/unpolar
depends_on: []
verifies: "041"
status: Merged
merged_into: "041"
---
# 041-bdd. Behavioral spec for 041: Agreement and withdrawal UI

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `041` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `041`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that the
merged task [041](041-agreement-and-withdrawal-ui.md) presents one agreement
bound to the packaged documents, and that nothing reads or filters under missing,
declined, outdated or withdrawn authorization, under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 041](041-agreement-and-withdrawal-ui.md) and the sources its Read
  first lists
- [Agreement flow](../../31-privacy-consent-and-legal-notices.md#315-notices-and-consent-before-first-use)

## Behavior checks

Every behavioral check carries `@task-041` and `@REQ-INFORMED-CONSENT`, B8 also
`@REQ-SITE-CHOICE`, and B10 `@REQ-SENSITIVE-BY-DEFAULT`, `@REQ-NO-COLLECTION`
and `@REQ-FREE`. (Earlier B11 to B13 collection-choice and collected-row
deletion scenarios are withdrawn for R1–R6: R1–R6 store no browsed or marked
content, [ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
[ADR-0087](../../adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md).) Journeys drive the app through the accessibility
tree and read authorization from the extension's native handler.

- **B1.** Given a fresh install, when the app opens, then it shows exactly
  one agreement with its full texts, its summary and one acceptance control
  that is not ticked, and the extension reports every site
  `Paused(agreementMissing)`.
- **B2.** Given the user declines, when the extension asks for
  authorization, then it is refused.
- **B3.** Given the user accepts, when the consent record is read, then it
  names the exact digests of the packaged documents.
- **B4.** Given a packaged document whose version changed, when the app
  opens, then the agreement is shown again and extension reading/filtering
  stays refused until the user accepts it.
- **B5.** Given an accepted agreement and saved local filters/settings, when
  the user withdraws in the app, then subsequent native handler `beginRequest`
  calls refuse reading/filtering immediately, already-dimmed open Safari pages
  reveal on Safari foreground/focus/visibility refresh, and local
  filters/settings are not silently erased.
- **B6.** Given the onboarding, when its site list and texts are read, then
  every site is on, no text claims anonymity, and no control exists for, and
  no wording offers or announces, collection, marks, OK samples, redaction,
  personal models, model import/rollback, exports, iCloud sync or Premium
  (while accurately describing R1's user-pasted declarative site documents
  per [ADR-0098](../../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md);
  ADR-0064 decision 15, ADR-0081).
- **B7.** *(Moved to task `041a`)* Local-settings/filter reset reachability on
  withdrawn or outdated agreement is verified directly inside `041a`.
- **B8.** Given the onboarding over a fixture catalog of two sites, when the
  user turns one off and continues, then the extension reports it `Off`
  with the other's switch still on, and the Safari access guidance names
  only the site left on.
- **B9.** Given the packaged summary in both English and Polish under
  `platform/apple/shared/legal/`, when its sites bullet is read, then it
  says that every supported site, including one an update adds, is on until
  the user turns it off, and that a site turned off stays off.
- **B10.** Given the packaged English and Polish legal texts (`Privacy Policy`,
  `Terms of Use`, `AI Notice`, plain-language summary) under
  `platform/apple/shared/legal/`, when each is read, then each states that
  this R1 release collects no user data and has no paid features, account, or
  subscription, and that sites, filters and every other setting stay on the
  device where they were set and never sync through iCloud; none describes
  collection, redaction, exports, iCloud sync or paid features as present in
  R1 ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
  [ADR-0064](../../adr/0064-architecture-review-hardening.md),
  [ADR-0088](../../adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)).

## Architecture checks

- **A1.** Given both English and Polish packaged legal documents under
  `platform/apple/shared/legal/`, when their SHA-256 digests are compared with
  those the agreement binds, then both languages exist, describe no R2
  feature and no paid feature, and match exact bound digests (LEGAL-01).
- **A2.** Given the commit under test, when DEP-01 runs, then the screens
  compose the consent transitions of task 032 and define no second consent
  state.
- **A3.** Given each agreement screen, when its accessibility tree is read,
  then every document and the acceptance control are labeled and reachable.

## Seeded deviations

On disposable branches:

- Show the acceptance control ticked: B1 fails.
- Bind acceptance to a version without its digests: B3 fails.
- Erase local filters silently on withdrawal: B5 fails.
- Keep the onboarding's off on screen without committing it: B8 fails.
- Package a summary whose sites bullet says every site starts off: B9 fails.
- Package a summary that omits the statement that this R1 release collects
  nothing and has no paid features, or that offers iCloud sync, collection or
  a paid feature in R1: B10 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B6, B8 to B10, A1 to A3 and the deviations above. Task 062 audits the completed legal
behavior later; these scenarios assert authorization and consent identity,
not styling.
