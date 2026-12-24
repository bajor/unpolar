---
id: "026c"
trail: A
repository: github.com/bajor/unpolar-architecture
depends_on: ["005"]
owner_gate: true
status: Done
completed_at: 2026-12-19
completed_commit: "b6ba2efa9577dfa7fb150637b96e06fb921d2d52"
completed_ref: "https://entire.com/gh/bajor/-/trails/125/changes/unpolar-architecture/75"
completed_commits: ["b6ba2efa9577dfa7fb150637b96e06fb921d2d52", "10c555fda9bfdda1d8f0e096c7ef7cebfeaf4e21"]
completed_refs: ["https://entire.com/gh/bajor/-/trails/125/changes/unpolar-architecture/75", "https://entire.com/gh/bajor/-/trails/122/changes/unpolar-architecture/72"]
---
# 026c. Confirm R1 storage bounds and EN/PL starter filter defaults

**[design choice; amended 2026-12-10 by ADR-0067]** Confirm or tune the
locked R1 character/byte storage bounds (`storage_char_limit: 1200`,
`item_text_byte_cap: 2400`) and the EN/PL starter filter templates
([section 30.7](../../30-inference-placement.md#307-fitness-for-the-task)) in
`github.com/bajor/unpolar-architecture` before `008` syncs `architecture.lock.json`
into the product repository. Redaction budget and fail-closed timeout are
deferred to R2 Free opt-in collection (`ADR-0071`).

## Owner approval

**[user requirement, 2026-12-19 UTC]** The owner answered the four open
points of the 026c review on the iPad, each citing
[M-2026-12-09](../../measurements/2026-12-09-review-measurements/index.md):

1. Storage window: `storage_char_limit: 1200` and `item_text_byte_cap: 2400`
   stay unchanged (901/1,024 `pico-t` tokens, 123 headroom, on the real
   5-answer Polish filter). The 1,400-character alternative leaves 31 tokens,
   so a change of tokenizer or format-2 overhead can overflow the context; R2
   checks prompt fit for every tokenizer in every iOS configuration (TOK-02).
2. Filter limits at save: `question_chars_max: 300`, `answers_min: 2`,
   `answers_max: 5`, `answer_chars_max: 60`, `min_post_token_allowance: 600`
   and `threshold_default: 0.8` stay unchanged. A filter inside the character
   limits can still exceed the token budget (the allowed-punctuation filter
   costs 588 `pico-t` tokens against the 424 the save allows); the editor
   then explains the refusal behind an information button (card `074`).
3. Starter library: the three EN/PL templates of
   [section 30.7](../../30-inference-placement.md#307-fitness-for-the-task)
   stay worded as written.
4. Quota rule: the shape in
   [section 8.10](../../08-ml-architecture.md#810-one-training-derived-ios-model)
   stands; task `071` picks the number from its sweep.

**Follow-up owner decision (2026-12-19 UTC):** on the follow-up iPad review
for what `071` does when no sweep point passes `33.7`, `MODEL-05` divergence,
`<= 1.15x` Polish token inflation, and `<= 5%` Polish byte-fallback together,
the owner chose **Option A** — remove the conflicting global-rank `pico-t`
fallback (`1.47x` on the Polish post: 551 `pico-t` against 374 `pico` tokens,
derived from `M-2026-12-09` section 2.2) from card `071`; if no sweep point
passes all checks together, record the full sweep table and `STOP` for an
owner decision before advancing to `078`.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Capture window](../../09-data-architecture.md#capture-window)
- [Prompt fit](../../33-r1-experiments.md#337-prompt-fit-for-the-storage-window-and-the-filter-limits)
  and [the measured run](../../33-r1-experiments.md#3319-the-run-of-2026-11-26)
- [BUDGET-04 and DEC-02](../../20-enforcement.md#203-gate-catalog)

## Deliver

**[2026-12-06, amended 2026-12-09 by ADR-0064, 2026-12-10 by ADR-0067, and 2026-12-11 by ADR-0071]**
R2 Free opt-in redaction belongs to deferred tasks `027`–`029`
([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md),
[ADR-0071](../../adr/0071-r2-custom-model-import-and-free-local-collection-export.md)); in R1 this
card confirms or tunes the locked model-independent state/storage window
(`storage_char_limit: 1200`, `item_text_byte_cap: 2400`) and filter/starter
library defaults against [M-2026-12-09](../../measurements/2026-12-09-review-measurements/index.md),
paired with `PromptFitPort` validation at filter save
([section 30.5](../../30-inference-placement.md#305-filters-at-inference) item 2).

1. Confirm or tune the locked `docs/specs/budgets.example.yaml` bounds
   (`storage_char_limit: 1200` Unicode scalar characters with
   `item_text_byte_cap: 2400` UTF-8 bytes at scalar boundaries, citing
   `M-2026-12-09`: 901/1,024 `pico-t` tokens on the worst-case 5-answer
   Polish filter) and question/answer character limits from the corrected
   `33.7` real Polish diacritics run, keeping `PromptFitPort` exact
   validation at filter save and sustained latency headroom under `5,000 ms`.
2. Confirm or tune the three editable EN/PL starter library templates in
   [section 30.7](../../30-inference-placement.md#307-fitness-for-the-task)
   directly from `architecture.lock.json` (synced by task `008`), and confirm
   the balanced `pico-t` Polish-diacritic quota rule
   (tokens containing Polish diacritics whose letters belong strictly to the
   EN/PL alphabet per [ADR-0053](../../adr/0053-english-and-polish-filters.md),
   bounded by an explicit deterministic quota sweep — e.g. `4k/6k/8k/10k`
   Polish-diacritic tokens verified simultaneously against EN+PL `33.7` fit
   and `MODEL-05` divergence in task `071` — so foreign `ó` tokens do not crowd
   out EN/PL ASCII subwords, plus BPE merge closure,
   [section 8.10](../../08-ml-architecture.md#810-one-training-derived-ios-model)).
   (The owner's corpus divergence acceptance threshold is decided in task `071`
   only after `071` measures the balanced EN/PL `pico-t` trim.)

## Verification and evidence

Run `verify-unpolar-architecture` (`links`, `specs`, `dag`, `r1-walls`). Every
recorded value carries its measurement citation and owner approval in
`github.com/bajor/unpolar-architecture`.

## Stop conditions

Do not invent a number, run a new device measurement, or raise a cap without
measurement evidence (`M-2026-12-09`). Redaction queue bounds and fail-closed
timeouts belong to R2 (`027` / `33.18`) and never block R1.

## Acceptance

For R1, `docs/specs/budgets.example.yaml`,
[section 09](../../09-data-architecture.md#capture-window) (validated as
allowed by `docs/specs/secure-delivery.schema.json`),
[section 08.10](../../08-ml-architecture.md#810-one-training-derived-ios-model),
and [section 30.7](../../30-inference-placement.md#307-fitness-for-the-task) carry
locked, coherent `storage_char_limit: 1200`, `item_text_byte_cap: 2400`, filter
character limits, balanced `pico-t` trim quota rule, and EN/PL
starter library templates ready for `008` to sync via `architecture.lock.json`.
