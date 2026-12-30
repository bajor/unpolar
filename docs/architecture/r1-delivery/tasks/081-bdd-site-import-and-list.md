---
id: "081-bdd"
trail: J
repository: github.com/bajor/unpolar
depends_on: ["081"]
verifies: "081"
status: Merged
---
# 081-bdd. Inline behavioral specs for 081: Paste, preview and manage primitive sites, Restore defaults, `(i)` AI instructions and `URL-01`

**Promoted to R1 and merged inline, 2026-12-30** ([ADR-0064](../../adr/0064-architecture-review-hardening.md), [ADR-0098](../../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)):
implemented directly inside card `081`'s PR via native Swift Testing `@Test` and Python `URL-01` tests.

**[user requirement, 2026-11-29 UTC]** Show with Gherkin scenarios that the
merged task [081](081-site-import-and-list.md) shows the user exactly what a
pasted document declares before anything is saved, saves it on, and lists
and removes it beside the bundled sites, under the [follow-up protocol](../bdd-follow-ups.md), through the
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
  name any text on the page, including a person's name; nothing is stored
  before the user confirms.
- **B2.** Given a fixture document that breaks one rule, when it is pasted,
  then the refusal names the field and the limit, no confirmation is offered
  and nothing is stored.
- **B3.** Given a confirmed import, when the user opens the app's site
  settings and the extension popup, then the site is listed in both beside
  the bundled sites, with its switch on and the status line of its Safari
  access, and its removal is offered in the app's Settings.
- **B4.** Given an imported site, when the user removes the site, then it is
  gone from both lists and no copy of its document remains in the store.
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
- **B9.** Given an active bundled site (`X`) or imported site whose domain
  holds a filter, when the user removes that site, then the site is gone from
  the list (and its domain is free for a replacement import) while the domain's
  saved filter questions stay intact (inactive until another adapter covers
  that domain).
- **B10.** Given bundled `X` removed and replaced by a pasted `x.com` document
  alongside a non-colliding `example.com` imported document, when the user taps
  **Restore defaults**, then the confirmation names the `x.com` imported
  document to be replaced; canceling keeps everything unchanged, and confirming
  restores bundled `X` (On), removes only the colliding `x.com` document, and
  preserves both `example.com` and all domain filters.
- **B11.** Given the Import Site screen in `en` and `pl`, when the user opens
  the `(i)` sheet and taps **Copy AI instructions**, then the localized prompt
  is copied to the clipboard with zero network calls (`SEC-01`) and zero user
  data (`REQ-NO-COLLECTION`), includes setup and one-per-domain guidance, and
  `tools/repo check-ai-instruction-urls` (`URL-01`) passes on `urls.json` and
  rejects unpinned `blob/main/` URLs, stale lock pins, uncataloged URLs, and
  fake-HTTP `404`/broken `#anchor` failures.

## Architecture scenarios

- **A1.** Given a confirmed import, when the files of the imported-site
  revision are inspected, then they are in the App Group container with
  backup exclusion and, on iOS and iPadOS, protection `complete` (PRIV-03,
  REQ-SENSITIVE-BY-DEFAULT).
- **A2.** Given every import path, from pasting through confirming to
  removing, when the app's network traffic is observed, then it makes no
  request; imported site documents never sync (REQ-CONFIG-SYNC, SEC-01).
- **A3.** Given an imported site removed in the app, when the popup is
  opened, then the site is absent there too, because both lists read the one
  imported-site revision in the store and keep no copy.

## Seeded deviations

On disposable branches:

- Store the document when it is pasted, before confirmation: B1 fails.
- Write an off choice for a confirmed import: B3 fails.
- Keep a copy of the document when it is removed: B4 fails.
- Ask Safari for access from the app when the site is turned on: B7 fails.
- Keep a removed site's stored off: B8 fails.
- Delete or mutate a domain's saved filter when removing its site adapter: B9 fails.
- Drop non-colliding imported sites or domain filters on Restore defaults, or skip confirming colliding imports: B10 fails.
- Accept an unpinned `blob/main/` URL or stale lock ref in `URL-01`, or emit network calls on Copy AI instructions: B11 fails.
- Write the revision outside the App Group container: A1 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B10, A1 to A3 and the deviations above.
