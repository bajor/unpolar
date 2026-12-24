---
id: "074-bdd"
trail: I
repository: github.com/bajor/unpolar
depends_on: []
verifies: "074"
status: Merged
merged_into: "074"
---
# 074-bdd. Behavioral spec for 074: Filter editor, starter library and Try it

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `074` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `074`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that
[074](074-filter-editor-and-try-it.md) lets the user write, preview, activate,
change and replace the one filter of 2 to 5 answers of each domain on the
device, and that no filter is active unless the user made it so, under the
[inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 074](074-filter-editor-and-try-it.md) and the sources its Read first
  lists

## Behavior checks

Every behavioral check carries `@task-074` and `@REQ-USER-FILTERS`; B1 and B19
also carry `@REQ-AGENCY`.

- **B1.** Given a fresh install, when the user opens a site's filters and
  the starter library, then no filter is active, and each template has at
  least one answer switched on and one off, can be edited and stays inactive
  until the user adds it, which puts it on the domain being edited.
- **B2.** Given a domain with no filter in the editor in English or Polish
  locale, when the user adds a filter, then it starts with the locale's default
  answers (`yes`/`no`/`maybe` in EN; `Tak`/`Nie`/`Może` in PL), each with a dim
  switch, the first answer switched on and the threshold 0.8; after the user
  writes a question and five answers, switches two of them on and moves the
  threshold, it is saved on that domain exactly as written, and switching the OS
  locale between EN and PL preserves saved filters unchanged.
- **B3.** Given a question or an answer typed past its character limit, and
  a filter of 2 answers and one of 5, when the user edits each, then the
  editor shows the character limit while typing and writes no revision, and
  it offers no answer removal at 2 answers and no addition at 5.
- **B4.** Given X with a filter for canonical `x.com` (`twitter.com -> x.com`,
  [ADR-0064](../../adr/0064-architecture-review-hardening.md) decision 13) and
  Instagram (`instagram.com`) with none, when the user adds a filter for
  `x.com` or triggers an add from `twitter.com` (including from the starter
  library), then the editor names the held `x.com` filter as the reason and
  offers to replace it, naming the filter it removes; after confirmation, only
  the new filter is on `x.com`, while a filter added for `instagram.com`
  stands cleanly beside it (`FILTER-02`).
- **B5.** Given a synthetic pasted text, when the user runs Try it on the
  filter being edited, then each answer shows its probability, and no text
  or filter revision is written ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)).
- **B6.** Given that filter active and a fake `DecisionEngine` at the pinned
  package's boundary that returns a probability above its threshold for an
  item of the filter's domain, when the item is evaluated, then
  `EvaluatePresentation` returns it covered, naming the filter.
- **B7.** Given a filter of four answers with the first and the third
  switched on, when the user reorders the answers, then the same two answers
  stay switched on.
- **B8.** Given Try it results on screen, when the user moves the threshold
  or flips a dim switch, then the shown probabilities are re-applied
  with no call to a fake `DecisionEngine` at the pinned package's boundary;
  when the user edits the question or an answer, then the text is asked again.
- **B9.** Given a saved filter for a domain no site covers, when the editor
  opens, then it is listed inactive under "No site covers this domain", and
  the user can delete it there.
- **B10.** Given no text, when the user opens Try it on a filter, then it
  asks for a text to try, and the model is asked nothing.
- **B11.** Given a filter with the answers yes, no and maybe and only yes
  switched on, when the user switches yes off, and in other runs switches no
  and maybe on or removes yes, then the editor names the rule that at least
  one answer is switched on and one off and writes no revision; when the
  user switches yes off, then no on, and saves, then the filter dims on no.
- **B12.** Given the question limit of `perf/budgets.yaml` `filter_limits`, when the
  user types a question 10 characters shorter than it, then the counter under
  the question shows 10 characters left, and each answer's counter shows its
  own characters left; when the user opens the information button beside a
  counter, by hover on the Mac and by tap on iPhone and iPad, then it says
  that the model reads the post and the filter together, at most 1,024 tokens
  on iPhone and iPad (2,048 on Mac), and that letters outside English and
  Polish cost more; VoiceOver reads the counter and the explanation. Given
  different Polish and English drafts of the same character length, editing the
  question or an answer updates the post-token allowance to the active
  tokenizer's count of the rendered draft. Help names both supported languages
  and explains the token cost. If the tokenizer becomes unavailable, the
  allowance shows unavailable and the character counter still works.
- **B13.** Given the Mac editor on `x.com`'s filter, when the user adds up to
  nine questions, then each has its own answers, dim switches, threshold and
  counters, and a tenth cannot be added; when the user opens the information
  button, then it says that up to nine questions are allowed and that each
  further question adds latency per post. Given the iPhone or iPad editor on
  `x.com`'s filter, when the user adds up to three questions, then each has its
  own answers, dim switches, threshold and counters, and a fourth cannot be
  added, and its information button says that up to three questions are allowed
  on iOS/iPadOS (and up to nine on Mac) and that more questions filter more
  slowly. No editor says that a filter syncs
  ([ADR-0056](../../adr/0056-filters-stay-on-their-device.md),
  [ADR-0066](../../adr/0066-three-ios-nine-macos-questions.md)).
