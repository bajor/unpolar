---
id: "073-bdd"
trail: I
repository: github.com/bajor/unpolar
depends_on: []
verifies: "073"
status: Merged
merged_into: "073"
---
# 073-bdd. Behavioral spec for 073: Filters, their limits and the filter gate

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `073` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `073`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that
[073](073-filters-and-filter-gates.md) keeps filters immutable and user-owned,
holds at most one canonical `RegistrableDomain` filter (from the pinned PSL
snapshot), with up to three questions on iPhone and iPad and up to nine on the
Mac ([ADR-0066](../../adr/0066-three-ios-nine-macos-questions.md)) and no
filter synced, decides coverage in one pure gate and asks each item only the
active filter of its page's domain, under the
[inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 073](073-filters-and-filter-gates.md) and the sources its Read first
  lists

## Behavior checks

Every behavioral check carries `@task-073` and `@REQ-USER-FILTERS`; B4, B5, and B14
also carry `@REQ-AGENCY`.

- **B1.** Given a filter with the answers yes, no and maybe that hides on yes
  at threshold 0.8, when `FilterGate.covers` decides items whose probability
  of yes is 0.81, 0.80 and 0.79, then only the first is covered.
- **B2.** Given a filter of five answers that hides on the second and the
  fourth at threshold 0.70, when their probabilities in answer order are
  (0.0625, 0.50, 0.0625, 0.25, 0.125), then the item is covered by the sum 0.75
  even though neither hiding answer alone exceeds the threshold; at
  threshold 0.75 the same item stays visible.
- **B3.** Given a filter for `example.com`, when the user adds another from
  a page on `www.example.com`, or one for a domain no pattern of a catalog
  site names, then `FilterTransition` refuses it naming the held filter or
  the domain and changes nothing; an add for a second fixture site's domain
  is accepted.
- **B4.** Given a page on `www.example.com`, with active filters for
  `example.com` and for another domain, when its items are evaluated, then
  only the `example.com` filter is asked, one question per item for a filter
  of one question, and a
  covered item names it; a second fixture site on `example.com` asks the
  same filter.
- **B5.** Given a covered item, when the user changes the threshold or the
  hiding answers, then coverage changes from the cached probabilities with no
  new inference; when the user changes the question or an answer's text, the
  answer count or order, then it is asked again under a new question digest.
- **B6.** Given, one per case, an empty question and one of 301 characters,
  one and six answers, two identical answers, an answer of 61 characters, an
  empty and a complete hiding set, a hiding answer the filter does not list,
  thresholds of 0.00, 1.00 and 0.83, and a question or an answer holding a
  Cyrillic letter, a Han character or an emoji outside the English and Polish
  filter character set of ADR-0053, when each is built into the
  `QuestionDefinition` of an `AddFilter` command, then the construction is
  refused naming its limit, and the filter revision is unchanged. A realistic
  max-length draft whose worst-case post allowance after header/question/tail
  is `>= min_post_token_allowance` (`600` tokens of the active tokenizer:
  `pico-t` on iOS/iPadOS, `basal-omni-pico` on macOS) is accepted via
  `PromptFitPort`, while an adversarial Polish-diacritic draft leaving fewer than
  `min_post_token_allowance` tokens for the post is refused naming `DEC-02` /
  `BUDGET-04` even within the character limit (ADR-0064 decision 6).
- **B7.** Given X (`x.com` with canonical alias `twitter.com -> x.com`,
  ADR-0064 decision 13) with an active filter for `x.com` and Instagram
  (`instagram.com`) with a switched-off filter, when `EvaluatePresentation`
  (`content-filtering`) resolves the page's canonical domain (`x.com`) and calls
  task 072a's `InferencePort` for a page on `x.com` or `twitter.com`, then
  `InferencePort` receives `(item: BoundedItem, siteId: SiteId, maxStateTokens: Int, modelTuple: ModelTuple)`
  (carrying `itemDigest`, `contextRevision`, and `normalizationRevision` inside
  `BoundedItem`, without `canonical domain`), a fake `DecisionEngine` at the
  pinned package's boundary receives per item only `stateText`, the `x.com`
  filter's `PromptQuestion`s, and `modelTuple` (profile + artifact identity),
  and for a page on `instagram.com` neither receives a request.
- **B8.** Given a `DomainFilter` with the answers yes, no and maybe that hides on
  maybe, when an `EditQuestion` command
  moves maybe to the first place and changes its text, then that answer is still
  the only hiding answer.
- **B9.** Given an item decided through task 072a's `InferencePort`, when the
  same item and filter are requested again with the same model tuple, then the
  cache answers with no engine call; with another tuple, the engine is asked.
