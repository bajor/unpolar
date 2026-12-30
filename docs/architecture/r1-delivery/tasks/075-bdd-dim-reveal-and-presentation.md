---
id: "075-bdd"
trail: I
repository: github.com/bajor/unpolar
depends_on: []
verifies: "075"
status: Merged
merged_into: "075"
---
# 075-bdd. Behavioral spec for 075: Dim and reveal under the user's control

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `075` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `075`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that
[075](075-dim-reveal-and-presentation.md) dims a covered item naming its
page domain's filter and covering question on both mobile and macOS
([ADR-0066](../../adr/0066-three-ios-nine-macos-questions.md)), keeps every
covered item revealable, never dims without a current decision and takes work
only from the active tab, under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 075](075-dim-reveal-and-presentation.md) and the sources its Read
  first lists

## Behavior checks

Every behavioral check carries `@task-075`; B1 to B4 also carry
`@REQ-REVEAL-PRECEDENCE`, B5, B7 and B8 `@REQ-EFFICIENCY`, B9 and B13
`@REQ-USER-FILTERS`, and B13 also carries `@REQ-AGENCY`.

- **B1.** Given an item covered by a named filter and question on an X or
  Instagram fixture page (ADR-0062, ADR-0066), when the page shows it, then it
  is dimmed with that filter's and question's name and a reveal control; when
  a virtualized DOM container is recycled for a new `itemId` or
  `contentRevision`, dimming is stripped synchronously via `WeakMap`, and under
  default `lateDecisionAction == keepVisibleCacheOnly` a late post-timeout
  decision is cached without dimming a post already visible past `timeoutMs`
  (ADR-0064 decisions 5 and 12; ADR-0097).
- **B2.** Given a dimmed item, when the user reveals it and reloads the page
  within the session, then it stays revealed; when revealed in a Safari
  Private Browsing tab (`incognito === true`) and that tab closes (`tabs.onRemoved`),
  then its `(incognito, tabId, origin)` LRU entries are purged and never leak to
  normal tabs or new private tabs.
- **B3.** Given an item whose decision is missing, stale or unavailable,
  when the page shows it, then it is not dimmed.
- **B4.** Given a presentation command for an older generation that arrives
  after a newer one, when the content script receives it, then it is
  dropped, and a later reveal or site disable is not overridden.
- **B5.** Given two tabs in one window and a second window, when tabs and
  windows are activated in turn, then a fake native bridge receives items
  only from the focused window's active tab while its page is visible, and
  never more than `max_outstanding_per_activation` messages of the current
  activation or `max_outstanding_total` in all.
- **B6.** Given onboarding and Settings, when they are opened, then they show
  the R1 AI notice truthfully describing local on-device inference (no
  collection wording, since no release collects; if mobile qualification ever failed, R1 ships
  macOS only per ADR-0064 decision 15).
- **B7.** Given tab A active with two messages outstanding, when the user
  activates tab B and then A again before they are answered, then their
  replies present nothing and none of their items is retried, because they
  carry the earlier activation token.
- **B8.** Given the same switches replayed against the handler with a fake
  `DecisionEngine` at the pinned package's boundary, when it serves them,
  then no waiting item of the earlier activation reaches the engine, the
  item running at the switch is decoded once and later served from the
  cache, and a cached item is answered without waiting for the executor.
- **B9.** Given fixture pages on `x.com` (with alias `twitter.com -> x.com`)
  and `instagram.com`, each canonical domain with its own active filter that
  covers the same synthetic item, when each page shows it, then `x.com` and
  `twitter.com` use the single `x.com` filter while `instagram.com` uses its
  own filter (ADR-0062, ADR-0064 decision 13).
- **B10.** Given a virtualized feed of items ordered by
  `boundingClientRect.top` with configurable `maxVisibleItems`,
  `lookaheadItems`, and `windowItems` from `DecisionSettings`, when the
  scheduler runs at R1 defaults (`maxVisible = 16`, `lookahead = 3`,
  `window = 10`), then visible items dispatch first, followed one-by-one by the
  `min(lookaheadItems, windowItems, mountedBelowCount)` lookahead items and
  then idle prefetch up to `windowItems` (cancelling off-window queued items);
  an off-screen pre-computed decision applies on scroll-in without a second
  native query while incrementing `prefetchedEnteredViewportDelta` piggybacked
  on the next existing `ItemBatch`/`Window` message; and changing
  `DecisionSettings` propagates via `updateWaitSettings` (`@unit`).
