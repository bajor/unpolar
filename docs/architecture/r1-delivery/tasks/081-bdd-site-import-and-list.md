---
id: "081-bdd"
trail: J
repository: github.com/bajor/unpolar
depends_on: ["081"]
verifies: "081"
status: Deferred
---
# 081-bdd. Gherkin scenarios for 081: Paste, preview and manage imported sites

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R2, which ships after R1 and before the owner's talk in June 2027 ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and does not run in R1.

**[user requirement, 2026-11-29 UTC]** Show with Gherkin scenarios that the
merged task [081](081-site-import-and-list.md) shows the user exactly what a
pasted document declares before anything is saved, saves it on, and lists
and removes it beside the bundled sites without touching collected rows,
under the [follow-up protocol](../bdd-follow-ups.md), through the
accessibility trees of the containing app and the popup.

## Read first

- [Follow-up protocol](../bdd-follow-ups.md)
- [Task 081](081-site-import-and-list.md) and the sources its Read first lists
- [Importing a site](../../06-plugin-architecture.md#importing-a-site)

## Behavior scenarios

Every scenario carries `@task-081` and `@REQ-IMPORTED-SITES`; B3, B7 and B8
also carry `@REQ-SITE-CHOICE`, B6 `@REQ-INFORMED-CONSENT`, and B9 and B10
`@REQ-USER-FILTERS`.

- **B1.** Given a valid fixture document, when the user pastes it into the
  import screen, then the preview shows its name, every match pattern, every
  selector and its digest, with the statements that the app checked the
  document's format and not where it came from, and that its selectors can
  name any text, including a person's name, which redaction does not always
  remove; nothing is stored before the user confirms.
- **B2.** Given a fixture document that breaks one rule, when it is pasted,
  then the refusal names the field and the limit, no confirmation is offered
  and nothing is stored.
- **B3.** Given a confirmed import, when the user opens the app's site
  settings and the extension popup, then the site is listed in both beside
  the bundled sites, with its switch on and the status line of its Safari
  access, and its removal is offered in the app's Settings.
- **B4.** Given an imported site and fixture collected rows that carry its
  `SiteId`, when the user removes the site, then it is gone from both lists
  and the rows remain on the Collected data screen.
- **B5.** Given the import screen and the imported-site lists, when their
  controls are listed through the accessibility tree, then there is no
  rename, update-from-source, document index, rating or recommendation, and
  nothing is pre-selected.
- **B6.** Given a fresh install, when the agreement summary is shown, then
  it states that the user may add a site by pasting a site document that
  unpolar does not review, reads only the hosts written in it after Safari
  allows them and never fetches or updates, as
  [section 31.5](../../31-privacy-consent-and-legal-notices.md#315-notices-and-consent-before-first-use)
  requires.
- **B7.** Given a confirmed import, when the user turns it off and on again
  in the app's Settings, then both lists show it off and then on, still
  needing Safari's access, and the app makes no Safari access request.
- **B8.** Given an imported site the user turned off and then removed, when
  the user pastes and confirms the same text again, then the site is on,
  because its stored off was removed with it.
- **B9.** Given an imported site whose domain holds a filter, when the user
  removes it, then the confirmation names the filter, and the site and the
  filter go in one configuration revision; with a second saved document on
  that domain, no filter is named and the filter stays.
- **B10.** Given a bundled fixture plugin that supersedes a saved document
  on its domain, with filters for that domain and for one only the document
  named, when the plugin's fixture page loads, then the first covers an item
  there and the second is listed inactive under "No site covers this domain".

## Architecture scenarios

- **A1.** Given a confirmed import, when the files of the imported-site
  revision are inspected, then they are in the App Group container with
  backup exclusion and, on iOS and iPadOS, protection `complete` (PRIV-03,
  REQ-SENSITIVE-BY-DEFAULT).
- **A2.** Given every import path, from pasting through confirming to
  removing, when the app's network traffic is observed, then it makes no
  request; imported site documents never sync ([ADR-0063](../../adr/0063-icloud-syncs-only-collected-data.md), SEC-01).
- **A3.** Given an imported site removed in the app, when the popup is
  opened, then the site is absent there too, because both lists read the one
  imported-site revision in the store and keep no copy.

## Seeded deviations

On disposable branches:

- Store the document when it is pasted, before confirmation: B1 fails.
- Write an off choice for a confirmed import: B3 fails.
- Delete the site's rows when it is removed: B4 fails.
- Ask Safari for access from the app when the site is turned on: B7 fails.
- Keep a removed site's stored off: B8 fails.
- Keep an uncovered domain's filter, or drop a covered one: B9 fails.
- Drop the filters of a superseded document's domains: B10 fails.
- Write the revision outside the App Group container: A1 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B10, A1 to A3 and the deviations above.
