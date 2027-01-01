---
type: Issue
id: "ENG-04b"
trail: ENG
repository: github.com/bajor/unpolar-inference
depends_on: ["ENG-04", "ENG-03", "FV-02"]
owner_gate: false
status: Deferred
release: R2
---
# ENG-04b. Qwen3.5 hybrid forward graph, 2-slot GDN+KV state layout, sliced `lm_head`, `TelemetrySink`, and centered-logit parity

**[design choice, 2026-12-24 UTC, [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)]**
Builds the complete Qwen3.5 hybrid forward graphs (`pico-t` on iOS/iPadOS and
`basal-omni-pico` on macOS) inside `crates/unpolar-ggml-runtime` implementing
`unpolar_core::ModelExecutor` over `ENG-04`'s adapters and `ENG-03`'s
tokenizer, with explicit 2-slot hybrid Gated DeltaNet + Attention state copy,
zero-custom-kernel sliced `lm_head`, zero-overhead `TelemetrySink`, and
two-process centered option-logit parity against `llama.cpp b12110` before
`PERF-R2-02` and `ENG-05`.

## Read first

- [ADR-0075](../../adr/0075-r2-rust-engine.md) and
  [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)
- [Qwen3.5 GGUF contract](../../specs/qwen35-gguf-contract.yaml) and
  [Unpolar FFI ABI contract](../../specs/unpolar-ffi-abi.md)
- [ENG-04](ENG-04-pluggable-backend-adapters-apple-and-cuda.md),
  [ENG-03](ENG-03-independent-tokenizer-and-deterministic-checks.md), and
  [FV-02](FV-02-static-arena-verify-plan-zero-alloc-and-ffi-kani.md)
