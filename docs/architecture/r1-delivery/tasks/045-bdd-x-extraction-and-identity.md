---
id: "045-bdd"
trail: F
repository: github.com/bajor/unpolar-sites
depends_on: []
verifies: "045"
status: Merged
merged_into: "045"
---
# 045-bdd. Behavioral spec for 045: X and Instagram extraction and identity

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `045` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `045`'s PR using Vitest (`@task-045`) rather than as a separate blocking PR.

**[user requirement, 2026-12-08 UTC]** Verify with Vitest behavioral tests that
[045](045-x-extraction-and-identity.md) returns only the bounded
text of the right X or Instagram post with a stable identity, and reports what it
cannot read (`EmptyText` vs `Degraded`) instead of guessing, under the
[inline test protocol](../bdd-follow-ups.md) over synthetic DOM fixtures
under `plugins/x/` and `plugins/instagram/` in `github.com/bajor/unpolar-sites`
([section 20.9](../../20-enforcement.md#209-the-sites-repository)).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 045](045-x-extraction-and-identity.md) and the sources its Read first
  lists

## Behavior checks

Run every check separately for X post text and Instagram post captions.
Every check carries `@task-045` and `@REQ-SITE-CHOICE`.

- **B1.** Given a synthetic fixture of each supported post structure, when
  the plugin extracts each post, then it returns that post's body text and
  identity and nothing from a neighboring post.
- **B2.** Given a post with its author, handle, avatar, timestamp, engagement
  counts, X repost social-context banner (`"<User> reposted"` and `lang="pl"`
  `"<User> przekazał dalej"`), Instagram carousel controls (`1/5`, `Next`/`Dalej`,
  `Previous`/`Wstecz`, `Audio`/`Dźwięk`), and reply target across both `lang="en"`
  and `lang="pl"` DOM fixtures, when it is extracted, then none of them appears
  in the result (excluded via structural/`data-testid`/ARIA roles, never English
  string heuristics); and given an X Quote Tweet, when it is extracted, then
  outer and quoted post body texts are concatenated with `\n---\n` within
  `storage_char_limit` / `item_text_byte_cap`.
- **B3.** Given a post longer than `item_text_byte_cap`, when it is
  extracted, then the returned text holds at most the cap.
- **B4.** Given a post whose representation is missing, and one whose
  representation is ambiguous, when each is extracted, then the plugin
  reports an unsupported outcome, distinct from a supported post whose text
  is empty.
- **B5.** Given a post whose text is edited, and a node the feed recycles for
  a neighboring post, when both are extracted again, then the edit gives a
  new content revision of the same identity, and the recycled node gives the
  neighbor's identity, never the first post's.
- **B6.** Given a supported post, when its presentation anchors are
  requested, then the plugin returns anchors for the host to dim and reveal
  the item and adds no custom DOM element or UI control to the fixture page.

## Architecture checks

- **A1.** Given the commit under test, when the repository's gates run, then
  each plugin imports only the `SitePlugin` contract and no messaging,
  storage or presentation API.
- **A2.** Given each plugin's `plugin.json`, when the `plugin.json` check runs,
  then its match patterns are literal `https` patterns with no wildcard host
  and no `<all_urls>`, and its declared reads name only the site table's
  text fields (SITE-01).
- **A3.** Given two posts with identical text at different places in the
  feed (including an X Repost repeating the same `/status/<id>` URL), when both
  are extracted, then their identities differ, because identity comes from the
  feed placement and session, never from a hash of the text.
- **B7.** Given a manually revealed post on X (`"Show more"` / `"Pokaż więcej"`)
  or Instagram (`"... more"` / `"... więcej"`), including a permalink-less
  Instagram sponsored card keyed via `WeakMap<Element, EphemeralItemId>`, when
  expanding it emits a new `contentRevision` with the same `itemId`, then
  `REQ-REVEAL-PRECEDENCE` keeps the post revealed (never re-dimming it); and
  given non-feed routes (`/i/flow/login`, `/messages`, `/settings`, `/explore`
  on X; `/accounts/*`, `/direct/*`, `/explore`, `/reels/`, `/stories/*` on
  Instagram), when evaluated, then each returns `idle` rather than `Degraded`.

## Seeded deviations

On disposable branches:

- Include the author's handle in the extracted text: B2 fails.
- Fall back to the whole container's text for an ambiguous post: B4 fails.
- Derive the identity from a hash of the text: A3 fails.
- Filter social-context banners or carousel buttons via English literal strings
  only (`lang="pl"` fixture fails), or emit `Degraded` on `/messages` /
  `/direct/*` / `/reels/` non-feed routes: B2/B7 fail.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B7, A1 to A3 and the deviations above.
