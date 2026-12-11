---
type: ADR
status: Proposed
amends: "section 2.0 (2026-11-27: R1 is built for English content); section 33.7 (the open choice of the unit of the filter limits)"
amended_by: "0064 (decision 5 retracted: exact pico-t token fit check required at save; storage window in UTF-8 bytes/chars)"
---
# ADR-0053: R1 is built for English and Polish, and filters are limited in characters

**Amended on 2026-12-09 by [ADR-0064](0064-architecture-review-hardening.md):** Decision 5 ("fits by construction" from character counts alone) is retracted because worst-case dense Polish diacritics/punctuation can exceed `n_ctx = 1,024` in `pico-t`, and the archived `33.7` script had stripped Polish diacritics. Filter save now runs an exact `pico-t` token fit check alongside character limits, and the model-independent storage window uses UTF-8 bytes/characters. The text below is kept as decided then.

## Context

Experiment 33.7 measured how much of `pico-t`'s 1,024-token context the
longest allowed filter leaves for the item text. With a 300-character
question and ten 60-character answers, the limit before
[ADR-0042](0042-site-filters-with-answer-choices.md), the largest storage
window that fits is 640 pico tokens for English and 192 for Polish, and a
Ukrainian, Chinese or emoji-dense filter fits at no window, not even an empty
one **[measured,
[M-2026-11-26](../measurements/2026-11-26-33-7-prompt-fit/index.md)]**. The
binding term is the filter, not the post: `pico-t` keeps 40,000 tokens chosen
by a Latin rule ([section 8.10](../08-ml-architecture.md#810-one-training-derived-ios-model)),
so other scripts fall back to byte tokens. One filter at the longest shape
costs 301 `pico-t` tokens in English, 722 in Polish and 1,817 to 2,761 in the
non-Latin fixtures.

On 2026-11-27 the owner chose English first, with Polish a nice-to-have
([section 2.0](../02-product-business-architecture.md#20-product-intent-and-user-control)).
Two parts of REQ-RUNTIME-PROMPTS stayed open: whether the filter limits are
counted in characters, in bytes or in the tokens of the most inflating
tokenizer, and what happens to a filter that does not fit
([33.7](../33-r1-experiments.md#337-prompt-fit-for-the-storage-window-and-the-filter-limits),
task [026c](../r1-delivery/tasks/026c-collection-decisions.md)).

**[user requirement, 2026-12-05]** Reviewing the R1 deep dive of 2026-12-03,
the owner decided that R1 is built for English and Polish, that the length of
a filter's question and answers is limited, that filters may be written only
in English and Polish for the reasons 33.7 measured, and that the limit is a
number of characters.

## Decision

1. **Two target languages.** R1 is built for English and Polish content.
   Every R1 limit that depends on language is sized for Polish, the more
   costly of the two: a Polish state takes 1.387 to 1.430 `pico-t` tokens per
   pico token, English 1.021 to 1.027 **[measured, M-2026-11-26]**.
2. **Filters are written in English or Polish.** `FilterDefinition` accepts
   a question or an answer only when every character is in the filter
   character set: the letters `A` to `Z` and `a` to `z`, the Polish letters
   `ą ć ę ł ń ó ś ź ż` and their capitals, the digits, the space and the
   punctuation ``. , : ; ! ? ( ) " ' - / & % + = @ #``
   **[design choice]**. The app does not detect a language; the set bounds the
   tokens a character can cost, which is what the context needs. Saving a
   filter with any other character, for example Cyrillic, Han or an emoji, is
   refused with the rule and the first character it refused.
3. **Limits count characters.** The question and each answer are limited by
   their number of characters after NFC normalization, as today. Because
   every allowed character is a Latin-rule character, a limit in characters
   bounds the prompt, which it could not do for every script.
4. **The window and the character limits are sized together, for Polish.**
   The longest allowed filter, written in the set's most costly characters,
   with a state at the storage window, must fit 1,024 `pico-t` tokens. The
   33.7 re-run at five answers measures that pair for English and Polish, and
   the owner records the window and the two character limits from it in task
   026c. Until then the limits stay 300 and 60 characters and the window task
   029 may assume is 192 pico tokens, the Polish fit at ten answers, which
   still fits at five **[assumption: fewer option lines never cost more
   tokens]**.
5. **No allowed filter fails to fit.** With items 2 to 4, a filter that
   passes construction fits by construction, so the choice of what happens to
   a filter that does not fit is closed. DEC-02 stays the check at model
   activation.

## Consequences

- Section 2.0 states the requirement; REQ-RUNTIME-PROMPTS keeps its wording,
  and section 7 and FILTER-01 carry the character set
  ([section 20](../20-enforcement.md#203-gate-catalog)).
- The planning window falls from English's 640 to Polish's 192 pico tokens
  until the re-run, so a stored English post is cut shorter than the
  2026-11-27 plan allowed. A shorter question or answer limit buys back
  window: at ten answers, a Polish question of 170 characters left a
  256-token window **[measured, M-2026-11-26]**.
- A user cannot write a filter in Ukrainian, Chinese or another non-Latin
  script, nor put an emoji in one. Posts in other languages are still read and
  are not blocked, but no R1 limit is sized for them.
- The example filters and suggestions the app offers are written in English
  and Polish within the set.

## Alternatives

- **English first, Polish best effort (2026-11-27).** A 640-token window, but
  a Polish filter at the longest shape would not fit beside it, and the save
  would need a fit check against the live tokenizer.
- **Limits in bytes.** Bounds Polish, but at 1.85 and 3.0 bytes per
  character a byte limit still admits Ukrainian and Chinese filters that do
  not fit (33.7).
- **Limits in tokens of the most inflating tokenizer.** Exact, but the user
  cannot see a token count while typing, and the limit changes with every
  model.
- **A larger context.** `n_ctx` 2,048 measured 138.9 MB on the floor iPad,
  over the 130 MB cap
  ([M-2026-11-24](../measurements/2026-11-24-decision-runtime-spike/index.md)).
