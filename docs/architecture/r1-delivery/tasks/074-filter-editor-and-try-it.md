---
id: "074"
trail: I
repository: github.com/bajor/unpolar
depends_on: ["073", "041a"]
status: Planned
---
# 074. Ship the filter editor, the starter library and Try it

**[design choice]** The user writes the questions; the app offers examples and shows what a filter does on text they type or paste before it is active.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Release scope](../../25-roadmap.md#254-releases-after-bootstrap) and [ADR-0034](../../adr/0034-inference-ships-in-r1.md)
- [Product intent](../../02-product-business-architecture.md#20-product-intent-and-user-control)
- [ADR-0042](../../adr/0042-site-filters-with-answer-choices.md) and [ADR-0045](../../adr/0045-one-filter-per-domain.md)
- [Fitness for the task](../../30-inference-placement.md#307-fitness-for-the-task)
- [Starter library](../../08-ml-architecture.md)
- [ADR-0060](../../adr/0060-summed-dim-probability-and-threshold-help.md)

## Deliver

1. Build the editor in the containing app per site: the filter of each of
   the site's domains (labelled canonically by `RegistrableDomain` — a
   `DomainFilter` carries no separate display `name` field — paired with each
   `QuestionDefinition.question`), with add, replace, switch on or off and
   delete. Adding a filter for a domain that holds one shows the held filter's
   canonical domain and active question summary as the reason and offers to
   replace it, and the replace names the filter it removes before the user
   confirms; nothing is refused silently (FILTER-02). List filters of domains
   no site covers under "No site covers this domain".
2. Edit one `DomainFilter` and its `QuestionDefinition`s: each question, 2 to
   5 answers the user edits, adds, removes and reorders, a dim switch on each
   answer, the threshold control, and the character limits (`filter_limits` in
   `perf/budgets.yaml`) and the English and Polish filter character set
   ([ADR-0053](../../adr/0053-english-and-polish-filters.md)) checked while
   typing, naming the first character the set refuses.
   **[user requirement, 2026-12-05 UTC]** Under the question and under each
   answer a counter shows the characters left, counted as `QuestionDefinition`
   counts them (section 7), and changes as the user types. Beside each
   counter an information button, an "i" in a circle, explains why the limit
   exists, on hover on the Mac and on tap on iPhone and iPad: the device's
   active model reads the post and the question with its answers together
   (at most `1,024` tokens on iPhone and iPad with `pico-t`, and `2,048` tokens
   on Mac with `basal-omni-pico`), so a longer filter leaves less of the post, and
   letters outside English and Polish cost several times more
   ([section 2.0](../../02-product-business-architecture.md#20-product-intent-and-user-control),
   [ADR-0053](../../adr/0053-english-and-polish-filters.md)). The limit
   values come from `perf/budgets.yaml` `filter_limits` and `capture_profile`
   (locked in card `026c` / [ADR-0067](../../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md)),
   never from a literal in the view. VoiceOver reads the counter and the explanation.
   For each question show the post-token allowance from
   [section 30.5](../../30-inference-placement.md#305-filters-at-inference)
   (`PromptFitPort` uses `068`'s pure-Swift BPE counter API over the device's
   active tokenizer — `pico-t` on iOS/iPadOS, `basal-omni-pico` on macOS, using
   a synthetic BPE fixture in headless `swift test` and full tokenizer bytes
   when fetched — zero GGUF weights and zero Metal shaders — so live token
   counters and filter-save validation succeed independently of `PreparationStamp`)
   as the user edits in Polish or English. The help names both supported
   languages and explains the token cost. VoiceOver reads both.
   **[user requirement, 2026-12-19 UTC, card `026c`]** When `PromptFitPort`
   refuses a save although every character limit holds (for example, the
   allowed-punctuation filter of
   [M-2026-12-09](../../measurements/2026-12-09-review-measurements/index.md)
   costs 588 `pico-t` tokens against the 424 the save allows on iPhone and
   iPad), the editor says the filter is too long for the device's model,
   shows its token count against the allowed count, and keeps the draft. An
   information button beside the refusal, an "i" in a circle, explains why:
   the model reads the post and the filter together, at least
   `min_post_token_allowance` tokens stay reserved for the post, and some
   characters (dense Polish capitals, punctuation) cost more tokens than
   others, so shortening the question or an answer fixes it. The reserved
   and allowed counts come from `PromptFitPort`, never from a literal in the
   view. VoiceOver reads the refusal and the explanation.
   **[user requirement, 2026-12-05 UTC, amended 2026-12-06 and 2026-12-10]**
   On iPhone and iPad the domain's filter holds up to **three** questions in
   the user's order, and on the Mac up to **nine** ([ADR-0066](../../adr/0066-three-ios-nine-macos-questions.md)),
   each with its own answers, dim switches, threshold and counters, which the
   user can add, edit, remove and reorder (`AddQuestion`, `EditQuestion`,
   `RemoveQuestion`, `MoveQuestion`). Beside the domain's filter an information
   button says why: on iPhone and iPad, that up to three questions are allowed
   and each further question adds latency per post (~190 ms on floor iPad)
   while a Mac may ask up to nine; on the Mac, that up to nine questions are
   allowed and each further question adds latency per post (~47 ms on floor Mac
   Metal), with early exit as soon as one covers the post
   ([ADR-0045](../../adr/0045-one-filter-per-domain.md),
   [ADR-0066](../../adr/0066-three-ios-nine-macos-questions.md)).
   Filters stay on the device they were written on and never sync
   ([ADR-0056](../../adr/0056-filters-stay-on-their-device.md)). A new filter starts with
    the default answers for the current UI locale — `yes`, `no`, `maybe` (EN) or
    `Tak`, `Nie`, `Może` (PL) — the first answer switched on and the threshold 0.8
    (ADR-0042). Warn in the editor if a filter mixes EN and PL questions (as
    language transitions between questions re-prefill `seq 0`).
    **[user requirement, 2026-12-07]** Each question's threshold is editable
    here, including when creating a filter, with the bounds, step and default
    from `QuestionDefinition` (`DomainFilter`) and `perf/budgets.yaml`
    (`filter_limits`). Beside it an information button, an `i` in a circle,
    gives the explanation and numerical example
    of ADR-0060 in English and Polish, by hover or keyboard focus on the Mac
    and tap on iPhone and iPad. VoiceOver reads its name and explanation.
    It explains the sum of dim-answer probabilities and the strict comparison,
    not a highest-answer rule or a guarantee of truth.
3. **[user requirement, 2026-12-03 UTC]** Each answer's dim switch says
   whether an item of the site, such as a post or a comment, is dimmed when
   the model gives that answer. The answers switched on are the filter's
   hiding answers, whose probabilities the gate sums against the threshold. A
   switch stays with its answer when the answer moves, and a new answer starts
    switched off. In every question at least one answer must be switched on
    and at least one off:
   while the switches break that, also after the user removes an answer, the
    editor names the question and rule next to them and saves no part of the
    filter, even if its other questions are valid. The check is the
   `QuestionDefinition` (`DomainFilter`) construction of task 073, which
   refuses an empty or complete hiding set; the editor shows its refusal and
   keeps no copy of the rule. A switch the user flips is never refused, so the
   user can move the dimming from one answer to another through a state the
   editor does not save.
4. Ship the locked three EN/PL starter library templates from
   [section 30.7](../../30-inference-placement.md#307-fitness-for-the-task)
   (confirmed/tuned in task `026c` per [ADR-0067](../../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md))
   as editable templates, none active by default, each with at least one
   answer switched on and one off; adding one puts it on the domain being
   edited, or replaces that domain's filter after the same confirmation.
   Localize all filter-editor labels, validation messages, and starter-library UI
   chrome in `Localizable.xcstrings` (`en`, `pl`).
5. Implement "Try it": run the filter being edited over text the user types
   or pastes into the editor, on the device, kept in memory only and never
   written, and show the probability of each answer. A threshold or
   dim-switch change re-applies the probabilities already shown; a change of
   the question or of an answer runs the text again. With no text, it asks
   the user for some and asks the model nothing. It runs on typed text only,
   in every release: unpolar keeps no collected rows ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).
6. Wire `model-management`'s active validated artifact identity and real
   `ModelPreparation` port from `072a` into task `041a`'s app shell: populate
   the read-only **Legal & About** active-model provenance row, connect the
   first-launch `ModelPreparation` progress/error/retry states and
   `NeedsPreparation` recovery banner, and keep **"Try it"** disabled until a
   valid `PreparationStamp` exists.

## Verification and evidence

Per-app UX and visual checks of task P10 and P12. Journeys: write a filter,
preview it on pasted text ("Try it"), and activate it (live Safari post dimming
is verified in task `075`); write a filter
for `x.com` and one for `instagram.com` (and verify `twitter.com` maps to
`x.com`'s single canonical filter slot per ADR-0064 decision 13), find a second
filter for `x.com` refused with the held filter named, then replace it and find
only the new one; verify exact active-model token-fit rejection of an
over-`n_ctx` diacritic draft via `PromptFitPort`; the answer controls offer no
removal at 2 answers and no addition at 5; every answer shows its dim switch,
and reordering the answers keeps the switched-on ones on; with only yes
switched on, switching it off, switching no and maybe on, or removing yes shows
the rule and writes no revision, and switching yes off and then no on saves a
filter that dims on no; in "Try it", moving the threshold or flipping a dim
switch runs no inference, and editing the question or an answer runs it again.
No network call is made by the editor or the preview.

## Stop conditions

Do not invent an unapproved starter template outside the locked set in
[section 30.7](../../30-inference-placement.md#307-fitness-for-the-task) /
task `026c`, and do not let the preview write its text, a probability or a filter
revision. Do not hard-code the answer bounds: read them from `perf/budgets.yaml`
`filter_limits` (task 079 verifies the owner's fixed 5,000 ms
`item_latency_p95_max_ms` at Polish and English lengths under ADR-0053,
ADR-0057 and ADR-0066).

## Acceptance

A user can write, preview, activate, change and replace the one filter of each domain without leaving the device, with 2 to 5 answers per question they edit, each with a dim switch, at least one switched on and one off per question, an editable threshold and accessible help explaining its sum rule, and no filter is active unless they made it so.
