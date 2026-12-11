# M-2026-11-26 experiment 33.7: prompt fit for the window and the filter limits

**Experiment:** [33.7](../../33-r1-experiments.md#337-prompt-fit-for-the-storage-window-and-the-filter-limits).
Which storage window and which filter limits fit `pico-t`'s `n_ctx` 1,024 in
the worst case? Host only, no device.

**Result: fail for a single limit that serves every script, pass for
English.** No window and no current filter limit fit 1,024 `pico-t` tokens
for every fixture script. **English fits comfortably: a 640-token window with
the longest allowed filter, or the full 300-character question and
60-character answers at a 448-token window.** Polish fits at 192. Ukrainian,
Chinese and an emoji-heavy post do not fit at any window, including a window
of zero.

**[owner, 2026-11-27]** The product is English first, with Polish a
nice-to-have, so the English row governs R1 and the Polish row is the cost of
the nice-to-have. The non-Latin rows are informational: no shipped filter set
targets those scripts.

**[superseded 2026-12-05]** R1 is now built for English and Polish, so the
Polish row governs, and filters may use only an English and Polish character
set; every "English first" owner line below is historical
([ADR-0053](../../adr/0053-english-and-polish-filters.md)).

Captured 2026-11-26 UTC on the floor Mac. Inputs, tools and digests:
[M-2026-11-26 harness](../2026-11-26-section-33-harness/index.md).

## 1. Method as run

The storage window is counted in **pico** tokens
([capture window](../../09-data-architecture.md#capture-window)), so a state
text was cut to exactly W pico tokens and then rendered and counted with
`pico-t`'s tokenizer, which is what an iOS prompt must fit. Each prompt is the
production template rendered by `basal.prompt.render` at the pinned revision,
one state and one filter at its longest allowed shape: a question of exactly
300 characters and ten answers of exactly 60 characters
([section 20](../../20-enforcement.md), `FilterDefinition` limits of
[section 7](../../07-module-catalog-contracts.md)). Polish and English states
are the M-2026-11-24 fixture posts, unchanged. Ukrainian, Chinese and emoji
states and filters are synthetic, written for this experiment.

Tools: [`prompt_fit.py`](../2026-11-26-section-33-harness/source/prompt_fit.py)
and
[`prompt_fit_limits.py`](../2026-11-26-section-33-harness/source/prompt_fit_limits.py).

**[Erratum, 2026-12-09, ADR-0064]** Inspection of the archived
`prompt_fit.py` (lines 30–38, 68, 75–78, 96) found that it stripped every
Polish diacritic (`bytes_per_char == 1.000`) and padded with ASCII `"x"`,
which does not match `evidence/33-7-filter-limits.json`
(`bytes_per_char_question: 1.087`). Moreover, worst-case allowed strings of
dense Polish diacritics and punctuation can exceed `n_ctx = 1,024` under
character limits alone. Experiment 33.7 must be re-run with real diacritic
and worst-case punctuation inputs and the exact reproducing script committed;
filter construction now enforces an exact `pico-t` token fit check.

## 2. The whole prompt against `n_ctx` 1,024

Tokens of the whole prompt, `pico-t`, longest allowed filter. **[measured]**

| Window (pico tokens) | pl | en | uk | zh | emoji |
|---:|---:|---:|---:|---:|---:|
| 0 (no state) | 722 | 301 | 1,817 | 2,761 | 1,811 |
| 128 | **905** | 433 | 2,434 | 3,429 | 1,973 |
| 192 | **994** | 498 | 2,723 | 3,755 | 2,049 |
| 256 | 1,081 | 565 | 3,031 | 4,070 | 2,134 |
| 384 | 1,262 | 696 | 3,631 | 4,728 | 2,289 |
| 448 | 1,348 | 760 | 3,945 | 5,071 | 2,372 |
| 512 | 1,436 | 826 | 4,231 | 5,386 | 2,449 |
| 640 | 1,621 | **957** | 4,855 | 6,042 | 2,610 |
| 768 | 1,796 | 1,089 | 5,436 | 6,718 | 2,769 |

Bold is the largest window of that script that fits 1,024.

- **Polish: 192 pico tokens.** 256 overruns by 57 tokens.
- **English: 640 pico tokens.**
- **Ukrainian, Chinese, emoji: no window fits, not even zero.**

## 3. Why the non-Latin scripts cannot fit

`pico-t` keeps 40,000 of pico's 248,320 tokens, chosen by a Latin, digit,
punctuation, whitespace and emoji rule
([section 8.10](../../08-ml-architecture.md#810-one-training-derived-ios-model)),
so Cyrillic and Han text falls back to byte tokens. **[measured]** State
tokens per pico token:

| Script | `pico-t` tokens per pico token | UTF-8 bytes per character |
|---|---:|---:|
| Polish | 1.387 to 1.430 | 1.087 |
| English | 1.021 to 1.027 | 1.000 |
| Ukrainian | 4.709 to 4.812 | 1.850 |
| Chinese | 5.109 to 5.211 | 3.000 |
| Emoji post | 1.234 to 1.258 | 1.627 |

The Polish figure reproduces the 1.39 to 1.45 of
[M-2026-11-24](../2026-11-24-decision-runtime-spike/index.md) independently.

The binding term is not the window, it is the filter. One filter at the
longest allowed shape costs, in `pico-t` tokens: Polish 722, English 301,
Ukrainian 1,817, Chinese 2,761, emoji 1,811. The question alone costs 133
(pl), 64 (en), 555 (uk), 884 (zh) and 339 (emoji) tokens for its 300
characters, and one 60-character answer costs up to 51, 18, 119, 180 and 148.
Ten Ukrainian answers alone are about 1,190 tokens, more than the whole
context.

## 4. The limits that would fit

Largest limit that fits 1,024 with the other limit held at its maximum.
**[measured]**

| Script | Window | Max question characters (answers at 60) | Max answer characters (question at 300) |
|---|---:|---:|---:|
| pl | 128 | 300 | 60 |
| pl | 256 | 170 | 54 |
| pl | 384 | 0 | 36 |
| pl | 448 | 0 | 27 |
| en | 448 | 300 | 60 |
| uk | 0 | 0 | 20 |
| uk | 128 | 0 | 0 |
| zh | 0 | 0 | 1 |
| emoji | 128 | 0 | 28 |
| emoji | 448 | 0 | 0 |

The template with a two-option, one-character filter costs 61 `pico-t` tokens
and 60 pico tokens, against the 37 tokens the architecture records for the
template, system message and `State:` prefix alone **[measured]**.

## 5. What this changes

1. **The window that section 30.5 and task 029 may assume depends on which
   language has to fit at the longest filter.** With the current character
   limits and `n_ctx` 1,024 it is **640 pico tokens for English** and
   **192 for Polish**, not a number between 128 and 768 chosen in advance.
   **[owner, 2026-11-27]** The product is English first with Polish as a
   nice-to-have, so 640 is the planning number and 192 is the number a
   Polish post costs. A single budget that serves both is 192; a budget that
   serves English and degrades gracefully in Polish is 640 with a saving-time
   check, which is the third option in item 2.
2. **REQ-RUNTIME-PROMPTS needs the owner decision that 33.7 names.** Limits in
   characters cannot bound a prompt whose tokenizer drops the script. The
   choices the experiment lists are: limits counted in bytes, limits counted in
   the tokens of the most inflating shipped tokenizer, or rejecting a filter
   that does not fit when it is saved (TOK-01 assertion 3). Only the last two
   cover Ukrainian and Chinese, because at 1.85 and 3.0 bytes per character a
   byte limit still admits filters that do not fit.
3. **A user writing filters in Cyrillic or Han cannot be served by `pico-t` at
   `n_ctx` 1,024 at all**, whatever the window. That is a product statement, not
   only a limit: either those filters are rejected at save time with a reason,
   or the iOS model changes (33.16), or `n_ctx` grows, which M-2026-11-24
   measured at 138.9 MB for `n_ctx` 2,048, over the 130 MB cap.
4. The owner also decides what an emoji-dense post implies: the state inflates
   only 1.25 times, but an emoji-dense **filter** does not fit.

**No value here is written into `perf/budgets.yaml` or `profiles.yaml`**
(rule 1 of [section 33.1](../../33-r1-experiments.md#331-rules-for-every-experiment)).

## Evidence

[`evidence/`](evidence/) holds every counted row: `33-7-prompt-fit.json` (window against script) and `33-7-filter-limits.json` (the limit search).
