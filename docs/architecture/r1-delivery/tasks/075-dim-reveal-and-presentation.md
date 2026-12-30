---
id: "075"
trail: I
repository: github.com/bajor/unpolar
depends_on: ["074", "050"]
status: Planned
---
# 075. Dim and reveal under the user's control

**[design choice]** Dimming is a suggestion the user can always undo, and an undecided item stays visible.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Release scope](../../25-roadmap.md#254-releases-after-bootstrap) and [ADR-0034](../../adr/0034-inference-ships-in-r1.md)
- [Shared design](../../30-inference-placement.md#302-shared-design)
- [Plugin activation](../../06-plugin-architecture.md#activation-on-a-page)
- [Privacy notices](../../31-privacy-consent-and-legal-notices.md)

## Deliver

1. Send generation-bound presentation commands from the policy to the content
   script, scheduled by the
   [active-tab scheduler](../../30-inference-placement.md#active-tab-scheduling):
   only the foreground active tab submits, through its bounded queue, and a
   reply of an earlier activation token is discarded. Piggyback the compact
   `Window` snapshot (visually ordered by `boundingClientRect.top`) inside
   every `ItemBatch` (splitting any outbound batch before serialized JSON
   exceeds `native_batch.max_bytes` = `32,768 B`, even if item count is `<= 8`).
   Send up to `maxVisibleItems` visible sightings first; then, when
   `windowItems > 0`, one post at a time, one per message, and only when no
   visible work waits or runs, the nearest `min(lookaheadItems, windowItems)`
   posts below the viewport, and the next posts below, up to `windowItems`,
   only when that work is idle too (sending zero off-screen items when
   `windowItems == 0`). Piggyback `prefetchedEnteredViewportDelta` on existing
   `ItemBatch`/`Window` messages (zero extra native messages; bind any pending
   local delta to the `decisionSettingsRevision` under which it was observed
   and discard it whenever `decisionSettingsRevision` advances on any refresh
   action — `updateWaitSettings`, `reEvaluateCached`, `reClassify`, or
   `stopAndReveal` — so pre-reset deltas cannot leak into a new stats
   generation). Send each
   sighting's ID and relative `remainingMs` deadline (up to `timeoutMs`,
   enforced in the background script and converted to `ContinuousClock.Instant`
   in Swift; decoupled from cold-start `Warmup(token)` so visible items still
   in the viewport when cold `Warmup` completes receive a fresh `timeoutMs`
   decision window while the popup shows `Warming up`
   (`SiteStatus.Paused(warmingUp)`) during warmup), treat `UndecidedReason.capReached`
   and `UndecidedReason.lateCacheOnly` as non-retriable fail-open outcomes
   (zero retry spin-loops), default mobile `ItemBatch` responses to returning
   all ready cache hits plus at most one uncached decode (`deferred` for
   remaining eligible items in the batch so ready items never wait past
   `timeoutMs` behind a second decode), apply a decision for a post below the
   viewport as soon as it arrives (so the post scrolls in dimmed or not),
   enforce `lateDecisionAction` (under default `keepVisibleCacheOnly`, cache
   late post-timeout decisions without dimming a post already visible past
   `timeoutMs`; under `dimWhenReady`, allow late in-flight completion to dim
   while sighting ID, generation, effective revision, and manual-reveal
   precedence stay current per
   [ADR-0097](../../adr/0097-r1-advanced-inference-settings-and-local-tuning-stats.md)),
   and synchronously strip dimming via `WeakMap`
   whenever a recycled DOM container's `itemId` or `contentRevision` changes
   or whenever the content script catches `Extension context invalidated` / a
   dropped background channel (`fail-open`,
   [section 29.9.1](../../29-device-performance.md#2991-per-post-wait-deadline-window-and-decision-cache),
   [ADR-0064](../../adr/0064-architecture-review-hardening.md)), synchronously strip
   dimming on Reveal click **before** sending fire-and-forget `RevealItem`
   (falling back to `revealAll` if `Extension context invalidated` occurs when
   the user disables the extension mid-session), and persist
   manual reveals across same-session page reloads in a bounded per-tab/per-origin
   LRU of opaque `(incognito, tabId, origin, siteId, itemId)` keys routed via `RevealItem` /
   `GetRevealedItems` through the background script into `browser.storage.session`
   (MV3 `TRUSTED_CONTEXTS` only — never accessed directly from the content
   script; zero raw text; because Safari uses `spanning` Private Browsing,
   partition by `(sender.tab.incognito, sender.tab.id, origin)` and purge closed/incognito
   tab entries in `tabs.onRemoved`,
   [section 6](../../06-plugin-architecture.md#activation-on-a-page)). Show both
   the covering filter domain name (`RegistrableDomain`) and the covering
   question name (`QuestionDefinition.question`) via `PresentationCommand`
   (`action: dim | clearDim | revealAll`), localize reveal/label strings in
   `_locales/{en,pl}/messages.json`, and require `event.stopPropagation()` +
   `event.preventDefault()` on Reveal button `pointerdown`/`click`/`keydown`
   handlers so X's `<article>` React handler does not navigate to `/status/<id>`. Add ESLint `FILTER-01` lint rules to
   `make check` banning any TypeScript probability-vs-threshold comparison.
2. Upgrade task 042's page refresh handshake to the **combined effective
   revision** `(preferencesRevision, consentRevision, filterRevision,
   decisionSettingsRevision, modelGeneration)` using monotonic `previousRevision + 1`
   on reset (no `resetEpoch`), triggered on `visibilitychange`,
   `windows.onFocusChanged`, `tabs.onActivated` and `window.focus` (ADR-0064
   decision 12), executing explicit transitions (`stopAndReveal` — also emitted
   immediately whenever `activeQuestions` for that domain drops to `0` so stale
   dimming clears on last-filter disable/removal —
   `reEvaluateCached` — prompting content scripts to re-submit visible items
   for `dim` or `clearDim` commands while checking the session Reveal set
   before re-dimming any item per `REQ-REVEAL-PRECEDENCE` (and emitting
   `clearDim` fail-open without silently decoding whenever `cacheEntries == 0`
   or an item is absent from cache so no obsolete dim remains) — `reClassify` —
   synchronously dispatching `revealAll` while preserving manual reveals in
   `browser.storage.session` before re-sending visible items under the new
   `filterRevision` so timed-out or removed-filter posts never stay dimmed —
   `updateWaitSettings`) from
   [section 6](../../06-plugin-architecture.md#activation-on-a-page).

## Verification and evidence

Journeys on **both X and Instagram** ([ADR-0062](../../adr/0062-r1-bundles-x-and-instagram.md)):
an item covered by a named filter, revealed, and still revealed after a
reload within the session; live site switching from popup and app; disabling
or removing the last filter (`activeQuestions -> 0`) immediately clearing stale
dimming (`stopAndReveal`); `reClassify` running `revealAll` without erasing
manual reveals so timed-out posts never remain dimmed; recycled
DOM containers immediately cleared; an undecided, `EmptyText` or unavailable
item is never dimmed. PERF-06 counts the native messages per fixture.

## Stop conditions

Never hide an item without a way to reveal it, and never dim while a decision is missing, stale or unavailable.

## Acceptance

Covered items are dimmed with their reason and can be revealed, and nothing is hidden without a decision.
