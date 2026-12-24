---
id: "073"
trail: I
repository: github.com/bajor/unpolar
depends_on: ["072a", "045a"]
status: Planned
---
# 073. Own filters, their limits and the filter gate

**[design choice]** Filter definitions and the gate rule are pure policy, and only the user's commands change a revision.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Release scope](../../25-roadmap.md#254-releases-after-bootstrap) and [ADR-0034](../../adr/0034-inference-ships-in-r1.md)
- [ADR-0033](../../adr/0033-user-filters-with-gates.md), [ADR-0039](../../adr/0039-filters-attach-to-sites.md), [ADR-0042](../../adr/0042-site-filters-with-answer-choices.md) and [ADR-0045](../../adr/0045-one-filter-per-domain.md)
- [Filters at inference](../../30-inference-placement.md#305-filters-at-inference)
- [FILTER-01 and FILTER-02 in the gate catalog](../../20-enforcement.md#203-gate-catalog)
- [ADR-0060](../../adr/0060-summed-dim-probability-and-threshold-help.md)

## Deliver

1. Build canonical `RegistrableDomain` in `filter-settings` over task `037`'s
   bundled Public Suffix List snapshot (`public_suffix_list.dat`, verified
   against `tests/test_psl.txt` at the commit `licenses.yaml` pins) and verify
   `tools/repo gen-sites` aligns every catalog pattern's canonical domain with
   `RegistrableDomain` (`FILTER-02`).
   Model `FilterRevision` in `filter-settings` as one immutable map from
   canonical `RegistrableDomain` to at most one `DomainFilter` (`FilterId`,
   domain, active flag, origin, and an ordered list of 1–3 `QuestionDefinition`s
   on iOS/iPadOS or 1–9 on macOS, [ADR-0066](../../adr/0066-three-ios-nine-macos-questions.md)).
   Each `QuestionDefinition` enforces section 7's construction limits:
   `QuestionId`, 1–300 char question, 2–5 distinct 1–60 char answers in the
   EN/PL set, at least one hiding and one non-hiding answer, threshold, **and**
   (on write commands `FilterTransition` and in the containing app's editor —
   never invoked when decoding persisted `FilterRevision` inside `.appex`)
   exact prompt-token fit against the device's active tokenizer and `n_ctx`
   supplied via `PromptFitPort` ([ADR-0064](../../adr/0064-architecture-review-hardening.md)
   decision 6; `PromptFitPort` uses `068`'s lightweight counter API over
   the device's active tokenizer — `pico-t` / `n_ctx = 1,024` on iOS/iPadOS,
   `basal-omni-pico` / `n_ctx = 2,048` on macOS — with zero GGUF weights and
   zero Metal shaders, using a small synthetic BPE fixture in headless `swift test`
   unit checks and the full fetched tokenizer after `tools/repo fetch-artifact`
   / `make check-artifact`, so live counts and filter-save validation work cleanly
   even before `ModelPreparation` writes a `PreparationStamp`; rejecting drafts
   leaving fewer than `min_post_token_allowance` = `600` active-tokenizer
   tokens from `perf/budgets.yaml` for the post state while accepting fitting
   drafts, enforcing `BUDGET-04`). `DomainFilter` carries no
   separate editable `name` field (UI/accessibility display canonical
   `RegistrableDomain` as filter name and `QuestionDefinition.question` as
   question name). Reject the whole command without a partial revision if any
   question is invalid. Implement all `FilterTransition` commands (there is no
   `AddSuggestion`: suggested filters are withdrawn by ADR-0081) and persist `FilterRevision` through task 030's protected
   atomic file store (temp-file + POSIX `rename(2)` writes; lock-free reads in
   `.appex` without invoking `PromptFitPort`; non-printable sensitive type
   with explicit schema version for task 058), plus `FILTER-01` SwiftLint rules
   in `make check` rejecting any probability-vs-threshold comparison outside
   `FilterGate.covers`.
2. Implement `FilterGate.covers(observation, question)` as the only place the gate rule lives: the
   sum of the hiding answers' probabilities strictly above the threshold, with
   each probability matched to its `AnswerId` only through the question whose
   question digest it was asked under.
3. Implement `EvaluatePresentation` (orchestrating `InferencePort`'s
   prefix-session API from `072a` across the active filter's questions, calling
   `FilterGate.covers` after each `ask(...)` and exiting early on the first match)
   so an item is covered (`Covered(by: FilterId, question: QuestionId, observations)`)
   as soon as any asked question's gate fires, a threshold or hiding-answer
   change applies from the cache without inference, and a changed question or
   answer is asked again.
4. **[user requirement, 2026-12-05 UTC, amended 2026-12-06 and 2026-12-10]**
   A domain's filter holds 1 to 3 questions on iOS and iPadOS and 1 to 9
   questions on macOS in its `FilterRevision` ([ADR-0066](../../adr/0066-three-ios-nine-macos-questions.md)),
   and `FilterTransition`'s `AddQuestion`, `EditQuestion`, `RemoveQuestion`
   and `MoveQuestion` change them (section 7); `AddQuestion` is rejected past
   three questions on iOS/iPadOS and past nine on macOS. `EvaluatePresentation`
   asks the questions in order, stops early when any asked question's gate
   fires and names the filter and that question
   ([ADR-0045](../../adr/0045-one-filter-per-domain.md),
   [ADR-0066](../../adr/0066-three-ios-nine-macos-questions.md)). No
   filter is synced
   ([ADR-0056](../../adr/0056-filters-stay-on-their-device.md)).

## Verification and evidence

FILTER-01 construction tests: exactly 2 and exactly 5 answers are accepted and 1 and 6 are rejected, as are duplicate answers and an empty or complete hiding set. FILTER-01 and FILTER-02 property tests: no path other than a user command changes a revision; with a filter for `example.com`, an add for `example.com` from `www.example.com` is rejected naming the held filter and leaves the revision unchanged, while one for the domain of a second, fixture site is accepted; a replace leaves only the new filter and a stale replace is rejected; a filter of another domain is never asked; question edits keep the filter's `FilterId`, domain and active flag, and an add to a domain no catalog site covers is rejected; reordering a filter's answers keeps its hiding answers; a changed threshold or hiding set changes coverage without a new inference; a changed question, answer text, answer count or answer order is a new digest.

## Stop conditions

Do not duplicate the gate rule in presentation or in the runtime, do not keep hiding answers by position or by text, and do not let a governor action drop a filter or shorten a question.

## Acceptance

One pure implementation of the gate decides coverage, filter revisions are immutable and user-owned, and every registrable domain holds 0 or 1 filter of 2 to 5 answers.