- **B10.** Given a filter for `example.com`, when `ReplaceFilter` names it,
  then only the new filter, with a new `FilterId`, is on `example.com`; a
  replace naming a filter the domain no longer holds is refused as stale.

- **B11.** Given a Mac whose `example.com` filter holds nine questions, when
  a page on `example.com` is evaluated, then each item is asked the questions
  in order (stopping early on first cover) and is covered when any gate fires,
  naming the filter and that question; a tenth question is refused. Given an
  iPhone or iPad whose `example.com` filter holds three questions, then each
  item is asked those three questions in order, a fourth `AddQuestion` is
  refused, and no store outside the device's App Group holds a filter
  ([ADR-0056](../../adr/0056-filters-stay-on-their-device.md),
  [ADR-0066](../../adr/0066-three-ios-nine-macos-questions.md)).
- **B12.** Given otherwise valid inputs for an add, edit, replace,
  `AddQuestion` or `EditQuestion` command on iPhone/iPad (positions 2–3) and on
  a Mac (positions 2–9), when it supplies a question with no hiding
  answers or all answers hiding, then construction rejects the command and
  the saved revision is unchanged. Exercise positions 2 and 3 separately on
  iOS/iPadOS and positions 2 through 9 separately on macOS while the sibling
  questions stay valid; the refusal names the invalid question and the
  hiding-set rule.
- **B13.** Given fixture sites on `bbc.co.uk`, `nhs.co.uk`, `alice.github.io`
  and `bob.github.io`, with filters for `bbc.co.uk` and `alice.github.io`,
  when the user adds a filter from pages on `nhs.co.uk`, `bob.github.io` and
  `news.bbc.co.uk`, then the first two are accepted as other domains and the
  third is refused naming the `bbc.co.uk` filter, because domains come from
  the pinned snapshot with its private section; and given the committed site
  catalog, when `tools/repo gen-sites` regenerates it from the pinned snapshot
  and canonical domain aliases (`twitter.com -> x.com`, ADR-0064 decision 13),
  then each pattern records its canonical domain (`x.com` for X,
  `instagram.com` for Instagram) and equals the committed catalog (`FILTER-02`,
  moved from `073a-bdd`).

- **B14.** Given an active filter on `example.com`, when `SetFilterActive(false)`
  is applied, then the filter remains persisted as inactive (`active: false`) and
  items on `example.com` trigger zero inference requests; when `RemoveFilter`
  deletes an active filter (or an inactive uncovered-domain filter), then it is
  removed cleanly without affecting sibling domains (`@REQ-AGENCY`).

## Architecture checks

- **A1.** Given a fixture file outside `FilterGate.covers` that compares a
  probability with a threshold, when `make check` runs, then FILTER-01's
  lint fails naming the file.
- **A2.** Given the commit under test, when PURE-01 runs, then `FilterGate`,
  `FilterTransition` and `EvaluatePresentation` sit in Domain or Application
  targets, which import no clock, IO or platform framework.
- **A3.** Given a new filter state no user command changed, when its filters
  are listed, then the list is empty, so the app presets none (FILTER-01).
- **A4.** Given the bundled PSL snapshot, when `LIC-01` runs, then it is
  `approved` in `licenses.yaml` (removing that entry fails), and no code counts
  labels or lists suffixes outside the pinned snapshot.

## Seeded deviations

On disposable branches:

- Cover an item whose sum equals the threshold: B1 fails.
- Use only the highest answer instead of the hiding sum: B2 fails.
- Ask a page every active filter, whatever its domain: B4 fails.
- Run inference again after a threshold change: B5 fails.
- Let the port ask an item more than three questions on iOS/iPadOS or more than nine on macOS: B7/B11 fails.
- Accept a second filter for `example.com` from `www.example.com`: B3 fails.
- Accept an add for a domain no site names: B3 fails.
- Keep the old filter beside the new one on a replace: B10 fails.
- Keep the hiding answers by position: B8 fails.
- Leave the model tuple hash out of the cache key: B9 fails.
- Validate only the first question or save valid siblings of an invalid
  question at position 2–3 (iOS/iPadOS) or 2–9 (macOS): B12 fails.
- Read the PSL snapshot without its private section or record a pattern's
  host instead of canonical domain in `gen-sites`: B13 fails.
- Remove the PSL snapshot's entry from `licenses.yaml`: A4 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to B14, A1 to A4 and the deviations above. B6 takes its limits from
[section 7](../../07-module-catalog-contracts.md#common-contract-vocabulary);
B7 and B9 check task 072a's port, unobservable before this task adds filters.
