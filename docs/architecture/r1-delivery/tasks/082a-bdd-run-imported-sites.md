---
id: "082a-bdd"
trail: J
repository: github.com/bajor/unpolar
depends_on: ["082a"]
verifies: "082a"
status: Deferred
release: R5
---
# 082a-bdd. Gherkin scenarios for 082a: Run imported sites through the pinned engine

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R5 (gated by `BYOM-01`, after R2 and the owner's June 2027 talk, or earlier if R2 finishes ahead of schedule; [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md)), and does not run in R1, R2 or R3.

**[user requirement, 2026-11-29 UTC]** Show with Gherkin scenarios that the
merged task [082a](082a-run-imported-sites.md) runs an imported site through
the bundled plugins' host only while it is on and granted, for no broader
pattern than its document declares, and apart from X's activation, decisions
and failures, under the [follow-up protocol](../bdd-follow-ups.md).

## Read first

- [Follow-up protocol](../bdd-follow-ups.md)
- [Task 082a](082a-run-imported-sites.md) and the sources its Read first
  lists
- [Activation on a page](../../06-plugin-architecture.md#activation-on-a-page)

## Behavior scenarios

Every scenario carries `@task-082a` and `@REQ-IMPORTED-SITES`; B2, B4 and
B8 also carry `@REQ-SITE-CHOICE`, B1 `@REQ-REVEAL-PRECEDENCE`, and B7
`@REQ-USER-FILTERS`.

- **B1.** Given an imported fixture document that is on and granted, with an
  active fixture filter of its site, when its fixture page loads, then an
  item the filter covers is dimmed with the filter's name, and revealing it
  shows the item.
- **B2.** Given the same imported site turned off, when its fixture page
  loads a 200-item feed, then no unpolar content script is registered for
  it, no item is extracted, no native message is sent and no unpolar control
  appears.
- **B3.** Given an imported site that is on and a bundled plugin's fixture
  page with the same item text, when an item of each is extracted, then the
  bounded text sent to inference is the same for both (BUDGET-04).
- **B4.** Given a confirmed import that is on and `NeedsSafariAccess`, when
  the user presses its Allow button in the popup, and in another run turns
  it off and on there, then each handler asks Safari for exactly that
  document's patterns; when access is denied, the site stays
  `NeedsSafariAccess` with its switch on and the engine is not registered.
- **B5.** Given an imported document whose rule matches nothing on its
  fixture page, beside an open X page, when both load, then the imported
  site shows `Degraded` and dims nothing while X keeps filtering; with X's
  markup broken instead, X shows `Degraded` and the imported site filters.
- **B6.** Given the engine registered for an imported site that is on, when
  Safari restarts, then the registration survives, and a site turned off
  before the restart stays unregistered (`@device`).
- **B7.** Given a filter for X's domain and another for the imported site's
  domain, with fixture pages of both open, when items of each are decided,
  then each item is asked only its own domain's filter and each
  decision-cache key names its own site.
- **B8.** Given X on with the imported site off, then the reverse, then all
  filtering off, with fixture pages of both open in several tabs, when each
  change is made in the popup or the app, then it reaches the open tabs, and
  a site that is off reads nothing and shows no control.

## Architecture scenarios

- **A1.** Given the commit under test, when DEP-01 runs, then only the
  `content-filtering` host imports the site-document engine, and only from
  the sites package at the pinned tag.
- **A2.** Given the built extension, when PERF-04 measures it, then the
  engine's content script is within its own byte cap.
- **A3.** Given a fixture diff that moves the sites pin, when the
  protected-path policy check runs on it, then it reports the pin as
  protected, so the build waits for a maintainer (POL-01, PKG-01).
- **A4.** Given the built extension and app, when SITE-02's lint and build
  inspection run, then they find no `eval`, `new Function`, `Blob` or
  `data:` script URL, no `scripting.executeScript` with imported text and no
  dynamic import of stored text.
- **A5.** Given B5's failing imported page and decided items on both sites,
  when the pages close and the extension's storage and diagnostics are
  searched, then no item of the failing page was extracted by any extractor,
  and no raw text of either site remains outside the decision cache (SEC-01).

## Seeded deviations

On disposable branches:

- Register the engine for an imported site that is off: B2 fails.
- Bound the imported site's text differently from a bundled plugin's: B3 fails.
- Request the manifest's whole optional host pattern: B4 fails.
- Turn the site off when Safari's prompt is declined: B4 fails.
- Treat the engine's `Degraded` report as a healthy page: B5 fails.
- Ask X's filter on the imported site's items: B7 fails.
- Pause all filtering when one site degrades: B5 fails.
- Fall back to a generic extractor for a broken site: A5 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B8, A1 to A5 and the deviations above; B5, B7, B8 and A5 carry card 053's
isolation checks.
