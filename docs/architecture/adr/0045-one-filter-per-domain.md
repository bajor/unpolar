---
type: ADR
status: Proposed
amends: "0039 (the cap of 10 per site and the latency metric at the cap), 0040 (the merge rules for filters of a removed imported site and the cap after a merge) and 0042 (decision 1, filters owned by a site, and decision 6, the site's order)"
amended_by: "0056 (no filter syncs; a Mac filter holds its questions in FilterRevision), 0060 (decision 8: per-question hiding-set validation and threshold help), 0064 (canonical domain aliasing in plugin.json so twitter.com maps to x.com), 0066 (question count raised to up to 3 on iOS/iPadOS and up to 9 on macOS), and 0098 (removing any site adapter — bundled or imported — preserves domain filters intact under 'No site covers this domain' so users can swap adapters without losing questions)"
---
# ADR-0045: One filter per registrable domain, replaced and never doubled

**Amended on 2026-12-05 (decisions 8 to 10):** on the Mac a domain's filter
held up to three questions; **amended on 2026-12-10 by
[ADR-0066](0066-three-ios-nine-macos-questions.md):** raised to up to **3
questions on iOS/iPadOS** and up to **9 questions on macOS**, all device-local.

**Amended on 2026-12-09 by [ADR-0064](0064-architecture-review-hardening.md):**
a bundled `plugin.json` may declare canonical domain aliasing (e.g.,
`twitter.com` -> `x.com`) so a site like X exposes one filter slot rather
than two.

**Amended on 2026-12-06 by [ADR-0056](0056-filters-stay-on-their-device.md)**
and **[ADR-0063](0063-icloud-syncs-only-collected-data.md):**
no filter syncs, so decision 6's filter merge is gone, and a device's filter
questions (up to 3 on iOS/iPadOS, up to 9 on macOS per ADR-0066) stay in its
`FilterRevision`, without `LocalQuestions`.
The text below is kept as decided then.

## Context

