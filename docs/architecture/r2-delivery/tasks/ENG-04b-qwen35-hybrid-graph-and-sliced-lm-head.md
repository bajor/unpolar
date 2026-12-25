---
type: Issue
id: "ENG-04b"
trail: ENG
repository: github.com/bajor/unpolar-inference
depends_on: ["ENG-04", "ENG-03", "FV-02"]
status: Deferred
release: R2
---
# ENG-04b. Qwen3.5 hybrid forward graph, 2-slot GDN+KV state layout, sliced `lm_head`, `TelemetrySink`, and raw-logit parity

**[design choice, 2026-12-24 UTC, [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)]**
Builds the complete Qwen3.5 hybrid forward graphs (`pico-t` on iOS/iPadOS and
`basal-omni-pico` on macOS) inside `crates/unpolar-ggml-runtime` implementing
`unpolar_core::ModelExecutor` over `ENG-04`'s adapters and `ENG-03`'s
tokenizer, with explicit 2-slot hybrid Gated DeltaNet + Attention state copy,
zero-custom-kernel sliced `lm_head`, zero-overhead `TelemetrySink`, and
raw-logit parity against `llama.cpp b12110` before `PERF-R2-02` and `ENG-05`.

## Read first

- [ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md) and
  [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)
- [ENG-04](ENG-04-pluggable-backend-adapters-apple-and-cuda.md),
  [ENG-03](ENG-03-independent-tokenizer-and-deterministic-checks.md), and
  [FV-02](FV-02-static-arena-verify-plan-zero-alloc-and-ffi-kani.md)
- [Section 30.2 Shared design](../../30-inference-placement.md#302-shared-design)
  and [Section 34 Inference optimization](../../34-inference-optimization.md)

## Deliver

1. Implement the `ModelFamily` (`Qwen35Hybrid`) and `DecisionContract`
   (`BasalFormat2`) modules in `unpolar-core` + graph builder in
   `crates/unpolar-ggml-runtime` (existing `ggml` operations only; any missing
   op is recorded as a refusal, never written as a kernel):
   - 24-layer Qwen3.5 hybrid topology: 18 Gated DeltaNet layers + 6 GQA
     Attention layers + RoPE + RMSNorm + SwiGLU + tied/untied `lm_head`
     abstraction + quantized matmul (`Q8_0`, `Q5_K_M`, `Q4_K_M`), plus
     configurable KV/GDN element dtype (`F32`/`F16`/`Q8_0`) in `ExecutionPlan`
     for `O11` carryover.
   - **Explicit 2-slot hybrid state layout (`HybridStateSlots`):** `seq0`
     immutable post-state prefix slot + `seq1` mutable working question slot
     (`18 GDN` `conv1d`/`s_state` blit/memcpy + `6 KV` layers, total `38.54 MiB`
     GDN + `12.00 MiB` KV on `ios-decision`), parameterized behind
     `PrefixReuseStrategy::DualSlotCopy` (leaving `SingleSlotKvTruncate` for
     pure-attention R3 BYOM models), with EN↔PL `active_lang` `seq 0`
     re-prefill and strict prohibition of a 3rd GDN slot on `ios-decision`.
   - **Two static graphs (`PrefillGraph` and `QuestionGraph`, `ADR-0085`):**
     - `PrefillGraph` omits `lm_head` completely (state prefill needs `0`
       logits, saving compute and avoiding full-vocab output allocation).
     - `QuestionGraph` multiplies the last-token hidden state **only** against
       the 2–5 option-code rows via `ggml_get_rows(output.weight,
       option_code_ids[2..5])` (~8,000×–50,000× smaller `lm_head` matvec,
       saving `~1.89 MiB` on macOS and eliminating the `503 MiB` `n_outputs_max`
       trap) while preserving an optional full-logit diagnostic mode for
       top-16 parity verification in `ENG-05`.
   - **Zero-overhead `TelemetrySink` across `PURE-01`:** ZST `NoopTelemetry`
     in production builds and `MachClockTelemetry` (`mach_continuous_time()`)
     in `unpolar-ffi`/`bench/`, populating a flat `#[repr(C)] PhaseTimingsUs`
     struct (`tokenize_us`, `graph_bind_us`, `prefill_compute_us`,
     `state_copy_us`, `question_compute_us`, `readout_us`, `sync_us`,
     `peak_arena_bytes`, `peak_phys_footprint_bytes`).
2. Wire cooperative cancellation (`const uint8_t* cancel_flag` read via
   `AtomicU8::load(Acquire)` -> `ggml_abort_callback` -> `EngineSession<Dirty>`
   cleanup -> `UNPOLAR_STATUS_CANCELLED`) and verify zero
   reallocations inside `eval_item` on both Steady State Arena and frozen
   `ggml_backend_sched_reserve` Compute Scratch.
3. Verify numerical parity live against `macos-cpu-ref` and the still-present
   `llama.cpp b12110` runtime (before `ENG-05` freezes the reference fixtures
   and removes `llama.cpp`) across `DEC-01` golden vectors,
   `n_ubatch`/`n_batch` chunk boundaries (`63/64/65/511/512/513` tokens),
   multi-question (`1/3/9`) + EN↔PL switches, plus physical `floor-ipad`
   (`<= 124 MiB`, `< 115 MiB` real-load gate) and `floor-mac` (`<= 730 MiB`
   XPC) runs (`PERF-01`, `PERF-11`). Enforce binding raw option-logit parity
   (`max_abs_diff <= 1e-2` CPU and Metal, calibrated tightest passing band
   recorded for `ENG-05`).

## Verification and acceptance

- Both `pico-t` (`ios-decision`, `macos-cpu-ref`) and `basal-omni-pico`
  (`macos-decision`, `macos-cpu-ref`) build and execute end-to-end on the Rust
  core through `ggml` operations alone (zero `llama_model`/`llama_context`).
- `PrefillGraph` runs zero `lm_head` ops and `QuestionGraph` computes logits
  only for the 2–5 option codes, matching full-vocab option logits within
  floating-point rounding (`<= 1e-5`).
- Multi-question (`1/3/9`) + EN↔PL language-switch `seq_copy` matches
  full-prompt decode within `MODEL-05 <= 0.01` probabilities and calibrated
  raw option-logit tolerance; `n_ubatch`/`n_batch` boundary lengths
  (`63/64/65/511/512/513`) pass cleanly.
- Physical `floor-ipad` and `floor-mac` runs meet `PERF-01`, `PERF-11`,
  `TCB-01` draft ceilings, and `PhaseTimingsUs` telemetry populates every
  sub-phase with `0 B` Rust heap alloc in `strict-alloc-audit`.
