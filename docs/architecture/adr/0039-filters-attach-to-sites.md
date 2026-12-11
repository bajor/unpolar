---
type: ADR
status: Proposed
amends: "0033 (site scope of filters and the active-filter limit)"
amended_by: "0042 (each site owns its filters, asked in its own order) and 0045 (one filter per registrable domain replaces the cap of 10 per site)"
---
# ADR-0039: Filters attach to sites, at most 10 per site

**Amended on 2026-11-29 by [ADR-0042](0042-site-filters-with-answer-choices.md):** a filter now belongs to one site's ordered list instead of being attached to several sites, and each site is asked in its own order; the cap of 10, inference scoped to the page's site and the latency metric are unchanged. **Amended on 2026-11-29 by [ADR-0045](0045-one-filter-per-domain.md):** the cap of 10 per site is replaced by one filter per registrable domain, which the user replaces and never doubles, and the latency metric is recorded at that one filter. The text below is kept as decided then.

## Context

[ADR-0033](0033-user-filters-with-gates.md) made every active filter apply
on every site that is on, rejected per-site scope as "not requested", and
left the active-filter limit, `max_active_filters`, to be derived by the
decision-runtime spike from a per-item latency budget, with a design target
of 10.

Two things changed by 2026-11-27:

1. **[measured]** The floor iPhone, the slowest required device, costs
   4,170 to 4,400 ms per item for ten filters over a 256-token state across
   three fresh processes
   ([M-2026-11-27](../measurements/2026-11-27-floor-iphone/index.md)), about
   `state_prefill + N x 170 ms`. A global set of ten filters at a ~2 s
   per-item target is impossible on that device; deriving the limit from a
   latency budget would land at 4 to 6 filters for the whole product, found
   at the release gate (task 079's stop rule) after the editor UI was built
   around 10.
2. **[user requirement, 2026-11-27]** The owner scoped filters to sites:
   the user adds a website through its plugin, a bundled default the
   project ships or a site document they import
   ([ADR-0028](0028-site-plugins-and-site-choice.md),
   [ADR-0035](0035-imported-site-plugins.md)), and attaches filters to that
   site; a page's inference runs only its own site's filters, and the cap
   is 10 filters per site on iOS and every other platform.

## Decision

**[user requirement, 2026-11-27; design choice where marked]**

1. **Filters attach to sites.** A filter is still one definition owned by
   `filter-settings` (ADR-0033 rules 1, 2 and 5 to 10 are unchanged), and
   the filter revision records, per filter, the `SiteId`s it is attached
   to. A filter can be attached to several sites; detaching it from one
   site stops it there without deleting it. **[design choice]** An
   attachment to a `SiteId` this app version does not know is preserved
   and inactive, like a site preference
   ([section 7](../07-module-catalog-contracts.md#common-contract-vocabulary)).
2. **At most 10 per site.** `max_filters_per_site` is one value in
   `filter_limits` in `perf/budgets.yaml`, and the value is 10. It is a
   product cap the owner set, not a number derived from a latency budget,
   and it is not set by the spike. The file is protected, and FILTER-02
   fails a missing or raised value and the 11th attachment to a site.
   `max_active_filters` is replaced by this cap everywhere it bounded work.
3. **Inference is scoped to the page's site.** `InferencePort` takes the
   page's `SiteId` ([section 7](../07-module-catalog-contracts.md#important-boundaries)
   owns the signature) and asks only the active filters attached to it, in
   the user's order; every rule of
   [30.5](../30-inference-placement.md#305-filters-at-inference) applies
   within that set. The per-item work bound is therefore 10 questions plus
   the state, per page, whatever the user's total filter count.
4. **The cost at the cap is a recorded metric [design choice].** Every
   required device run records `item_latency_p95_ms` at 1, 5 and
   `max_filters_per_site` filters in the task P09 history, and PERF-10
   fails a missing row at the cap and, once the owner sets
   `item_latency_p95_max_ms`, a measured value above it. The latency
   budget stays the owner's decision, informed by
   [33.6](../33-r1-experiments.md#336-item-arrival-rate-while-scrolling);
   the cap does not move to meet it mechanically.

Rejected:

- A filter owned by one site: writing the same question once per site
  duplicates what the user maintains; attachment keeps one definition.
- Deriving the cap from the latency budget (ADR-0033 rule 4): the measured
  floor iPhone makes 10-at-2-s impossible, and the owner chose a fixed
  product cap with a tracked latency metric over a shrinking filter count.
- A per-platform cap: one number, 10, on every platform; the slowest
  device's measured cost is what the metric tracks.

## Consequences

- REQ-USER-FILTERS changes to per-site attachment with the cap; section
  2.0 records the intent. `FilterTransition` gains `AttachFilter` and
  `DetachFilter`; `InferenceRequest` gains `siteId`; `EvaluatePresentation`
  dims only for filters attached to the page's site.
- The spike (30.10) no longer sets a filter count; it still sets the
  envelope and informs `item_latency_p95_max_ms`.
- The user's total filter library is no longer bounded by one page's
  latency: 1,024 saved filters spread over sites cost each page at most
  the cap.
- At the cap the floor iPhone is measured at 4.2 to 4.4 s per item, so at
  ordinary feed speeds many items scroll past undecided (REQ-LOCAL-INFERENCE
  keeps them visible); 33.6 and the owner's latency budget decide what is
  acceptable, and PERF-10 keeps the number visible per device run.
- Backlog cards 072a, 073, 074 and 079 change, and card 073a adds the cap
  and metric gates.

## Verification

Gates FILTER-01, FILTER-02, PERF-01 and PERF-10 in
[section 20](../20-enforcement.md#203-gate-catalog); contracts
`FilterTransition`, `InferencePort` and `EvaluatePresentation` in
[section 7](../07-module-catalog-contracts.md).
