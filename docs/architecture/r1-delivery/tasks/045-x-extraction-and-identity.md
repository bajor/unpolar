---
id: "045"
trail: F
repository: github.com/bajor/unpolar-sites
depends_on: ["036g", "026c"]
status: Done
completed_at: 2026-12-27
completed_commit: "5969b996fe2667011d73b4fd614e56bad573c145"
completed_ref: "https://entire.com/gh/bajor/-/trails/238/changes/unpolar-sites/8"
---
# 045. Implement X and Instagram text extraction and identity

**[design choice]** Read the approved post representation, not the surrounding page.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Site scope](../../06-plugin-architecture.md#site-plugins)
- [Extraction contract](../../06-plugin-architecture.md#siteplugin-contract)
- [Capture window](../../09-data-architecture.md#capture-window)

## Deliver

1. Implement `plugins/x` and `plugins/instagram` in `github.com/bajor/unpolar-sites`
   through `@unpolar/sites-contract` (`SitePlugin`), each with its own
   protected `plugin.json` and fixture-confirmed approved match/read declarations
   ([ADR-0062](../../adr/0062-r1-bundles-x-and-instagram.md),
   [ADR-0064](../../adr/0064-architecture-review-hardening.md) decision 13,
   [ADR-0068](../../adr/0068-sites-repository-in-r1-and-github-releases.md)):
   - **X:** declare canonical domain alias `twitter.com -> x.com` (exposing one
     filter slot instead of two), match `https://x.com/*`,
     `https://www.x.com/*`, `https://mobile.x.com/*` and `https://twitter.com/*`,
     handle nested Quote Tweets by concatenating outer tweet text and quoted
     tweet text with `\n---\n` within the `storage_char_limit` / `item_text_byte_cap`
     window, handle Reposts/Retweets (excluding the `"<User> reposted"` social-context
     banner from extracted text via structural/`data-testid`/ARIA-role selectors
     — never literal English UI-string heuristics — and disambiguating duplicate
     `/status/<id>` cards in the same feed session so `itemId`s differ), handle
     inline expansion (`"Show more"` / `"Pokaż więcej"`) analogously to Instagram
     `... more` (extracting visible text without auto-clicking network-fetching
     expansion; preserving `REQ-REVEAL-PRECEDENCE` when a manually revealed post
     expands and updates `contentRevision`),
     and explicitly emit `EmptyText` for valid media-only (image/video) posts
     or whitespace/zero-width-only posts after trimming Unicode whitespace and
     zero-width format characters (skip without `Degraded`) vs `Degraded` only
     for structural breakage; extract thread/reply items on `/status/<id>` views
     and embedded link-card/poll text cleanly without pulling neighboring replies
     or social-context chrome; return `idle` (never `Degraded`) on non-feed
     routes (`/i/flow/login`, `/messages`, `/settings`, `/explore`, logged-out
     walls). Include mandatory `lang="pl"` DOM fixtures (`"przekazał dalej"`,
     `"Pokaż więcej"`) alongside `lang="en"`.
   - **Instagram:** scope R1 strictly to Home feed and single-post/reel
     permalinks (non-feed routes `/accounts/*`, `/direct/*`, `/explore`,
     `/reels/`, `/stories/*`, and profile grids stay `idle`, not `Degraded`;
     caption-only limits disclosed), handle obfuscated generated class names,
     truncated `... more` / `... więcej` caption expansions (updating
     `contentRevision` while preserving manual reveals per
     `REQ-REVEAL-PRECEDENCE`), `<a href="/reel/<id>/">` permalinks alongside
     `<a href="/p/...">`, and ad/reel/carousel cards (excluding carousel
     navigation controls such as `1/5` / `Next`/`Dalej`, `Previous`/`Wstecz`,
     `Audio`/`Dźwięk` by structural/ARIA roles rather than English literal
     strings, verified against mandatory `lang="pl"` fixtures), define a
     session-scoped fallback `itemId` via `WeakMap<Element, EphemeralItemId>`
     for feed/sponsored cards lacking an `<a href="/p/...">` or
     `<a href="/reel/...">` permalink (stable across `... more` expansion on the
     same card element, reset on node recycling or container media/card swap,
     never persisted across sessions), and explicitly emit
     `EmptyText` for valid photo/video posts without a caption or whitespace/zero-width-only
     captions after trimming (skip without `Degraded`) vs `Degraded` only for
     structural breakage.
2. Bound body-text extraction before constructing a large string (`BUDGET-04`:
   enforce `storage_char_limit: 1200` and `item_text_byte_cap: 2400` from
   `perf/budgets.yaml` with explicit unit tests). Exclude author, handle,
   avatar, timestamp, engagement and unrelated thread/post fields.
3. Distinguish missing/ambiguous representation from supported empty text. Bind
   snapshots to stable source/session and content revisions without prohibited
   hashes (never hashing raw post text/content into any persisted or logged
   identifier).
4. Supply presentation anchors for the host to dim and reveal the item. The
   public contract exposes no collection controls in any release (`ADR-0081`). Tag Vitest
   tests with `@task-045` and `@REQ-SITE-CHOICE` so `036g`'s `release.json`
   includes them for offline `TRACE-01`. Merging to `main` publishes immutable
   `v1.1.0` (`unpolar-sites-v1.1.0.tgz`, `SHA256SUMS`, `release.json`) to
   `github.com/bajor/unpolar-sites` (`REL-02`); task `045a` pins and
   bundles both plugins in `github.com/bajor/unpolar` — do not advertise an
   incomplete plugin as working.

## Verification and evidence

Run each case separately for X post text (including thread replies) and
Instagram post captions plus expanded post comments (owner-authorized R1
amendment, 2026-12-30, shipped in `@unpolar/sites v1.2.0`, `de21fe6534cf`).

Use a small synthetic corpus of actual supported structural cases (both live
XDS / headerless Instagram layouts and legacy fallbacks), long text, edits, and
recycled nodes. Assert extracted fields/identity and unsupported outcomes.
Check a fixture representation of one item cannot collect a neighboring item.

**Live-site verification (Desktop + Mobile Safari):** Before cutting a
`@unpolar/sites` release, verify both plugins against real logged-in Desktop
macOS Safari and Mobile iPadOS Safari sessions across Home feeds,
thread/permalink views, and expanded comments (confirming `0 Degraded`, `0`
author/chrome leaks, and stable revisions/anchors), while keeping all committed
fixtures strictly synthetic (`HYG-01`).

## Stop conditions

If actual source markup is unsupported or ambiguous, report degraded extraction;
do not widen to whole-page text or add author-based heuristics.

## Acceptance

Both plugins return only the bounded approved item text with correct identity,
and DOM changes cannot silently substitute another item in pending work.
