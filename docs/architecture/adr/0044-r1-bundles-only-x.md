---
type: ADR
status: Superseded
superseded_by: "0062"
amends: "0028 (the first plugins are x, then youtube, both in R1), 0035 (the bundled sites in R1), 0038 (X, YouTube and the document engine ship in R1) and 0042 (its two-site examples)"
---
# ADR-0044: R1 bundles only the X plugin

**Superseded on 2026-12-08 by [ADR-0062](0062-r1-bundles-x-and-instagram.md):**
R1 bundles X and Instagram. The text below records the earlier decision.

## Context

[ADR-0028](0028-site-plugins-and-site-choice.md) named `x`, then `youtube`,
as the bundled plugins of R1, and
[ADR-0038](0038-site-plugins-repository.md) put both in the R1 scope of
`et/unpolar/unpolar-sites`. The R1 backlog planned YouTube titles, YouTube
comments, bundling the YouTube plugin and X/YouTube isolation as cards 051,
051a, 052 and 053.

**[user requirement, 2026-11-29]** The owner asked that R1 plan no YouTube
filtering and plan the x.com filter only.

## Decision

1. **One bundled plugin in R1 [user requirement].** The `sites` entry of
   `content-filtering` lists one plugin for R1, `x`, which matches
   `https://x.com/*` and `https://twitter.com/*` and reads post text.
   `plugins/youtube` is not written, pinned or bundled for R1, and no R1 card
   plans it.
2. **YouTube is a later site [design choice].** No release is scheduled for
   it. When one is, it is added the way
   [section 6](../06-plugin-architecture.md#site-plugins) adds any later
   site: its own `plugin.json`, fixtures and journeys, and one protected
   `sites` entry.
3. **The R1 contracts stay multi-site [design choice].** Per-site switches,
   the generated site catalog, filters per `SiteId`, imported sites and the
   on-by-default rule of [ADR-0041](0041-sites-on-by-default.md) are
   unchanged. In R1 every site besides X is an imported one.
4. **Isolation is proved between X and an imported site [design choice].**
   The checks of card 053 (independent switches, global disablement, one
   site degraded while the other works, no sample crossing sites) move to
   card 082a, the first card in which two sites run in the same build.

Rejected:

- **Keep YouTube in R1 as an optional last group.** The owner asked R1 to
  plan X only, and an R1 card would still feed R1 release evidence
  (tasks 059 and 063).
- **Schedule YouTube in R3.** R3's scope is export and training
  ([ADR-0043](0043-icloud-sync-ships-in-r1.md) moved sync into R1), and the
  owner named no release for YouTube, so this ADR schedules none.

## Consequences

- The release matrix, section 6's plugin table and the R1 backlog list `x`
  as the only bundled plugin of R1. R1 holds at most 33 sites, 1 bundled and
  32 imported ([section 18](../18-risks-and-unknowns.md)).
- Checks that used X and YouTube as two sites use X and a second site: a
  fixture catalog site in the FILTER-02 property tests (cards 073 and 073a),
  because those run before imported sites exist, and an imported site in
  CFG-01's first scenario. SITE-01's default cases run on X alone. The merge
  cap example in
  [section 9](../09-data-architecture.md#configuration-sync-and-restorable-history)
  uses x.com, and the journeys of cards 074 and 075 run on X.
- [Section 33.6](../33-r1-experiments.md#336-item-arrival-rate-while-scrolling)
  measures the arrival rate on X only.
- Cards 051, 051a, 052 and 053 are removed. Card 054 waits for 050 instead
  of 053, and card 080 for 045 instead of 052.
- The site-document engine follows the contract the X plugin establishes.
  The reason [ADR-0035](0035-imported-site-plugins.md) gives for keeping
  bundled plugins in code, virtualized items and site-specific identity,
  holds for X alone.
- Measurement records that mention YouTube describe what was planned when
  they ran and are not changed.

## Verification

REL-01 in [section 20](../20-enforcement.md#203-gate-catalog) rejects a
bundled plugin whose `sites` entry is not scheduled for the release being
built, and `sites` is a protected field
([section 20.4](../20-enforcement.md#204-protected-paths)), so adding
`youtube` to R1 needs a maintainer-approved change. GEN-01 regenerates the
catalog and manifest from that entry.
