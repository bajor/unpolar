---
type: ADR
status: Accepted
supersedes: "0044"
amends: "0028, 0035, 0038, 0042, and 0055 (R1 bundles x and instagram)"
amended_by: "0064 (X canonical domain alias + mobile.x.com; Instagram Home/permalink scope and EmptyText vs Degraded), 0068 (x and instagram live in et/unpolar/unpolar-sites from R1 start via github.com/bajor/unpolar-site-releases)"
---
# ADR-0062: R1 bundles X and Instagram

**Amended on 2026-12-30 (owner authorization during live Safari verification):**
Instagram R1 scope expands to extract expanded post comments alongside post
captions (`reads: ["post captions", "post comments"]`, covering Home feed,
single-post/reel permalinks, `/p/<CODE>/comments`, `/reel/<CODE>/comments`, and
expanded comment modals, verified live on Desktop macOS Safari and Mobile
iPadOS Safari in `@unpolar/sites v1.2.0`). Explore/Profile grids remain idle,
and image/audio/video analysis remains out of scope.

**Amended on 2026-12-10 by [ADR-0068](0068-sites-repository-in-r1-and-github-releases.md):**
`x` and `instagram` live exclusively in `et/unpolar/unpolar-sites` from R1 start and reach `et/unpolar/unpolar` via immutable HTTPS releases on `github.com/bajor/unpolar-site-releases`, never under `features/content-filtering/sites/`.

**Amended on 2026-12-09 by [ADR-0064](0064-architecture-review-hardening.md):**
X declares canonical domain aliasing (`twitter.com` -> `x.com`) and includes
`mobile.x.com`/`www.x.com`; Instagram scopes R1 to Home feed and single-post
permalinks and separates `EmptyText` (skip without `Degraded`) from
`Degraded`; and in R1 both plugins live inside `et/unpolar/unpolar` under
`features/content-filtering/sites/`. The text below is kept as decided then.

## Context

**[user requirement, 2026-12-08 UTC]** The owner asked to ship an Instagram
plugin in R1 alongside x.com. [ADR-0044](0044-r1-bundles-only-x.md) had
limited R1 to X. R1 remains inference only until the mid-2027 milestone
([ADR-0055](0055-inference-only.md)); imported sites,
collection and training keep their later release boundaries.

## Decision

1. R1 bundles both `x` and `instagram`. The
   [site table](../06-plugin-architecture.md#site-plugins) owns their proposed
   hosts and read fields; each plugin's fixtures must confirm them before
   its `plugin.json` becomes the implementation's authoritative declaration.
   **[design choice]** Instagram reads post captions, with no image, audio
   or video analysis. This is the Instagram website in Safari, not the
   native Instagram app.
2. Both plugins live in `et/unpolar/unpolar-sites`, implement `SitePlugin`
   and reach the signed extension through the protected sites pin and
   `content-filtering.sites` entries. The shared host owns inference,
   dim/reveal, settings and scheduling; neither plugin duplicates it.
3. Each site starts on unless the user turned it off, and each requires
   Safari access. Switching one off, denying its access or degrading its
   extraction must leave the other working. Global disablement stops both;
   item identities, pending results and presentation stay site/session bound.
4. Existing R1 cards [045](../r1-delivery/tasks/045-x-extraction-and-identity.md),
   [045a](../r1-delivery/tasks/045a-bundle-x-plugin.md) and
   [050](../r1-delivery/tasks/050-x-lifecycle-failures.md), with their
   follow-ups, cover both plugins. The
   [arrival-rate experiment](../33-r1-experiments.md#336-item-arrival-rate-while-scrolling)
   and [079](../r1-delivery/tasks/079-inference-performance-qualification.md)
   report each site separately. Existing measurements are not evidence for
   Instagram. YouTube remains unscheduled after R1.

## Consequences

**[design choice]** R1 needs a second extractor, its fixtures, independent
Safari permission cases and per-site performance qualification. The
multi-site contract and settings model already support this split; no
imported-site engine or collection path is needed for either bundled plugin.
Keeping X alone or deferring Instagram would fail the owner's requested
scope. Shipping only an imported Instagram document would also depend on a
deferred feature and would not deliver the requested bundled plugin.

## Verification

REL-01 rejects an R1 catalog or sealed payload missing either plugin, even
when its registry was shortened; card 063 and its follow-up qualify that
failure. GEN-01 derives both entries from the pinned package. SITE-01 and
SMK-01 cover independent activation, permission, degradation and stale-result
isolation in card 050. PERF-06 runs bounded-work fixtures for each plugin;
PERF-02 and PERF-10 require separate scroll evidence for each site in card
079. These are planned product/sites checks, not completed implementation
or measurements in this documentation repository.
