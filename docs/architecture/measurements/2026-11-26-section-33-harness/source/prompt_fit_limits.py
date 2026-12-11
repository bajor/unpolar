"""Experiment 33.7, second pass: the filter limits that fit pico-t's n_ctx 1,024.

The first pass showed the window is not the binding limit for every script. This
pass measures, per script: the cost of the longest allowed filter alone, the
largest question and answer character limits that fit at candidate windows, and
bytes per character, which is the input to the owner's choice between limits in
characters, bytes or tokens.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, "/Users/m/repos/current/basal")
from transformers import AutoTokenizer  # noqa: E402
from basal import prompt as basal_prompt  # noqa: E402

sys.path.insert(0, str(Path(__file__).parent))
from prompt_fit import (ANSWER_SEED, PAD, QUESTION_SEED, SPIKE, STATES,  # noqa: E402
                        exact_chars, state_at)

N_CTX = 1024
WINDOWS = (0, 128, 256, 384, 448)
ANSWER_COUNT = 10


def whole(tok, state, question, answers) -> int:
    return len(tok(basal_prompt.render(tok, state, question, answers, fmt=2),
                   add_special_tokens=False).input_ids)


def largest(fits, low: int, high: int) -> int:
    """The largest size in [low, high] for which `fits` holds, or low - 1."""
    best = low - 1
    while low <= high:
        middle = (low + high) // 2
        if fits(middle):
            best, low = middle, middle + 1
        else:
            high = middle - 1
    return best


def main() -> int:
    pico = AutoTokenizer.from_pretrained(str(SPIKE / "models/pico"))
    picot = AutoTokenizer.from_pretrained(str(SPIKE / "models/pico-t"))
    rows = []
    for script, source in STATES.items():
        pad = PAD[script]
        q300 = exact_chars(QUESTION_SEED[script], 300, pad)
        a60 = [exact_chars(a, 60, pad) for a in ANSWER_SEED[script]][:ANSWER_COUNT]
        empty_tail = whole(picot, "", q300, a60)
        bytes_per_char = round(len(q300.encode("utf-8")) / len(q300), 3)
        for window in WINDOWS:
            state = state_at(pico, source, window) if window else ""
            base = whole(picot, state, q300, a60)
            max_q = largest(lambda n: whole(picot, state, exact_chars(QUESTION_SEED[script], n, pad), a60) <= N_CTX,
                            1, 300)
            max_a = largest(lambda n: whole(picot, state, q300,
                                            [exact_chars(a, n, pad) for a in ANSWER_SEED[script]][:ANSWER_COUNT]) <= N_CTX,
                            1, 60)
            # with both question and answers scaled together
            max_both = largest(lambda n: whole(picot, state, exact_chars(QUESTION_SEED[script], n, pad),
                                               [exact_chars(a, max(1, n // 5), pad) for a in ANSWER_SEED[script]][:ANSWER_COUNT]) <= N_CTX,
                               1, 300)
            rows.append(dict(script=script, window_pico_tokens=window,
                             longest_filter_picot_tokens=base, fits=base <= N_CTX,
                             max_question_chars_at_60_char_answers=max_q,
                             max_answer_chars_at_300_char_question=max_a,
                             max_question_chars_with_answers_at_a_fifth=max_both,
                             bytes_per_char_question=bytes_per_char,
                             longest_filter_with_no_state_picot_tokens=empty_tail))
    out = SPIKE / "evidence/33-7-filter-limits.json"
    out.write_text(json.dumps(dict(experiment="33.7b", n_ctx=N_CTX, rows=rows),
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{'script':6} {'W':>4} {'longest_filter':>15} {'fits':>5} {'maxQ@60a':>9} {'maxA@300q':>10} {'maxQ(A=Q/5)':>12} {'B/char':>7}")
    for row in rows:
        print(f"{row['script']:6} {row['window_pico_tokens']:4} {row['longest_filter_picot_tokens']:15} "
              f"{str(row['fits']):>5} {row['max_question_chars_at_60_char_answers']:9} "
              f"{row['max_answer_chars_at_300_char_question']:10} "
              f"{row['max_question_chars_with_answers_at_a_fifth']:12} {row['bytes_per_char_question']:7}")
    print(f"\nwrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
