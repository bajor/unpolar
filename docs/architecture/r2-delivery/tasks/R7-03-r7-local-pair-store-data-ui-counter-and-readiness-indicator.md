---
type: Issue
id: "R7-03"
trail: R7-COL
release: R7
repository: github.com/bajor/unpolar
depends_on: ["R7-02"]
status: Deferred
---
# R7-03. R7 bounded local pair store (`N` pairs), Data Collection UI, progress counter, and fine-tuning readiness indicator

**[user requirement, 2026-12-26 UTC; Deferred to R7; [ADR-0087](../../adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)]**
Builds the durable, bounded App Group `Sensitive/` storage for up to `N`
captured pairs and the native **Data Collection** screen (visible only to the
user) showing collected progress, a highlighted fine-tuning readiness indicator
once `count >= M_min`, full pair inspection, and single/bulk deletion.

## Read first

- [Task R7-01](R7-01-r7-local-collection-attribution-and-generalization-design.md)
  and [Task R7-02](R7-02-r7-opt-in-dislike-icon-random-pair-and-filter-snapshot.md)
- [ADR-0087](../../adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)
- [Section 9: Data, privacy and explicit state ownership](../../09-data-architecture.md)
- [PRIV-03, LCOL-01, CFG-01 and STYLE-01 in the gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. **Bounded local pair store (`N` pairs, App Group `Sensitive/`):**
   - Persist captured `(disliked_post, random_previous_ok_post,
     active_filters_snapshot)` pairs as atomic revisioned files in App Group
     `Sensitive/` (`NSFileProtectionComplete` on iOS/iPadOS,
     `isExcludedFromBackup = true` on all platforms, `PRIV-03`, no SQLite WAL
     in the extension handler).
   - Enforce the `R7-01` hard cap `N` deterministically (zero unbounded disk
     growth), support atomic undo, single-pair deletion, and clear-all reset,
     and ensure stored pair types have no printable debug/log description so
     user text never leaks into diagnostics (`SEC-01`, `PRIV-03`).
2. **Data Collection UI (iOS/iPadOS and macOS, localized `en` and `pl`):**
   - Visible **only to the user** inside the containing app's Settings:
     - Displays the opt-in collection switch (`R7-02`), current collected
       complete-pair count (`count`), readiness target (`M_min`), and storage
       cap (`N`).
     - Displays a prominent, accessible **fine-tuning readiness indicator**
       (highlighted status badge/banner) that stays inactive below `M_min` and
       **lights up clearly once `count >= M_min`**, explaining that the user
       now has enough pairs to export locally and fine-tune a personal dense
       model on their own machine (off-app, with local models only).
     - Lists saved pairs with full inspection (disliked post, paired random
       previous post, captured active filter snapshot, timestamp/domain) plus
       one-tap delete per pair and a confirmed "Delete all collected pairs"
       action.
     - Turning collection off stops new captures immediately while preserving
       existing local pairs (and offering to delete them).

## Verification and acceptance

- Inline behavioral tests (`@task-R7-03`, `@REQ-LOCAL-PAIR-COLLECTION`,
  `@REQ-SENSITIVE-BY-DEFAULT`, `@REQ-NO-COLLECTION`):
  - **B1.** Below `M_min` pairs, the UI shows exact `count / M_min` progress
    and keeps the readiness indicator off; adding the `M_min`-th complete pair
    lights up the readiness indicator; deleting a pair below `M_min` turns it
    off again.
  - **B2.** Adding pairs at cap `N` enforces the `R7-01` cap rule without
    exceeding `N` stored pairs or corrupting existing revisions.
  - **B3.** Single-pair delete and "Delete all collected pairs" remove every
    targeted record from App Group `Sensitive/` immediately; `PRIV-03` checks
    confirm `NSFileProtectionComplete`, backup exclusion, and zero log leaks.
  - **B4.** Zero network requests (`SEC-01`) and zero iCloud sync (`CFG-01`).

## Stop conditions

Do not exceed cap `N`, do not store pairs outside App Group `Sensitive/`, do
not log captured post text or filter snapshots, and do not add cloud sync.
