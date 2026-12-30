---
type: ADR
status: Proposed
amends: "section 29.9 (the latency budget), section 30.2 active-tab scheduling (the pending queue and the handler rules), section 9 cache identity and lifetime (the cache bound), card 079 (the budget is the owner's, not derived)"
amended_by: "0064 (model load decoupled from per-post timeout, no post-timeout dimming on visible posts, visual boundingClientRect ordering, CFG-01 ConfigurationRevision removed), 0066 (PERF-10 filter counts raised to 3 on iOS/iPadOS and 9 on macOS), 0097 (DecisionSettings moved under Settings -> Advanced with 7 bounded controls, confirmation-gated Reset to defaults, configurable lateDecisionAction, and zero-overhead local Tuning Stats in Sensitive/)"
---
# ADR-0057: Five seconds per post, the newest posts first, and a bounded decision cache

**Amended on 2026-12-09–10 by [ADR-0064](0064-architecture-review-hardening.md), [ADR-0065](0065-single-mobile-floor-device.md), and [ADR-0066](0066-three-ios-nine-macos-questions.md), and on 2026-12-30 by [ADR-0097](0097-r1-advanced-inference-settings-and-local-tuning-stats.md):** model loading is decoupled from per-post admission deadlines (`load_warmup_timeout_ms`, preventing cold-start livelock), late post-timeout decisions default to cache-only without dimming a post already visible past `timeout` (now user-configurable via `lateDecisionAction` under Settings → **Advanced** alongside widened bounds for timeout `1–60 s`, off-screen window `0–20`, lookahead `0–10`, visible cap `1–16`, per-minute post cap `10–120`, cache `0–10,000`, confirmation-gated **Reset to defaults**, and zero-overhead local Tuning Stats), `item_latency_p95_max_ms` measures per-item decode time at R1 defaults, virtualized feeds order by `boundingClientRect.top`, `CFG-01` no longer references withdrawn `ConfigurationRevision`, mobile qualification requires `floor-mobile` (`iPad Air M3` default), and per-domain question caps are `3` on iOS/iPadOS and `9` on macOS. The text below is kept as decided then.

## Context

Card 079 stopped on a missing number: `item_latency_p95_max_ms`, the
longest a decision for one post may take at p95, was `null`, and "the budget
is a product decision, and a measurement alone does not set it". Facts:

- **[measured, M-2026-11-27]** On the floor iPhone one question over a
  256-token state takes 1,339 ms per post in the warm sweep, a fresh
  process per case with the model's pages already resident. At ten
  questions a continuous session settled at 5,728 ms against 3,656 ms warm,
  1.57 times, so one question takes about 2.1 s in a sustained session
  **[computed, assuming the ratio carries over to one question]**. The
  floor Mac asks up to three questions in about 0.95 s **[computed,
  ADR-0045 decision 9]**.