- **B11.** Given a dimmed item whose native timeout clock has `remainingMs`
  still pending when the tab goes invisible and later returns, when timeout
  expiry or pause-state deferral runs, then background tracks reveal state in
  MV3 `browser.storage.session` across tab/service-worker restarts and treats
  `deferred` expiry without silently leaving stale dim state (`@integration`).
- **B12.** Given a previously dimmed and cached item whose `DomainFilter`,
  site enablement, `decisionSettingsRevision`, or `modelGeneration` bumps the
  5-field `combined effective revision`, when the page receives `reEvaluateCached` / `clearDim`
  from background, then stale dim overlays clear immediately and items
  re-evaluate under the new revision (`@unit`).
- **B13.** Given dimmed items on an active site when its last filter is disabled
  or deleted (`activeQuestions -> 0`), when the combined revision refreshes, then
  `stopAndReveal` clears all dimming immediately; given a filter edit bumping
  `filterRevision` with both dimmed and manually revealed items on screen, when
  `reClassify` runs, then it dispatches `revealAll` while preserving manual
  reveals in `browser.storage.session`; and given an invalidated extension
  context, clicking Reveal removes dim synchronously and triggers `revealAll`
  (`@REQ-USER-FILTERS`, `@REQ-AGENCY`).
- **B14.** Given `DecisionSettings` v2 overrides ([ADR-0097](../../adr/0097-r1-advanced-inference-settings-and-local-tuning-stats.md)):
  (a) with `lateDecisionAction == dimWhenReady`, an in-flight decision
  completing past `timeoutMs` dims the post if its sighting ID, generation,
  effective revision, and non-revealed state stay current (still refusing to
  dim a manually revealed or stale-generation post); (b) with `windowItems = 0`,
  zero off-screen items are observed or dispatched; (c) when native returns
  `UndecidedReason.capReached`, background does not retry or spin-loop within
  the sighting (`@REQ-EFFICIENCY`, `@unit`).

## Architecture checks

- **A1.** Given the extension's content script and background code, when
  FILTER-01's lint runs, then no comparison of a probability with a
  threshold exists there, so the TypeScript side applies commands and
  decides nothing ([section 5.3](../../05-monorepo.md#53-layout)).
- **A2.** Given a dimmed item, when its site is turned off in the popup,
  then its dimmed content is revealed at once (REQ-SITE-CHOICE).

## Seeded deviations

On disposable branches:

- Hide a covered item without a reveal control: B1 fails.
- Dim an item whose decision is stale: B3 fails.
- Apply presentation commands without checking their generation: B4 fails.
- Accept item messages from a tab that is not active: B5 fails.
- Apply a reply whose tab is active again under a newer token: B7 fails.
- Decode the waiting items of an earlier activation: B8 fails.
- Name the `x.com` filter on an `instagram.com` page or fail to alias `twitter.com` to `x.com`: B9 fails.
- Enqueue off-window items beyond `window = 10` without cancellation, skip
  `visible -> lookahead(3) -> idle(window=10)` ordering, re-query on scroll-in,
  or ignore `updateWaitSettings`: B10 fails.
- Lose revealed-item state across service-worker restart or ignore `remainingMs`/`deferred`: B11 fails.
- Keep stale dim overlays when the 5-field `combined effective revision` advances: B12 fails.
- Leave dimmed items visible only after manual reveal or fail to clear dimming via `stopAndReveal` when `activeQuestions -> 0`: B13 fails.

- Requeue or spin-loop on `UndecidedReason.capReached`, dispatch off-screen
  work when `windowItems == 0`, or ignore `lateDecisionAction == dimWhenReady`
  (or bypass manual-reveal/generation guards under it): B14 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B14, A1, A2 and the deviations above. B8 checks task 072a's handler rules,
which have no observation point before this task sends activation tokens.
