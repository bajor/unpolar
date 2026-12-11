# M-2026-11-24 harness and tools

Copied unchanged from the spike workspace. They are a feasibility harness, not
product code, and they are kept here so every table in
[REPORT.md](../REPORT.md) can be reproduced. The models, fixtures and raw
evidence stay outside version control; [index.md](../index.md) names their
location, and [REPORT.md](../REPORT.md) section 11 gives the commands.

| File | What it does |
|---|---|
| `probe.c` | The measurement harness. One process runs one configuration and prints a JSONL event per step with the kernel footprint, the peak and the available memory. It decodes token IDs from a fixture file, reads the option-code logits at the last position, applies the calibration temperature, and compares its own llama.cpp tokenization with the reference IDs (TOK-01). Builds for macOS and for `arm64-apple-ios26.0` from the same source |
| `trim_vocab.py` | Builds `pico-t` from a Q8_0 GGUF by the trim rule of [section 8.10](../../../08-ml-architecture.md#810-one-training-derived-ios-model): slices whole Q8_0 rows of the tied `token_embd.weight`, rewrites the tokenizer arrays closed under their merges, remaps the special token IDs, and writes the matching Hugging Face tokenizer and a derivation record |
| `make_fixtures.py` | Renders the format-2 fixtures with the basal engine's own `basal.prompt` at the pinned revision, and writes the whole, head and tail token IDs, the option code IDs and the temperature per prompt. `--english` switches the filter set and post; `--states-from` reuses another run's state texts so two tokenizers are compared on identical text |
| `summarize.py` | Turns the JSONL evidence into the tables of REPORT.md, including the buffer sizes llama.cpp logged, and with `--compare` the largest probability difference between runs of the same fixtures |
| `compare_models.py` | Per prompt, whether two tokenizers produce the same sequence of pieces, and the largest probability difference between the two models |
| `equivalence_fixture.py` | Writes a fixture pair that feeds both models the identical piece sequence, which separates the trim's arithmetic from its effect on tokenization |

## Limits of these tools [verified]

These files are the archived copy and stay unchanged, so fix the live
harness in the spike workspace before the qualifying run
([section 30.10](../../../30-inference-placement.md#3010-the-decision-runtime-spike)).

- `probe.c` treats a missing or unreadable `--fixtures` file exactly like
  no `--fixtures` at all: it prints the full footprint rows, one
  `no-fixtures` event and exit status 0, which reads as a passing
  configuration. On a device the path resolves inside the app container,
  so a wrong path is easy to produce.
- `probe.c` skips any fixture row with fewer than 12 tab-separated fields
  without a diagnostic, and stops reading at 64 rows. One fixture file
  holds 20 rows, so no table here was truncated; a concatenated file
  would be.
- `probe.c` opens `--out` in append mode, so reusing one output file
  across configurations accumulates them in that file.
- `compare_models.py` keys rows by filter id alone and ignores the case
  and item columns, so on an accumulated evidence file it compares the
  last row per filter. No table here comes from it: the probability
  differences in REPORT.md come from `summarize.py`, which keys by item,
  filter and repeat.

The harness needs the llama.cpp headers and libraries of the pinned release.
`probe.c` takes its paths relative to the process container when they are not
absolute, so the same arguments work on the Mac and on a device.