- **B14.** Given the filter editor in English and Polish on iPhone, iPad, and
  Mac, when the user creates a question and opens the `i` beside its editable
  threshold by hover or keyboard focus on the Mac, or by tap on iPhone and
  iPad, then the explanation and example of ADR-0060 are available, also to
  VoiceOver. Given Try it scores (0.50, 0.25, 0.25) and the first two answers
  switched to dim, setting the threshold to 0.70 shows dim, and setting it to
  0.75 shows visible, with the same probabilities and no new inference. On both
  iOS/iPadOS (up to 3 questions) and macOS (up to 9 questions), the control
  and help belong to each question independently.
- **B15.** Given a three-question filter on iPhone/iPad (positions 2–3) and
  up to a nine-question filter on Mac (positions 2–9), when the user leaves no
  dim answer or no non-dim answer in any non-first question (2–3 on iOS/iPadOS;
  2–9 on macOS) and attempts to save, then the editor names that question and
  the rule and writes no revision. The other questions stay valid and do not
  allow a partial save; after fixing the invalid question, saving succeeds.
- **B16.** Given a question or answer draft containing a character outside the
  English and Polish filter character set (such as Cyrillic, Han, or an emoji),
  when the user types or pastes it in the filter editor, then real-time
  validation flags and names the first disallowed character and blocks saving
  without writing a partial revision ([ADR-0053](../../adr/0053-english-and-polish-filters.md)).
- **B17.** Given a prepared active model tuple wired from task `072a`, when the
  user opens **Legal & About** from task `041a`'s app shell, then the read-only
  active-model provenance row displays the active validated artifact identity.
- **B18.** Given `ModelPreparation` in progress or failing in task `041a`'s
  app shell before a valid `PreparationStamp` is written, when the user views
  the shell or opens the editor, then progress/error/retry states and the
  `NeedsPreparation` recovery banner are wired to `072a`'s `ModelPreparation`
  port, **"Try it"** stays disabled until preparation succeeds, and retrying
  after a transient failure completes preparation and dismisses the banner.
- **B19.** Given an active saved filter for a covered domain (`x.com`), when the
  user switches that filter off in the editor, then `SetFilterActive(false)`
  persists it inactive while keeping its questions intact; when the user deletes
  that active filter after confirmation, then `RemoveFilter` deletes it cleanly
  without affecting `instagram.com` (`@REQ-AGENCY`).
- **B20.** Given the iPhone or iPad editor and a draft inside every character
  limit that costs more `pico-t` tokens than `PromptFitPort` allows (the
  allowed-punctuation fixture of M-2026-12-09: 588 against 424), when the user
  saves, then the editor writes no revision, keeps the draft, says the filter
  is too long for the device's model and shows its token count against the
  allowed count; when the user opens the information button beside the
  refusal by tap, then it says
  that the model reads the post and the filter together, that tokens stay
  reserved for the post, and that shortening the question or an answer fixes
  it; VoiceOver reads the refusal and the explanation (card `026c`,
  2026-12-19 UTC).

## Architecture checks

- **A1.** Given B2 to B5, B7 and B8, when the network traffic of the editor
  and of Try it is observed, then they make no request; no release syncs
  through iCloud ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md), REQ-LOCAL-INFERENCE).
- **A2.** Given each starter template, when its wording is looked up in
  section 30.7, then it is wording the owner decided there.
- **A3.** Given the editor and Try it screens, when the app's UX and visual
  skills of tasks P10 and P12 review them, then each reports pass
  (`@agent`).

## Seeded deviations

On disposable branches:

- Ship one starter template active: B1 fails.
- Ship a template with every answer switched on: B1 fails.
- Refuse a second filter for `x.com` without naming the held one: B4 fails.
- Replace without naming the filter that goes: B4 fails.
- Leave a filter of an uncovered domain out of the editor: B9 fails.
- Let Try it save the filter being edited: B5 fails.
- Keep the switched-on answers by position: B7 fails.
- Save a filter with no answer, or every answer, switched on: B11 fails.
- Refuse to switch off the last answer switched on: B11 fails.
- Refuse the save without naming the rule: B11 fails.
- Ask Try it's text again after a threshold change: B8 fails.
- Show an empty result list instead of asking for a text: B10 fails.
- Show the limit instead of the characters left, or hard-code the limit in
  the view: B12 fails.
- Drop the information button or its reason: B12 fails.
- Refuse an over-budget draft without its token counts, drop the draft, or
  drop the information button beside the refusal: B20 fails.
- Sync a filter, allow a tenth question on the Mac, or allow a fourth question on iOS/iPadOS: B13 fails.
- Show the Mac's explanation on the iPhone, or leave out that more questions
  filter more slowly: B13 fails.
- Omit the threshold help, its example or its accessible explanation: B14
  fails.
- Offer only the first question's threshold control or share it between
  questions on iOS/iPadOS (2–3) or Mac (2–9): B14 fails.
- Save when any non-first question (2–3 on iOS/iPadOS, 2–9 on Mac) has an empty
  or complete hiding set: B15 fails.
- Drop real-time EN/PL character-set validation on criterion/answer typing: B16
  fails.
- Drop the active-model provenance row or `NeedsPreparation` recovery banner
  in the app shell: B17/B18 fail.
- Keep inference running or leave `instagram.com` affected after disabling or
  deleting an active `x.com` filter in the editor: B19 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to B20, A1 to A3 and the deviations above. The covered item is dimmed on the
page only from task 075, which sends the presentation commands, and 075-bdd
B1 checks that dim.