- [Section 30.2 Shared design](../../30-inference-placement.md#302-shared-design)
  and [Section 34 Inference optimization](../../34-inference-optimization.md)

## Deliver

1. Implement the `ModelFamily` (`Qwen35Hybrid`) and `DecisionContract`
   (`BasalFormat2` prompt rendering, `\u{200B}` neutralization, and
   `OptionLogits::into_probs` calibration — `[design choice]`: kept
   authoritatively in `crates/unpolar-core`, not duplicated in Swift
   `DecisionKit`, so R3's Rust `unpolar-host` reuses the exact same
   `DecisionContract` and calibration logic) modules in `unpolar-core` + graph
   builder in
   `crates/unpolar-ggml-runtime` strictly following the op sequence and tensor
   contract of [`qwen35-gguf-contract.yaml`](../../specs/qwen35-gguf-contract.yaml)
   (existing `ggml` operations only; any missing op is recorded as a refusal,
   never written as a kernel):
   - Dynamic Qwen3.5 hybrid topology derived from `AdmittedModel` GGUF metadata
     (`block_count` and `full_attention_interval`, requiring
     `full_attention_interval >= 2 && block_count >= full_attention_interval &&
     block_count % full_attention_interval == 0` and agreeing with optional
     `qwen35.attention.recurrent_layers` — yielding 18 GDN + 6 GQA on R2
     `pico`/`pico-t` without hardcoding `24 / 18 / 6`) strictly matching
     [`qwen35-gguf-contract.yaml`](../../specs/qwen35-gguf-contract.yaml):
     Gated DeltaNet layers (`ggml_ssm_conv`, `ggml_transpose`, per-head
     `ggml_l2_norm`, pre-transformed FP32 `ssm_a` = `-exp(A_log)` with zero
     `ggml_exp`/`ggml_neg`, non-in-place `ggml_gated_delta_net` +
     `ggml_view_4d` + `ggml_cpy` state writeback, `ggml_rms_norm` + `ggml_scale`
     gated RMSNorm) + 6 GQA Attention layers (`QK-norm`, partial
     `GGML_ROPE_TYPE_NEOX` `mode = 2` using `qwen35.rope.dimension_sections`,
     sigmoid output gating) + RMSNorm + SwiGLU + tied/untied `lm_head` fallback
     + quantized matmul (`FileQuantRecipe`: `Q8_0`, `Q5_K_M`, `Q4_K_M` over
     per-tensor `QuantFormat` `F32`/`F16`/`BF16`/`Q8_0`/`Q6_K`/`Q5_K`/`Q4_K`).
     Lock **GDN recurrent/conv state dtype to `F32`** throughout R2; keep KV
     cache element dtype configurable (`F32`/`F16`/`Q8_0`) in `ExecutionPlan`
     for `O11` carryover.
   - **Explicit hybrid state layout (`HybridStateSlots`):** **unified 1-slot
     KV cache** (`n_ctx` shared across `seq0` prefix `[0..n_prefix)` and `seq1`
     suffix `[n_prefix..n_prefix + n_q)`, `12.00 MiB` iOS / `24.00 MiB` macOS,
     matching `kv_unified: true` in `contract/profiles.yaml`) **plus 2-slot
     GDN recurrent/conv state** (`seq0` immutable post-state prefix slot +
     `seq1` mutable working question slot across 18 GDN layers, `38.54 MiB`),
     parameterized behind `PrefixReuseStrategy::DualSlotCopy` (default in R2;
     optional `PrefixReuseStrategy::SystemPrefix3Slot` for
     section 34.5 lead 7's 37-token system prefix — gated fail-closed by
     per-profile `allow_system_prefix_slot: bool` [default `false`; `true` on
     `macos-decision`, `false` on `ios-decision` and `macos-cpu-ref`, and
     opt-in for R3 desktop profiles in `engine-build-config.yaml`];
     and `SingleSlotKvTruncate` for pure-attention R5 BYOM models). On Metal
     (`macos-decision`), mandate **`ggml_backend_synchronize` BEFORE
     `ggml_backend_tensor_copy`** (or `ggml_backend_tensor_copy_async` on the
     same queue) for `seq0 -> seq1` copies so in-flight GPU prefill writes
     finish before reading `seq0` (never bare host `memcpy` into in-flight GPU
     buffers). Enforce caller-orchestrated EN↔PL `LangSwitchReprefill`
     (`reset_or_cancel()` + `prefill(new_lang_tokens, new_lang)`, keeping
     `EngineSession` tokenizer-free per `ENG-02a`) and strictly forbid a 3rd
     GDN slot on `ios-decision`.
   - **Two static graphs (`PrefillGraph` and `QuestionGraph`) behind
     `GraphProvider` (`ADR-0085`):**
     - Route graph construction/lookup through an internal `GraphProvider`
       trait in `unpolar-ggml-runtime` (implementing `RebuildGraphProvider`
       with `graph_context_slots = K = 1` + `ggml_reset` in `ENG-04b`, while
       budgeting `K * graph_context_meta_bytes` in `verify_plan` so `O12` can
       drop in `BucketedGraphCacheProvider` for `K > 1` shape-bucketed cached
       graphs without rewriting `ENG-04b`).
     - `PrefillGraph` omits `lm_head` completely (state prefill needs `0`
       logits, saving compute and avoiding full-vocab output allocation).
     - `QuestionGraph` resolves the output projection via explicit fallback
       `tensor("output.weight").or_else(|| tensor("token_embd.weight"))` and
       multiplies the last-token hidden state **only** against the 2–5
       option-code rows via `ggml_get_rows(lm_head_weight,
       option_code_ids[2..5])` (~8,000×–50,000× smaller `lm_head` matvec,
       saving `~1.89 MiB` on macOS and eliminating the `503 MiB` `n_outputs_max`
       trap) while preserving an optional full-logit diagnostic mode (dequantized
       to `F32`) for indexing proof (`<= 1e-5`) and top-16 parity verification
       in `ENG-05`.
   - **Feature-gated `DebugTap` (`#[cfg(feature = "debug-tap")]`) for
     layer-by-layer parity (`ENG-04c`):** wire upstream
     `ggml_backend_sched_set_eval_callback` behind non-default Cargo feature
     `debug-tap` (forbidden in release artifacts by `BUILD-01`, excluded from
     `strict-alloc-audit` since diagnostic callbacks serialize summaries on
     heap, `0 B` / zero overhead when disabled) capturing the canonical tap
     points and `llama.cpp b12110` name mapping in
     [`qwen35-gguf-contract.yaml`](../../specs/qwen35-gguf-contract.yaml) so
     [ENG-04c](ENG-04c-debug-tap-layer-by-layer-parity-verification.md) can
     pinpoint any layer divergence against `llama.cpp b12110` in minutes.
   - **Strictly dev-only `TelemetrySink` (`#[cfg(feature = "dev-telemetry")]`, zero user tracking):**
     zero-byte ZST `NoopTelemetry` is the **only** implementation compiled into
     production builds (`toolchain.forbidden_release_features: [debug-tap,
     dev-telemetry]`, enforced by `BUILD-01`); `MachClockTelemetry` /
     `ClockTelemetry` (`mach_continuous_time()` on Darwin, monotonic clock on
     Linux) compiles **only** under non-default `--features dev-telemetry` in
     local `bench/`, `decisions`, `PERF-13`, and `opt-trial` harnesses to
     populate the 7-phase `#[repr(C)] PhaseTimingsUs` struct (`tokenize_us`,
     `graph_bind_us`, `prefill_compute_us`, `state_copy_us`,
     `question_compute_us`, `readout_us`, `sync_us`, `peak_arena_bytes`,
     `peak_phys_footprint_bytes`). In production builds (without
     `dev-telemetry`), `unpolar_session_prefill` and
     `unpolar_session_eval_question` fail closed with
     `UNPOLAR_STATUS_INVALID_ARG` if `timings_out != NULL`, guaranteeing zero
     per-post timing collection, zero disk/network telemetry, and zero user
     tracking by construction.
2. Wire cooperative cancellation using the non-actor `CancelFlag`
   (`const uint8_t* cancel_flag` read via `AtomicU8::load(Acquire)` per
   [`unpolar-ffi-abi.md`](../../specs/unpolar-ffi-abi.md) ->
   `ggml_abort_callback` on CPU **and** explicit Rust-side polling between
   prefill chunks and questions on Metal -> `EngineSession<Dirty>` cleanup ->
   `UNPOLAR_STATUS_CANCELLED`), run dominant-graph `ggml_backend_sched_reserve`
   once at load (with `ENG-04`'s `ggml-alloc.c` capacity retention patch for
   `n_nodes_cap`/`n_leafs_cap`), and assert **`vbuffer_realloc_count == 0`**
   inside `eval_item` on both Steady State Arena and frozen Compute Scratch.
3. Verify numerical parity in **two separate processes** (preserving disjoint
   `UnpolarEngine` / `UnpolarReference` vs `LlamaRuntime` linkage) and run real
   `DecisionKit` sanitizer coverage (moved from `FV-02` where the real forward
   graph did not yet exist):
   - Emit and validate the frozen reference fixtures under `POL-01`-protected
     **`perf/parity-ref-b12110-{floor-mobile,floor-mac}.jsonl`** (kept outside
     `contract/` so parity fixture refreshes do not force a `MODEL-08` MAJOR
     bump) strictly conforming to `reference_anchor.parity_record_key_schema`
     in [`engine-classification-parity.example.yaml`](../../specs/engine-classification-parity.example.yaml)
     (`partition_fields: [model_sha256, profile, backend]`,
     `item_execution_key: [corpus_id, item_id, filter_id, lang, prompt_sha256,
     n_batch, n_ubatch, seq_copy_count, session_step_index]`, and
     `require_exact_pre_logit_fields: [token_ids, state_end, option_code_ids]`,
     so `CLASS-R2-01` and `ENG-CLI-03` `unpolar-dev eval --compare-ref` share
     one unambiguous row key from the first Apple capture) and the `decisions
     check-parity` CLI subcommand feeding identical post-NFC `token_ids` to
     compare Rust outputs against `llama.cpp b12110` across `DEC-01` golden
     vectors, `n_ubatch`/`n_batch` chunk boundaries (`63/64/65/511/512/513`
     tokens), and multi-question (`1/3/9`) + EN↔PL `LangSwitchReprefill`
     switches.
   - Enforce **centered option-logit parity**
     `|(z_i - mean(z))_rust - (z_i - mean(z))_ref|` (eliminating constant
     softmax-invariant logit shifts) and report same-device/same-kernel parity
     separately from cross-backend (`macos-decision` Metal vs `macos-cpu-ref`
     CPU) parity (`max_abs_diff <= 1e-2` same-device/same-kernel; note the
     `F32` vs `vec_dot_q8_0_q8_0` `lm_head` parity note in
     `qwen35-gguf-contract.yaml`; calibrated tightest passing band recorded for
     `ENG-05`).
   - Run physical `floor-ipad` (`<= 124 MiB`, `< 115 MiB` real-load gate) and
     `floor-mac` (`<= 730 MiB` IPC) runs (`PERF-01`, `PERF-11`) and re-calibrate
     `ios-decision.allocator_slack_mib` in `formal/hardware-tcb.yaml` once real
     `unpolar-ggml-runtime` (`ggml_context` + `ggml_backend_sched_new`) is
     wired.
   - Run `ASan` + `UBSan` + `TSan` over real `DecisionKit` Swift↔Rust
     `eval_item` + `cancel` (`CancelFlag`) + `unload` + concurrent
     `PromptFitPort` tests (CPU-only `UnpolarReference`, completing the
     end-to-end `DecisionKit` sanitizer verification deferred from `FV-02`).

## Verification and acceptance

- Both `pico-t` (`ios-decision`, `macos-cpu-ref`) and `basal-omni-pico`
  (`macos-decision`, `macos-cpu-ref`) build and execute end-to-end on the Rust
  core through `ggml` operations alone (zero `llama_model`/`llama_context`),
  matching [`qwen35-gguf-contract.yaml`](../../specs/qwen35-gguf-contract.yaml)
  with unified 1-slot KV + 2-slot `F32` GDN and Metal
  `ggml_backend_synchronize` before `ggml_backend_tensor_copy` (or
  `ggml_backend_tensor_copy_async`).
- `PrefillGraph` runs zero `lm_head` ops and `QuestionGraph` resolves
  `output.weight -> token_embd.weight` fallback and computes logits only for
  the 2–5 option codes, matching full-vocab `lm_head` dequantized to `F32`
  within `<= 1e-5` (indexing proof).
- `decisions check-parity` (with identical post-NFC `token_ids`) passes
  centered option-logit parity
  (`|(z_i - mean(z))_rust - (z_i - mean(z))_ref| <= 1e-2` same-device/same-kernel,
  with cross-backend delta reported separately) and `MODEL-05 <= 0.01`
  probabilities against `perf/parity-ref-b12110-{floor-mobile,floor-mac}.jsonl`
  across `1/3/9` questions, EN↔PL `LangSwitchReprefill`, and
  `63/64/65/511/512/513` boundary lengths.
- Physical `floor-ipad` and `floor-mac` runs meet `PERF-01`, `PERF-11`,
  `TCB-01` draft ceilings, verify the built-in R2 structural wins (`PrefillGraph`
  skipping `lm_head`, 2–5 row sliced `QuestionGraph` `lm_head` eliminating the
  `503 MiB` virtual logit trap, persistent `ggml_threadpool_t` with zero
  per-split thread creation, and `vbuffer_realloc_count == 0` after
  dominant-graph `sched_reserve`), verify `unpolar-testkit`'s
  `assert_executor_contract` on the real Qwen3.5 executor, populate all 7
  `PhaseTimingsUs` sub-phases under `--features dev-telemetry` with `0 B` Rust
  heap alloc in `strict-alloc-audit`, confirm both `debug-tap` and
  `dev-telemetry` leave zero symbols in release builds (`BUILD-01`) and fail
  closed (`UNPOLAR_STATUS_INVALID_ARG`) on non-NULL `timings_out` in release,
  pass `MOD-01`, and pass `ASan`/`UBSan`/`TSan` on real `DecisionKit`
  `eval_item`/`cancel`/`PromptFitPort` concurrency.
