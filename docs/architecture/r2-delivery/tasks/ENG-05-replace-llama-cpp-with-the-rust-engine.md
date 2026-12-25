---
type: Issue
id: "ENG-05"
trail: ENG
repository: github.com/bajor/unpolar-inference
depends_on: ["ENG-04b", "ENG-06", "PERF-R2-02", "FV-03", "DEAD-R2-01", "ARCH-SYNC-R2-01"]
owner_gate: true
status: Deferred
release: R2
---
# ENG-05. Replace llama.cpp with the project's own Rust engine on existing kernels

**[user requirement, 2026-12-18 UTC]** In R2 the project's own Rust engine
replaces llama.cpp, and the project writes no kernel
([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)). This
card freezes llama.cpp's readouts, qualifies the Rust core of ENG-04 on both
floor devices, then removes llama.cpp's model layer and `BasalRuntime` in
one change. R2 is not released before this card merges.

## Read first

- [ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md),
  [ADR-0074](../../adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md), and
  [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)
- [ENG-04](ENG-04-pluggable-backend-adapters-apple-and-cuda.md) and
  [ENG-04b](ENG-04b-qwen35-hybrid-graph-and-sliced-lm-head.md), which
  build the GGUF loader, backend adapters, and Qwen3.5 forward graphs
- [ENG-05b](ENG-05b-unpolar-rust-engine-cutover-and-uvocab.md), which cuts over
  `github.com/bajor/unpolar` onto this MAJOR `DecisionKit` release
- [ENG-06](ENG-06-r2-release-holds-no-llama-cpp.md), whose REL-01 fixture
  keeps R2 from shipping before this card
- [Section 34.6](../../34-inference-optimization.md#346-gate-g1-patch-llamacpp-or-write-an-engine),
  Gate G1, decided for this engine
- [PERF-R2-02](PERF-R2-02-engine-configuration-performance-matrix.md),
  which measures every engine configuration of the device pool (PERF-13)
- [FV-03](FV-03-uvocab-kani-fuzz-dti-tla-tcb01-and-engine-skill.md) and
  [ADR-0080](../../adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md),
  which deliver Static Arena `verify_plan`, `FORM-01`, `FORM-02`, and blocking
  `TCB-01`
- MODEL-05, PERF-08, TOK-01, REL-01, BUILD-01, PERF-13, FORM-01, FORM-02, and
  TCB-01 in the [gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Freeze the reference before anything is removed ([ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)):
   commit under `contract/` in `github.com/bajor/unpolar-inference` BOTH
   calibrated probabilities AND **raw pre-temperature option logits** (plus
   last-position top-16 logits / cosine similarity) of `llama.cpp b12110` on
   `floor-mobile` and `floor-mac` (with build digests) across: `DEC-01` golden
   vectors, `n_ubatch`/`n_batch` chunk boundaries (`63/64/65/511/512/513`
   tokens), multi-question (`1/3/9`) + EN↔PL language-switch `seq_copy` vs
   full-decode, and the committed `071b` 200–300 post PL+EN corpus
   (`bench/fixtures/picot-golden-pl-en.jsonl`), preventing softmax saturation
   from hiding logit bugs.
2. Qualify `ios-decision` on `floor-mobile` and `macos-decision` on
   `floor-mac` with `ENG-04b`'s graphs: binding raw option-logit
   `max_abs_diff <= 1e-2` (with top-16 last-position logit cosine similarity
   reported), `MODEL-05` calibrated prob diff `<= 0.01`, `071b` corpus
   Flip Rate `<= 0.5%` (target `0%`) and `Delta ECE <= 0.005`, `PERF-01`,
   `PERF-08` (including `MTL0` GPU-execution proof and `wired_memory_delta_mib`
   on Mac), `PERF-11`, `TOK-02`, `BUILD-01`, `FORM-01`, `FORM-02` (including
   `ASan`/`UBSan`/`TSan`), blocking `TCB-01` (`measured_residual_mib <=
   total_tcb_mib`, `0 B` Rust heap alloc in `strict-alloc-audit`,
   backend-aware `malloc_get_all_zones` + monotonic slope `<= 0` check),
   **mandatory re-run of `078p` real-load Safari tab pressure (`12–15` tabs,
   `< 115 MiB`, `0` Jetsam kills, bounded `ru_majflt`)**, tightening
   `allocator_slack_mib` in `contract/hardware-tcb.yaml` to the real measured
   value + at most `2.00 MiB` margin ([ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md)),
   with M1 to M3 recorded against B0, and `PERF-13` over every active R2
   configuration of the matrix, whose passing run becomes each configuration's
   first baseline and milestone `cumulative_anchor` on the Rust engine. This
   card builds the Rust core's `PERF-08` settings check that section 20.3
   states from `ENG-05`
   ([section 34.2](../../34-inference-optimization.md#342-metrics)).
3. After the owner approves the qualification record, one change removes
   llama.cpp's model layer, `BasalRuntime`, their XCFrameworks
   (`LlamaRuntime`, `LlamaReference`) and any choice of engine, bumps
   `contract/VERSION` MAJOR (`MODEL-08`, `REL-02`) because removing
   `BasalRuntime` is a breaking module change consumed by
   [ENG-05b](ENG-05b-unpolar-rust-engine-cutover-and-uvocab.md) in
   `github.com/bajor/unpolar`, and turns on the `MODEL-05`, `PERF-08`, and
   `TOK-01` mechanisms that section 20.3 states from `ENG-05`. `ENG-06`'s
   seeded `REL-01` fixture passes for this `DecisionKit` release; the live R2
   closure passes `REL-01` once `ENG-05b` pins it in `unpolar`. `DecisionKit`
   is then the Swift 6 facade (`~Copyable` + `actor`) over the Rust core alone.
4. `BUILD-01` enforces `forbidden_links` (`LlamaRuntime`, `libllama`) and
   `forbidden_symbols` (`_llama_model_`, `_llama_init_`, `_llama_decode`,
   `_llama_vocab_` — never colliding with Rust `LlamaBpe`).

## Verification and acceptance

- Both profiles pass binding raw option-logit parity (`max_abs_diff <= 1e-2`,
  with top-16 logit cosine similarity reported), `MODEL-05` (`<= 0.01`
  calibrated probabilities against the frozen fixtures), `071b` corpus
  `Flip Rate <= 0.5%` and `Delta ECE <= 0.005`, `PERF-01`, `PERF-08`, `PERF-11`,
  `078p` real-load Safari tab pressure, and `TCB-01` before the removal, and
  every measured configuration of the matrix has a `PERF-13` record.
- After the removal, `BUILD-01` finds no `LlamaRuntime`/`libllama` link and no
  `_llama_model_`/`_llama_decode`/`_llama_vocab_` symbol in any R2 artifact,
  `ENG-06`'s seeded `REL-01` fixture passes for this `DecisionKit` release, and
  no source file names `BasalRuntime`.
- A seeded build that links llama.cpp's model layer fails BUILD-01, and a
  seeded R2 closure holding `LlamaRuntime` fails REL-01.
- If either profile fails qualification, nothing is removed and the card
  is blocked; R2 is not released, and the R1 runtime stays until both pass.
