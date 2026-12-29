---
type: Issue
id: "R7-02"
trail: R7-COL
release: R7
repository: github.com/bajor/unpolar
depends_on: ["R7-01"]
status: Deferred
---
# R7-02. R7 opt-in toggle, subtle post-marking icon, random previous OK-post pairing, and active filter snapshot

**[user requirement, 2026-12-26 UTC; Deferred to R7; [ADR-0087](../../adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)]**
Implements the explicit opt-in local collection toggle (`OFF` by default) and
the Safari content-script capture flow: when enabled by the user, a subtle icon
appears on posts so the user can mark disliked posts, capturing each disliked
post paired with a randomly selected earlier unmarked post on the same page
plus a full snapshot of all active filters at that moment.

## Read first

- [Task R7-01](R7-01-r7-local-collection-attribution-and-generalization-design.md)
  and `docs/specs/r5-local-pair-store.schema.json`
- [ADR-0087](../../adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)
- [Section 6: Site plugins and activation](../../06-plugin-architecture.md#activation-on-a-page)
- [Section 9: State window](../../09-data-architecture.md#capture-window)
- [LCOL-01, LEGAL-01, SITE-01, CFG-01 and SEC-01 in the gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. **Explicit per-device opt-in (`LocalCollectionChoice`, `OFF` by default):**
   - Add per-device `LocalCollectionChoice` (`off` by default, never synced
     `CFG-01`) to Settings and update the R7 mandatory agreement/disclosure
     (`LEGAL-01`) explaining plainly that opted-in pairs and filter snapshots
     stay strictly on this device, can reveal political/personal views, and
     never reach the developer.
   - While `LocalCollectionChoice == off` (or while agreement is missing,
     filtering is off, or a site is off): render `0` marking icons, maintain
     `0` in-memory OK-post candidate pool, send `0` capture messages, and
     refuse capture writes in the native handler (`LCOL-01`).
2. **Subtle post-marking icon with undo (Safari Web Extension):**
   - When `LocalCollectionChoice == on` on an active supported site, render a
     small, accessible, non-intrusive icon on each extracted post allowing the
     user to mark a post they dislike (with immediate undo reversing the
     capture).
   - Keep a bounded in-memory ring buffer of earlier posts on the current page
     (bounded strictly in count and by `item_text_byte_cap` /
     `storage_char_limit`, cleared on navigation/disablement, never persisted
     on its own) and track each post's current decision/reveal state so
     eligibility is evaluated **at draw time**: only earlier posts that already
     hold a **final `show` (non-dimmed) decision** and were never dimmed,
     manually revealed, or marked are eligible (`pending`, `dimmed`, and
     manually revealed posts are excluded).
3. **Random previous OK-post pairing + full active filter snapshot:**
   - When the user clicks the icon on a disliked post, filter the ring buffer
     at draw time to earlier posts with a final `show` decision (never
     `pending`, `dimmed`, manually revealed, or previously marked) and randomly
     select **one** as the paired control (`random_previous_ok_post`).
     If no eligible earlier post exists yet on the page (for example, on the
     very first visible post or while earlier posts are still `pending`/dimmed),
     refuse to store an incomplete or self-paired record and show a brief
     non-blocking notice explaining why.
   - In the native handler, atomically attach the current authoritative
     **snapshot of all active filters** on that device/domain (every question,
     2–5 answer choices, hiding answers, and threshold) from `FilterRevision`
     before persisting the pair.

## Verification and acceptance

- Inline behavioral tests (`@task-R7-02`, `@REQ-LOCAL-PAIR-COLLECTION`,
  `@REQ-NO-COLLECTION`, `@REQ-CONFIG-SYNC`):
  - **B1.** With `LocalCollectionChoice == off`, fixture feeds render `0`
    icons, keep `0` candidate entries, and reject seeded native capture writes.
  - **B2.** With `LocalCollectionChoice == on`, marking a disliked post
    captures `(disliked_post, random_previous_ok_post, active_filters_snapshot)`
    bounded by `storage_char_limit`/`item_text_byte_cap`, where eligibility is
    checked at draw time so the control post is strictly an earlier distinct
    post with a final `show` decision (a seeded `pending`-then-`dimmed` race
    fixture and a manually revealed post are both excluded) and the snapshot
    matches every active filter question/answer/threshold; clicking the icon
    before any eligible earlier post exists stores nothing and displays a
    non-blocking notice.
  - **B3.** Pressing undo atomically reverses the pair capture so it never
    appears in the active pair count or export.
  - **B4.** Zero network requests (`SEC-01`) and zero CloudKit activity
    (`CFG-01`).

## Stop conditions

Do not enable collection by default, do not persist unmarked posts outside a
user-triggered pair capture, do not sync captures via iCloud, and do not send
any capture data off-device.