[ADR-0039](0039-filters-attach-to-sites.md) capped filters at 10 per site,
and [ADR-0042](0042-site-filters-with-answer-choices.md) gave each site its
own ordered list of 0 to 10 filters, each one question with 2 to 5 answers.
A site is one plugin, bundled or imported, whose 1 to 4 match patterns each
name a literal host
([section 6](../06-plugin-architecture.md#the-site-document)).

**[user requirement, 2026-11-29]** The owner replaced the cap: "there should
be enforced check to have only one filter per top level domain
www.example.com should have only 1 filter, if you want new filter and have
one - you can replace it, but you cannot have 2 for example.com".

Facts that decide the shape:

- "Top level domain" here means the registrable domain, the public suffix
  plus one label: `www.example.com` and `example.com` are one domain,
  `example.com`, as the owner's example says. The literal top-level domain,
  `com`, would put every `.com` site under one filter.
- **[verified, [list at commit `a41d764`](https://publicsuffix.org/list/public_suffix_list.dat), fetched 2026-11-29]**
  The Public Suffix List names the suffixes, among them `com`, `co.uk` and
  `github.io`, and is published under MPL-2.0. Its test cases
  ([`tests/test_psl.txt`](https://github.com/publicsuffix/list/blob/main/tests/test_psl.txt))
  are dedicated to the public domain, and include `WwW.example.COM` giving
  `example.com`. Counting labels instead of using the list would make
  `bbc.co.uk` and `nhs.co.uk` one domain.
- Two sites can share a domain: patterns are compared by host and path, so a
  document for `example.com/news/*` and another for `example.com/forum/*`
  do not overlap. One site can span domains: the bundled X plugin matches
  `x.com` and `twitter.com`
  ([ADR-0044](0044-r1-bundles-only-x.md)).
- **[measured, [M-2026-11-27](../measurements/2026-11-27-floor-iphone/index.md)]**
  On the floor iPhone one filter over a 256-token state takes 1,339 ms per
  item, against 3,656 to 4,400 ms for ten.

## Decision

**[user requirement, 2026-11-29; design choice where marked]**

1. **A filter belongs to a registrable domain.** The filter revision maps
   each `RegistrableDomain` to at most one filter, so a second filter for a
   domain cannot be constructed. A `RegistrableDomain` is built only from a
   host, lowercased, as the public suffix plus one label under the Public
   Suffix List snapshot the app pins, private section included **[design
   choice]**, so `alice.github.io` and `bob.github.io` are two domains. A
   host that is itself a public suffix, or has no label before one, has no
   registrable domain and cannot be a site pattern's host.
2. **Which filter a page asks.** A page asks the filter of its host's
   domain, when that filter is on and the page's site is on. Every site whose
   patterns name a host of that domain runs that one filter: two sites on
   `example.com` share it, and a site on `x.com` and `twitter.com` has two,
   one per domain. Each site records the domain of each pattern, computed at
   build time for a bundled plugin and at import for a document, with the
   same pinned snapshot.
3. **Replace, never add a second.** `AddFilter` and `AddSuggestion` on a
   domain that holds a filter are rejected, naming that filter. The editor
   offers to replace it, and after the user confirms, naming the filter that
   goes, `ReplaceFilter` removes it and saves the new one, with a new
   `FilterId`, in one revision. A replace that names a filter the domain no
   longer holds is rejected as stale. Editing the domain's filter keeps
   `EditFilter`, which keeps its `FilterId`. ADR-0042's question, answers,
   hiding answers, threshold and digest rules (decisions 2 to 5) are
   unchanged.
4. **No order.** With one filter per domain, the site's order (ADR-0042
   decision 6) and `ReorderFilters` are removed. A covered item names the
   domain's filter.
5. **Coverage changes keep the filter [design choice].** A filter stays with
   its domain whichever plugin serves it. A document that a bundled plugin
   supersedes leaves its domains' filters running on the bundled plugin's
   pages of those domains. A filter whose domain no site of this version
   covers, from a newer device's catalog, a superseded document's other
   hosts or a snapshot update, is kept, inactive, and listed under "No site
   covers this domain", where the user can delete it. Removing an imported
   site removes, in the same revision, the filters of the domains no other
   site covers, after the confirmation names them.
6. **Merge and restore [design choice].** After every other rule of
   [section 9](../09-data-architecture.md#configuration-sync-and-restorable-history),
   a merge that would leave two filters on one domain keeps the one the head
   with the lower revision ID holds; the other goes into a conflict with its
   full definition, and the conflict's action replaces the kept filter. A
   merge and a restore never remove a filter because its domain is
   uncovered, because coverage depends on each device's catalog and the merge
   must give the same revision on every device; such a filter is listed as in
   decision 5.
7. **Cost.** Each item asks at most one question (three on the Mac since
   decision 8), so the per-item work bound
   is one state plus one question. PERF-10 records the per-item p95 with one
   filter on every required device; the owner's
   `item_latency_p95_max_ms` decision is unchanged.

Rejected:

- Keeping filters per site with a cap of 1, and refusing a second site on a
  domain: it blocks a document for `example.com/news/*` beside a plugin for
  `example.com`, and a superseded document's filter would sit beside the
  bundled plugin's on the same domain, two filters for one domain.
- Counting labels instead of the Public Suffix List: it merges every
  `co.uk` site into one domain.
- A domain declared by the site document: an imported document is
  untrusted, and declaring `news.example.com` beside another document's
  `example.com` would give one domain two filters.
- Keeping the cap of 10 as a budget value: one per domain is the shape of
  the revision, so no value can raise it.
- Taking the newest filter in a merge: a revision's time orders nothing
  ([section 9](../09-data-architecture.md#configuration-sync-and-restorable-history)
  rule 3).

## Consequences

- REQ-USER-FILTERS and section 2.0 record one filter per domain and the
  replace. `max_filters_per_site` leaves `perf/budgets.yaml`; FILTER-02
  enforces the shape, the replace and the domain rule.
- In section 7, `FilterTransition` gains `ReplaceFilter` and loses
  `ReorderFilters` and `RemoveSiteFilters`; `AddFilter` and `AddSuggestion`
  name a `RegistrableDomain`; `InferenceRequest` and `EvaluatePresentation`
  take the page's domain.
- The app bundles the Public Suffix List snapshot, which LIC-01 checks like
  any bundled input; a snapshot update is an app release.
- The longest prompt and the storage window are unchanged: one filter has
  the same bound as one of ten.
- At one question per item the floor iPhone is measured at about 1.3 s per
  item at a 256-token state, so items wait less while scrolling than at
  ten filters.
- A user who wants two questions about `example.com` writes one question
  with 2 to 5 answers that covers both, or replaces one with the other.
- The export's filter record names its domain instead of a site and a
  position ([section 32.3](../32-secure-training-model-delivery.md#323-version-1-dataset-and-provider-protocol)).
- Cards 061, 072a, 073, 073a, 074, 075, 079, 081 and 084 change.

## Verification

Gates in [section 20](../20-enforcement.md#203-gate-catalog):

- FILTER-02: a second filter for a domain cannot be constructed; `AddFilter`
  and `AddSuggestion` on a held domain are rejected naming the filter;
  `ReplaceFilter` leaves exactly the new filter, and a stale one is rejected;
  `RegistrableDomain` passes the list's test cases at the pinned snapshot.
- SITE-02: a document whose host is a public suffix is rejected; removing
  an imported site removes the filters of exactly the domains no other site
  covers.
- CFG-01: no merge leaves two filters on one domain, the other is held in a
  conflict, and no merge removes a filter of an uncovered domain.
- PERF-10: the one-filter row is recorded on every required device.
- LIC-01: the bundled snapshot is `approved` in `licenses.yaml`.

Contracts `FilterTransition`, `InferencePort`, `EvaluatePresentation`,
`SiteDocument`, `ImportedSiteTransition` and `ConfigurationMerge` in
[section 7](../07-module-catalog-contracts.md).

## Amendment of 2026-12-05: up to three questions on the Mac

**Amended on 2026-12-07 by [ADR-0060](0060-summed-dim-probability-and-threshold-help.md):** every question uses its own hiding-set construction check and threshold help; one invalid Mac question prevents saving the whole filter revision.

**[user requirement, 2026-12-05]** The owner asked for three questions per
domain on the Mac and one on iPhone and iPad, for iCloud to sync only the
first question, and for an information button that says why on each
platform, and on the Mac that more questions filter more slowly.

8. **Up to three questions on the Mac.** A domain still holds one filter.
   On the Mac that filter can hold up to three questions, each with its own
   2 to 5 answers, hiding answers and threshold. The first question is the
   filter of the `FilterRevision`: the only one synced through iCloud, kept
   in the configuration history and asked on iPhone and iPad. The second and
   third are that Mac's `LocalQuestions`: kept in its App Group, never
   synced, restored or exported, and asked only by that Mac, after the
   first. The filter's active flag switches all of them. An item is covered
   when the gate of any asked question fires, and the dimmed item names the
   filter and that question. Making another question first moves it into
   the synced filter, which keeps its `FilterId`, and the old first becomes
   a local question. Removing the filter on the Mac removes its local
   questions; a replacement or removal that arrives by sync leaves them on
   that Mac, unasked while the domain has no filter, and the editor lists
   them under the domain.
9. **Why the counts differ.** Memory and context do not grow with the
   questions: each continues from a copy of the item's state in the same
   second sequence, and on the floor iPhone 1, 5, 10 and 15 questions
   peaked at 118.69 to 119.00 MB **[measured,
   [M-2026-11-27](../measurements/2026-11-27-floor-iphone/index.md)]**. Time
   does: each question costs 167 to 179 ms on the floor Mac **[measured,
   [M-2026-11-24](../measurements/2026-11-24-decision-runtime-spike/REPORT.md)]**
   and about 260 ms on the floor iPhone **[computed from M-2026-11-27]**.
   With three questions a Mac item over a 256-token state takes about
   0.95 s **[computed]**; iPhone and iPad keep one, at 1,339 ms.
10. **The editor says why.** An information button beside the domain's
    filter explains, on iPhone and iPad, that one question keeps each post's
    wait short and that a Mac may ask up to three, of which only the first
    syncs and runs here; and on the Mac, that up to three questions are
    allowed, that each further question makes filtering slower, about
    170 ms more per post, and that only the first syncs to iPhone and iPad
    through iCloud while the others stay on this Mac (card 074).

Consequences: section 2.0, REQ-USER-FILTERS and REQ-CONFIG-SYNC state the
rule; `LocalQuestions` and its transition join sections 7 and 9; FILTER-01,
FILTER-02 and PERF-10 cover the Mac's three questions; sync, history and
export never carry a local question.

Rejected:

- Three synced filters per domain: iPhone and iPad would hold filters they
  do not ask, and one configuration would dim differently on two devices.
- Three questions on every platform: about 260 ms each on the floor
  iPhone.
- Local questions keyed by `FilterId`: a replacement from another device
  would drop them.
