---
type: Issue
id: "BMB-R2-01"
trail: R2
release: R2
repository: github.com/bajor/unpolar-architecture
depends_on: ["065a"]
owner_gate: false
status: Deferred
---
# BMB-R2-01. Check Bombadil's Safari support and plan its tests where they fit (R2)

**[user requirement, 2026-12-22 UTC; Deferred to start of R2]**
At the beginning of R2, immediately after R1 completes (`065a`) and alongside
the R2 start gates (`PERF-R2-01`, `POL-R2-01`, `CI-R2-01`, `DEAD-R2-01`,
`ARCH-SYNC-R2-01`), check whether
[Bombadil](https://github.com/antithesishq/bombadil) can drive Safari. If it
can, plan Bombadil tests for the places in this project where they find bugs
the existing tests do not. If it cannot, record the result and stop;
[BMB-R5-01](BMB-R5-01-bombadil-safari-recheck-and-test-plan.md) checks again
at the start of R5. No other card waits for this one.

**[verified]** Bombadil is a property-based testing tool for web and
terminal UIs: a TypeScript specification exports properties, written in a
form of linear temporal logic (`always`, `eventually`, `next`), and action
generators; the tool explores the page and reports states that break a
property ([how it works](https://antithesishq.github.io/bombadil/browser/1.2-how-it-works.html),
[formulas](https://antithesishq.github.io/bombadil/browser/3.4.3-formulas.html)).

## State on 2026-12-22

- **[verified]** Release `v0.9.0` (2026-12-17), MIT license
  ([releases](https://github.com/antithesishq/bombadil/releases)).
- **[verified]** The default driver is the Chrome DevTools Protocol, which
  "limits you to Chrome and Chromium"; WebDriver BiDi adds Firefox and
  Ladybird and is marked experimental
  ([WebDriver BiDi page](https://antithesishq.github.io/bombadil/browser/4.4-running-with-webdriver-bidi.html)).
  The BiDi driver does not yet run fuzzing campaigns or shrink violations
  ([limitations](https://antithesishq.github.io/bombadil/browser/4.4.2-limitations.html)).
- **[verified]** The full manual ([plain-text export](https://antithesishq.github.io/bombadil/browser/bombadil-manual.txt), 2,257
  lines, fetched 2026-12-22) has 0 matches for `Safari`, `WebKit` and
  `safaridriver`; its 7 matches for `extension` are file extensions and
  Chrome match-pattern syntax, not loading a browser extension.
- **[assumption]** Safari support would come through `safaridriver` once it
  speaks enough WebDriver BiDi for Bombadil's driver. Unchecked.

## Read first

- [R2 delivery README](../README.md)
- [Section 22, Apple verification](../../22-apple-verification.md) (XCUITest
  `SMK-01`, `npx e2e` `SMK-02` under
  [ADR-0079](../../adr/0079-local-pre-push-app-e2e-tests-with-npx-e2e.md), the
  fixture route of [020a](../../r1-delivery/tasks/020a-safari-fixture-route.md))
- [Section 33, Stage 2 of the Safari experiment](../../33-r1-experiments.md)
  (switching the extension on cannot be automated)
- [Section 27.3, property-based testing](../../27-functional-core-verification.md#273-mandatory-property-based-testing)
- [Section 6, official platform constraints](../../06-plugin-architecture.md#official-platform-constraints)
- [Section 20.3, gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. **Check support.** Read the current Bombadil manual, release notes and open
   issues, and run Bombadil against a local fixture page in Safari on
   `floor-mac` with `safaridriver`. Record the Bombadil version, Safari
   version, command and result. Safari counts as supported only when a run
   checks a property, reports a seeded violation and needs no change to the
   browser or a test-only build of Safari. A one-time manual setup on
   `floor-mac` is allowed and is no change to the browser: turning on remote
   automation for `safaridriver` and switching the extension on by hand,
   which section 33 records cannot be automated. Also record whether a
   Bombadil session then runs with the project's Safari Web Extension from
   its signed test configuration (020a) active; a run without it covers
   pages only.
2. **If Safari is not supported,** write the evidence into the R2 handoff and
   this card, mark the card Done with the result "not supported" and stop. Do
   not plan Chromium-only tests in place of Safari ones; that needs an owner
   decision.
3. **If Safari is supported,** write a test plan in the R2 handoff (or a new
   section of section 22 when the owner approves it). For each candidate,
   name the repository, the property in plain words, the fixture, the stage
   (local `pre-push` or GitHub Actions) and the failure it catches. Keep only
   candidates where exploring many action orders finds bugs that the
   existing XCUITest, `npx e2e`, Vitest and fast-check tests miss.
   Candidates to judge **[design choice]**:
   - The content script on the fixture host for X and Instagram
     (`github.com/bajor/unpolar`): every post the filter hides always keeps
     a working reveal control, and a revealed post stays revealed while the
     page scrolls, reloads and loads more posts (content always revealable,
     docs/02 section 2.0).
   - Turning a site on and off from the popup during page activity
     (`SITE-01`): a site turned off eventually shows every post unchanged.
   - Site plugins of `github.com/bajor/unpolar-sites` on their fixture pages:
     extraction never throws and never changes the page the user sees
     (imported site documents `080`–`082a` ship in R1 per
     [ADR-0098](../../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)
     and can already be covered when Bombadil supports Safari).
   - Out of scope: SwiftUI screens of the apps (import, model choice),
     because Bombadil tests the DOM; XCUITest stays their tool.
4. Each planned test becomes a card in the backlog of its repository's track,
   with its gate added to [section 20](../../20-enforcement.md) before the
   test is mandatory (AGENTS.md rule 4). This card adds no dependency and no
   gate itself.

## Stop conditions

Do not start before R1 completes (`065a`). Do not
install a Safari Technology Preview, a modified `safaridriver` or a Bombadil
fork to reach a "supported" result; record "not supported" instead. Do not
add Bombadil to any repository in this card.