- The pending queue of
  [active-tab scheduling](../30-inference-placement.md#active-tab-scheduling)
  held up to 32 unsent items and, when full, dropped the item furthest from
  the viewport. A post had no deadline: it waited until it was asked or left
  the viewport and the prefetch window.
- The handler keeps a memory-only probability cache keyed by the item, the
  question and the model
  ([section 9](../09-data-architecture.md#cache-identity-and-lifetime)), with
  a 2.0 MB estimate in the product ledger
  ([section 29.4](../29-device-performance.md#294-memory-ledger-and-weight-mapping)),
  but no entry count and no eviction order.

**[user requirement, 2026-12-06]** Reviewing the answers of 2026-12-05 on
the iPad, the owner decided, in Polish: the target is 5 s per post, with a
timeout whose default is 5 s; inference counts only the N posts seen most
recently, a sliding window, and drops older ones that fell out of it; the
queue is finite, at most 10 posts; the app remembers the hash of each post
it asked and whether it was dimmed, for the most recent posts, and checks
that cache first, so a post whose hash matches calls no inference; the
cache is LRU, a reused entry moves to the front, it has a finite number of
entries and takes at most a few MB; the timeout, the window and the cache
size are settings in the app, each with a default and a hard maximum.

## Decision

**Amended 2026-12-07.** The owner's review allows a ready decision to dim
the same visible sighting after its timeout. The timeout still limits
admission, and the 5 s p95 still qualifies the device. Visible posts take
priority. The next off-screen posts may use idle capacity within the same
user-configured window. Settings explains the timeout, window and cache
costs. The current mechanism and PERF-06 cases are in
[section 29.9.1](../29-device-performance.md#2991-per-post-wait-deadline-window-and-decision-cache)
and the [gate catalog](../20-enforcement.md#203-gate-catalog). The decision
and rejection below record the 2026-12-06 design.

**Amended 2026-12-09 [user requirement].** Answering the summary of
2026-12-06, the owner wrote: "niech okno faworyzuje 3 posty poza ekranem,
żeby przewijało się i widziało dim lub nie dim przy przewijaniu od razu, i
jeśli jest wolny inference engine, niech kolejne robi do 10 poza ekranem",
and that every post that went through inference is cached, dimmed or not.
So the nearest 3 posts below the viewport go before visible posts, and
their decisions apply while they are still off screen, so they scroll in
already dimmed or not; the window N now counts posts below the viewport,
up to 10, and those beyond the lookahead use idle capacity only; every
decode enters the cache. This replaces the visible-first order of
2026-12-07 for those 3 posts. The cost: right after a page opens, the
floor iPhone spends about 6.3 s on the lookahead, so the posts on the
first screen miss their 5 s and stay undimmed until seen again, and
whenever posts come into view faster than one per decode the refilling
lookahead goes before undecided visible posts, which expire
**[computed]**.

**Amended again 2026-12-09 [user requirement].** Shown that cost, the
owner wrote: "najpierw licz posty na ekranie i od razu potem trzy kolejne
poza ekranem". So the visible posts go first again, as on 2026-12-07, and
the lookahead of 3 goes right after them, one post at a time, before the
rest of the window, and it is what the governor's first step-down keeps
below the viewport **[design choice]**. The rest of that amendment's
decision stands; its cost no longer holds. The cost now: the
posts below wait for the visible ones, so on the floor iPhone the first
post below is decided about 6.3 s after a page opens, and the third
visible post of a three-post first screen still misses its 5 s
**[computed]**. The title, consequences and verification below, like the
decision, record the design of 2026-12-06.

1. **Five seconds per post [user requirement, 2026-12-06].**
   `item_latency_p95_max_ms` is 5,000 on every required device, for the
   questions a page asks (one on iPhone and iPad, three on the Mac), as the
   per-item p95 of the 300 s scroll session after its first three minutes,
   the sustained state of
   [section 29.9](../29-device-performance.md#299-runtime-governor)
   **[design choice]**. PERF-10 fails a device above it, and the governor's
   latency step-down reads it.
   Card 079 verifies it on the devices instead of deriving it. BUDGET-03
   accepts it citing this record, because it is the owner's target, not a
   measured number.
2. **A deadline per post [user requirement, 2026-12-06; the range is a
   design choice].** A post that has no decision a timeout after it was
   seen stays visible, without a decision, as every failure in this design
   does (fail open). The timeout is 5 s by default, and the user sets it
   from 3 to 30 s in 1 s steps. Below 3 s the floor iPhone, at about 2.1 s
   per post, could decide no post at all.
3. **Only the newest posts [user requirement, 2026-12-06; the minimum is a
   design choice].** The active tab asks only the N posts it saw most
   recently. N is 10 by default and at most 10, and the user can lower it
   to 1. A post seen when N newer ones exist falls out and is not decoded,
   wherever it waits, unless its decode already started or it is seen
   again.
4. **The cache is checked first and bounded [user requirement, 2026-12-06;
   the numbers are design choices].** Before any other check the handler
   looks the post up in the probability cache, and a hit is answered without
   inference. The cache keeps its entries in least-recently-used order: a
   hit moves the entry to the front, and a new entry past the bound evicts
   the entry at the back. One entry is one post asked one question: the
   identity of section 9 (the post's state, the question digest and the
   model tuple) and the calibrated probabilities of the answers, from which
   dim or not follows, so a threshold change still needs no inference. The
   user sets the number of entries from 100 to 10,000, 2,000 by default, and
   the cache also never holds more than the 2.0 MB of its ledger entry,
   whichever bound is lower. **[assumption]** An entry costs at most about
   200 bytes, so 10,000 fit in 2.0 MB; a PERF-01 case with a full cache
   checks it.
5. **Settings on each device [user requirement, 2026-12-06].** The three
   values are `DecisionSettings` of `filter-settings`, kept on each device
   and never synced, because a fitting timeout and window depend on the
   device's speed. A value outside its range cannot be constructed.

The mechanism is in
[section 29.9.1](../29-device-performance.md#2991-per-post-wait-deadline-window-and-decision-cache).

Rejected:

- **No deadline, only the window.** A post at the end of a full window on
  the floor iPhone would wait about 21 s for its decision **[computed]**.
- **One item per native message.** It would meet every deadline without
  the `deferred` rule of 29.9.1, but it gives up the batching that answers
  cached items of a revisit in one message.
- **Present a decision that arrives after the deadline.** A post would dim
  while the user reads it. The late result enters the cache and is used the
  next time the post is seen.
- **A cache bounded only in bytes.** The owner asked for a number of
  entries the user can choose; the byte bound stays as the ledger's hard
  limit.

## Consequences

- `perf/budgets.yaml` sets `item_latency_p95_max_ms` to 5,000 citing this
  record, replaces `scheduler.max_pending_items` with the window, and gains
  the timeout and cache bounds; the floor iPhone's `item_latency_p95_ms`
  budget is 5,000.
- At the computed one-question cost the floor iPhone decides two posts
  within a 5 s deadline while the user scrolls, and a post left on screen
  past its deadline stays undimmed until it is seen again, so a fast scroll
  leaves more posts undimmed than before, by design.
- Cards 040 (the three settings), 072a (the cache and the handler's
  deadline and window checks), 075 (the window and the deadlines in the
  background) and 079 (the verified budget) change; PERF-06 and PERF-10 test
  the new bounds.
- Experiment 33.6 no longer sets the budget; it still measures how fast
  posts arrive while scrolling, which tells how many posts a deadline lets
  through.

## Verification

Gates in [section 20](../20-enforcement.md#203-gate-catalog):

- PERF-10: a required device whose scroll session p95 is above 5,000 ms
  fails.
- PERF-06: in the 200-item fixture feed only the window's newest sightings
  are decoded, a `Window` message follows each change of the newest
  number, an expired or pushed-out item is answered without a decode
  and never presented, a message whose next decode would make a decided
  item late returns the rest `deferred`, and a revisited item is a cache
  hit; LRU tests: a hit moves to the front, eviction leaves from the back at
  the entry or byte bound, and lowering the size evicts at once;
  `DecisionSettings` construction tests accept each range's ends and reject
  one step outside them.
- PERF-01: one case runs with the result cache filled to 10,000 entries,
  which all fit, at most 2.0 MB above the same case with an empty cache.
- CFG-01: `ConfigurationRevision` has no field for `DecisionSettings`.
