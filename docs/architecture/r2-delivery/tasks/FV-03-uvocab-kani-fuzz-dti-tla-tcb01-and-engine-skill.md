---
type: Issue
id: "FV-03"
trail: FV
repository: github.com/bajor/unpolar-inference
depends_on: ["ENG-03", "ENG-04b", "FV-02", "PERF-R2-02"]
status: Deferred
release: R2
---
# FV-03. `.uvocab` v1 `Kani`/`Miri`/`cargo-fuzz`, `EngineSessionIsolation.tla`, blocking `TCB-01`, and `verify-engine-formal` skill

**[user requirement, 2026-12-21 UTC]** Completes engine-side formal
verification and blocking hardware-TCB calibration before `ENG-05` replaces
`llama.cpp` ([ADR-0080](../../adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md)).

## Read first

- [ADR-0080](../../adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md) and [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)
- [ENG-03](ENG-03-independent-tokenizer-and-deterministic-checks.md), [ENG-04](ENG-04-pluggable-backend-adapters-apple-and-cuda.md), [ENG-04b](ENG-04b-qwen35-hybrid-graph-and-sliced-lm-head.md), [FV-02](FV-02-static-arena-verify-plan-zero-alloc-and-ffi-kani.md), and [PERF-R2-02](PERF-R2-02-engine-configuration-performance-matrix.md)
- Draft skill [`verify-engine-formal`](../../../agents/unpolar-inference/.agents/skills/verify-engine-formal/SKILL.md)
- `FORM-01`, `FORM-02`, `TCB-01`, and `PERF-13` in the [gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Extend `FORM-02` in `github.com/bajor/unpolar-inference` ([ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)):
   - **Parametric small-`N` `Kani` + pure-slice `Miri`** harnesses over
     `UvocabView::from_bytes(&[u8])` (256-byte header, `normalizer_id`/flags,
     section `(offset, len)` bounds `<= file_len`, `8 B`/`4 B` alignment on
     `aarch64`, open-addressed `piece_hash_table` termination `occupied <
     capacity = 2^k` proved symbolically at `capacity <= 8` with inductive
     step), and `StreamingBudgetTracker` for the 2-pass `<= 16 MiB` compiler
     state machine;
   - **Committed deterministic `cargo-fuzz` + `proptest` differential fuzzer**
     exercising `.uvocab` v1 and GGUF parsers up to 250k vocabularies **and**
     differentially fuzzing `unpolar-tokenizer` against Hugging Face
     `tokenizers` / `llama_tokenize` (NFD Polish, ZWJ emoji, invalid UTF-8,
     nested special tokens asserting `encode_ordinary` emits zero special IDs,
     and 2,400 B worst-case inputs asserting linear time and `0 B` hot-path
     alloc) in `cargo xtask check-formal` on PR Stage `B`, Nightly, and release.
2. Add `formal/tla/EngineSessionIsolation.tla` (`FORM-01`, checked via pinned
   JRE/TLC and `/statechart`) modeling `PrefillChunk`, `EvalChunk`, `seq_copy`,
   `LangSwitchReprefill` (EN↔PL `seq 0` re-prefill), mid-op `AbortToDirty`
   (`ggml_abort_callback`), `SupersedeTimeout`, `Reset`, `Evict`, and `Reload`
   over the Rust core of `ENG-04b`, proving zero cross-item KV/GDN state leak
   (`A, B, A` isolation) and no stale generation writing results, paired with a
   stateful `proptest` trace-refinement suite driving the real `unpolar-ffi`
   handle while poisoning KV+GDN arena bytes between sessions
   ([ADR-0083](../../adr/0083-withdraw-deterministic-inference.md),
   [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)).
3. Wire blocking gate **`TCB-01`** into `make check-device-perf` (`PERF-11`),
   building on [PERF-R2-02](PERF-R2-02-engine-configuration-performance-matrix.md)'s
   `cargo xtask perf-matrix compare` (`PERF-13`) `TCB-01` check:
   - verify `certified_arena_mib`, `measured_residual_mib = engine_peak_mib - certified_arena_mib`
     (on empty-cache `bench/` runs; `product_reserve_mib` checked separately in
     `verify_plan`), and `tcb_headroom_mib = total_tcb_mib - measured_residual_mib`
     against `contract/hardware-tcb.yaml` (with `calibrated_on` metadata and
     stale-slack warning when `tcb_headroom_mib > stale_slack_warn_mib`) on
     `floor-mobile` and `floor-mac`, failing (blocking merge/release) on
     `tcb_headroom_mib < 0`, `null` TCB entries on release,
     `HOT_PATH_VIOLATIONS > 0`, or backend-aware `native_alloc_stability`
     failure (`malloc_get_all_zones` + monotonic slope over iter `10..100..200`,
     `@autoreleasepool` on Metal, [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md));
   - publish the Static Arena vs TCB residual split in `unpolar-performance`
     reports (`PERF-12`, `pamiec.html` / `raporty.html`).
4. Generate and qualify `.agents/skills/verify-engine-formal/SKILL.md` using
   `create-formal-verification-skill` (from the draft), recording exact covered
   files and `sync_commit`, and wire `sync_commit` drift detection into
   `verify_inference_contract.py`.

## Verification and acceptance

- `cargo xtask check-formal` (parametric small-`N` Kani with `30 min` timeout,
  Miri, `ASan`/`UBSan`/`TSan` over the compiled `ggml` boundary, and
  `cargo-fuzz` + BPE differential corpus), `/statechart` on
  `EngineSessionIsolation.tla`, and `TCB-01` (including backend-aware
  `malloc_get_all_zones` + `@autoreleasepool` on Metal and non-positive
  `ledger_phys_footprint` monotonic slope `<= 0` across iter `10..100..200`) on
  `floor-mobile` and `floor-mac` all pass with zero errors.
- Seeded breaks each fail deterministically:
  - removing `occupied < capacity` in `.uvocab` v1 fails `FORM-02`;
  - removing state clear on `cancel` yields a `/statechart` counterexample in
    `EngineSessionIsolation.tla`;
  - lowering `total_tcb_mib` below measured residual fails blocking `TCB-01`;
  - editing a covered Rust file without updating `sync_commit` flags drift.
