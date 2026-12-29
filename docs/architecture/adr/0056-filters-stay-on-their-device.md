---
type: ADR
status: Proposed
amends: "0040 (filters leave the synced configuration and its history), 0043 (sync carries no filter), 0045 (decisions 6, 8 and 10: no filter merge, and a Mac's three questions are one local filter), section 2.0 and REQ-USER-FILTERS, REQ-CONFIG-SYNC"
amended_by: "0059, 0063 (no setting or imported site document syncs in any release), 0064, and 0066 (up to 3 questions on iOS/iPadOS and up to 9 on macOS)"
---
# ADR-0056: Filters stay on the device that runs them

**Amended on 2026-12-07 and 2026-12-09 by [ADR-0059](0059-r2-capture-sync-and-free-model-import.md)
and [ADR-0063](0063-icloud-syncs-only-collected-data.md):** decision 3's
remaining sync of `UserPreferences` and imported site documents was also
withdrawn; no setting syncs in any release, and CloudKit carries only R2+
Premium collected data. The text below is kept as decided then.

**Amended on 2026-12-10 by [ADR-0066](0066-three-ios-nine-macos-questions.md):**
question counts per domain filter are raised from 1/3 to **up to 3 on iOS and
iPadOS** and **up to 9 on macOS** (`AddQuestion` rejects a 4th on iOS/iPadOS
and a 10th on macOS).

## Context

Since [ADR-0040](0040-configuration-sync-and-history.md) a domain's filter
was part of the configuration that iCloud syncs and keeps in a
100-revision history, and since the amendment of
[ADR-0045](0045-one-filter-per-domain.md) on 2026-12-05 a Mac filter could
hold three questions, of which only the first synced and ran on iPhone and
iPad. [ADR-0055](0055-inference-only.md) deferred iCloud sync
until after the mid-2027 milestone, so R1 already keeps each device's filters on that
device; the synced filter stayed the recorded intent for the release after
the mid-2027 milestone.

Facts that decide it:

- **[measured, M-2026-11-24]** The Mac runs stock `basal-omni-pico` and
  iPhone and iPad run `pico-t`, the same weights with 40,000 of its 248,320
  tokens. The two split the same text into different pieces, and on the
  fixture prompts their calibrated probabilities differ by up to 0.320 in
  Polish and 0.384 in English
  ([section 8.10](../08-ml-architecture.md#810-one-training-derived-ios-model)).
  A threshold the user chose while trying a filter on the Mac does not cover
  the same posts on an iPhone.
- A filter asks one question on iPhone and iPad and up to three on the Mac
  (ADR-0045 decision 9), so a synced filter needed the split into a synced
  first question and a Mac's `LocalQuestions`.
- Filters were the only part of the configuration whose merge could
  conflict on one domain and needed the rules of ADR-0045 decision 6.

**[user requirement, 2026-12-06]** Reviewing the answers of 2026-12-05 on
the iPad, beside the paragraph that a filter with a threshold set on the Mac
can work differently on the iPhone, the owner wrote: "OK zmiana – nie
synchronizujmy filtrów przez iCloud. Dodaj jako ADR." (OK, a change: let us
not sync filters through iCloud. Add it as an ADR.)

## Decision

1. **Filters never leave their device through iCloud [user requirement,
   2026-12-06].** Each device keeps its own filters in its App Group. Sync,
   when it ships after the mid-2027 milestone, carries no filter, no question and no
   threshold, and the iCloud configuration history keeps none. The user
   writes and tries each device's filters on that device, against the model
   that device runs.
2. **A Mac filter holds its questions itself [design choice].** On the Mac a
   domain's filter holds one to three questions, in order, each with its own
   answers, hiding answers and threshold, and they are all part of that
   Mac's `FilterRevision`; on iPhone and iPad it holds one. `LocalQuestions`
   and `LocalQuestionsTransition` with its `MakeFirst` are removed: with
   nothing synced, the first question needs no separate home.
   `FilterTransition` gains `AddQuestion`, `EditQuestion`, `RemoveQuestion`
   and `MoveQuestion` for a Mac filter's questions, and FILTER-02 rejects a
   fourth question on the Mac and a second on iPhone and iPad.
3. **What sync keeps [design choice].** The synced configuration of
   [section 9](../09-data-architecture.md#configuration-sync-and-restorable-history)
   holds the `UserPreferences` (the all-filtering, collection and site
   switches) and the imported site documents. Its merge, limits, conflicts
   and restore lose every filter rule: no merge can put two filters on one
   domain, because no merge sees a filter.
4. **What stays the same.** One filter per registrable domain, the replace,
   the answers, hiding answers, thresholds and their limits (ADR-0042,
   ADR-0045 decisions 1 to 5, ADR-0053) hold on each device. The export of
   the release after the mid-2027 milestone still sends the filters of the device it runs
   on, after the user's preview
   ([section 32.3](../32-secure-training-model-delivery.md#323-version-1-dataset-and-provider-protocol)).
   Filters stay sensitive data on the device
   ([section 31.1](../31-privacy-consent-and-legal-notices.md#sensitive-by-default)).

Rejected:

- **Keep syncing the first question.** Rejected by the owner: one synced
  filter dims different posts on the Mac and on the iPhone, and the user
  cannot see that from the filter.
- **Sync the question and keep a threshold per device.** It still couples
  two editors that try the filter against different models, and it keeps the
  filter merge and its conflicts.

## Consequences

- Section 2.0, REQ-USER-FILTERS and REQ-CONFIG-SYNC state the rule; the
  entity table and the configuration rules of section 9, the contracts of
  section 7, FILTER-02 and CFG-01 drop the synced filter and
  `LocalQuestions`.
- The editor's information button no longer says that a question syncs: on
  iPhone and iPad it says that one question keeps each post's wait short, and
  on the Mac that each further question adds about 170 ms per post (card 074).
- A user with a Mac and an iPhone writes a filter for a domain on each of
  them.
- Cards 073 and 074 and their follow-ups change now. The deferred cards of
  the configuration sync (084, 085 and their follow-ups) and the sections of
  the configuration flow ([section 10](../10-critical-data-flows.md#configuration-sync-and-restore))
  drop their filter steps when the release after the mid-2027 milestone schedules them,
  as [ADR-0055](0055-inference-only.md) decision 4.5 does for
  deferred behavior.
- The configuration history shrinks to switches and documents, so the
  history size risk of [section 18](../18-risks-and-unknowns.md) no longer
  counts filters.

## Verification

Gates in [section 20](../20-enforcement.md#203-gate-catalog):

- FILTER-02: a Mac filter with a fourth question, and an iPhone or iPad
  filter with a second, cannot be constructed.
- CFG-01 (after the mid-2027 milestone): no sync record, history entry or merge input holds
  a filter, question or threshold.
- SEC-01: a journey that edits a filter with sync on observes no CloudKit
  write of it (after the mid-2027 milestone).
