---
id: "O12a"
trail: O
repository: github.com/bajor/unpolar-inference
depends_on: ["ENG-05", "OPT-GUARD-R2-01"]
optional_inputs: ["O06", "O07", "O10"]
status: Planned
week: "after ENG-05, before O12 closure and the mid-2027 milestone (ADR-0075)"
---
# O12a. ARM ISA (`O06`), `ggml-blas` `25.6 MiB` scratch elimination (`O07`), and `n_ubatch` headroom reinvestment (`O10`) on the Rust engine

**[design choice, 2026-12-29 UTC]** Highest-leverage R2 optimization on
`floor-mobile` (`iPad Air M3` CPU): eliminate or bound `ggml-blas`'s retained
`25.6 MiB` F32 weight-dequantization scratch buffer and evaluate direct `int8`
ARM64 kernels (`dotprod` baseline + safe `i8mm` check) on top of the
`ENG-05` Rust engine via `POL-01`-protected `ggml.patches[]` (staying within
`BUILD-01`'s `max_active_patches: 5` cap and writing zero custom kernels from
scratch per [ADR-0075](../../adr/0075-r2-rust-engine.md) and
[ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md)). When
verified RAM headroom `>= 10 MiB` is freed on `floor-mobile`, immediately test
reinvesting part of that margin into `n_ubatch = 128` (`O10` carryover) under
the `< 115 MiB` `078p` real-load gate.

## Read first

- [Section 34.5 Leads 1 & 2](../../34-inference-optimization.md#345-leads) and
  [O06](O06-arm-target.md) / [O07](O07-int8-matmul.md) / [O10](O10-spend-the-margin.md)
- [ENG-04](../../r2-delivery/tasks/ENG-04-pluggable-backend-adapters-apple-and-cuda.md),
  [ENG-04b](../../r2-delivery/tasks/ENG-04b-qwen35-hybrid-graph-and-sliced-lm-head.md),
  and [ENG-05](../../r2-delivery/tasks/ENG-05-replace-llama-cpp-with-the-rust-engine.md)
- OSIE catalog anchors (`github.com/bajor/open-source-inference-engines`):
  `ExLlamaV2 T5` (`max_dq_size`), `ExLlamaV3 T6` (`MAX_RECONSTRUCT_SLICE_N`),
  `llama.cpp T13/T14/T16` (`tinyBLAS`, ARM `SDOT`/`i8mm`, `ggml-blas`),
  `ik_llama.cpp T3`, and `MNN T1`
- [`opt-hillclimb`](../../../agents/unpolar-inference/.agents/skills/opt-hillclimb/SKILL.md)
  and [`verify-engine-classification`](../../../agents/unpolar-inference/.agents/skills/verify-engine-classification/SKILL.md)

## Deliver

1. **Dev-only `PhaseTimingsUs` baseline & ARM ISA audit (`O06` carryover):**
   - Inspect `ENG-05` / `PERF-R2-02` dev-only (`--features dev-telemetry`)
     `PhaseTimingsUs` (`prefill_compute_us`, `question_compute_us`) on
     `floor-mobile` (`iPad Air M3`) and `floor-mac` (`macos-cpu-ref`), confirming
     that `ios-decision` compiles with `cpu_isa.baseline = armv8.2-a+dotprod`
     (universal across M1+ / A17+ `REQ-DEVICE-FLOOR`) and `GGML_NATIVE=OFF`.
   - Confirm whether `i8mm` / `SME` remain excluded from the static R2 baseline
     (keeping `runtime_dispatch: []` in R2 until R3 `R3-02` adds runtime ISA
     dispatch if M1 lacks `i8mm`).
2. **Two bounded candidate trials against the `25.6 MiB` `ggml-blas` wall (`O07` carryover; owner-gated `POL-01` branch protocol):**
   - **Branch & `OPT-GUARD-01` boundary (avoids `forbidden_paths_on_opt_branches` deadlock):**
     because `OPT-GUARD-01` forbids editing `engine-build-config.yaml`,
     `engine-perf-matrix.yaml`, `formal/hardware-tcb.yaml`, and `contract/**`
     on autonomous `opt/*` branches while `BUILD-01` requires every `ggml`
     patch and `options.blas` change to match `engine-build-config.yaml`, run
     pure Rust/adapter-only trials on `opt/<trial-id>` worktrees and execute
     any candidate that modifies `ggml.patches[]`, `options.blas`, `n_ubatch`,
     or `formal/hardware-tcb.yaml` on an owner-approved `POL-01` branch
     outside `opt/*` (`promote/r2-<YYYY-MM-DD>` or `perf/*`, gated by
     `policy-approval`, `BUILD-01`, `PERF-13`, `CLASS-01`, and `TCB-01`).
   - **Candidate A (Priority 1 — bounded panel / slice dequantization on BLAS):**
     apply a minimal `POL-01`-protected `ggml.patches[]` patch (with mandatory
     `verify_test`) adapting bounded-buffer slice dequantization (`ExLlamaV2 T5`
     / `ExLlamaV3 T6`) to `ggml-blas` so Q8_0 weights dequantize into a small
     fixed scratch slice instead of retaining `~25.6 MiB` for the largest matrix,
     measuring M1 (`prefill_compute_us`, `question_compute_us`, p50/p95),
     M2 (`phys_footprint`, `cap_headroom_mib`), M3 (`MODEL-05 <= 0.01`), and
     `CLASS-01` (`--mode full-models`) on `floor-mobile` and `floor-mac`.
   - **Candidate B (Priority 2 — direct `int8` `Q8_0 × Q8_0` / `tinyBLAS` with `GGML_BLAS=OFF`):**
     benchmark `ggml-cpu` direct `int8` `SDOT` (`llama.cpp T13/T14`, `MNN T1`)
     on `ios-decision` without `ggml-blas` (updating `options.blas` on the
     owner `POL-01` branch so `BUILD-01` linkage rules match cleanly),
     recording M1, M2, M3 (against the frozen PyTorch/CPU FP32 reference per
     `O07` and `MODEL-05`), and `CLASS-01`. Adopt whichever candidate is
     strictly Pareto-better; if both regress latency or breach `MODEL-05` /
     `CLASS-01`, keep stock `ggml-blas` and defer deeper kernel work
     (`ik_llama.cpp T3`, runtime ISA dispatch) to R3
     [`R3-02`](../../r2-delivery/tasks/R3-02-r3-cpu-quantized-gemm-panel-dequant-and-isa-dispatch.md).
3. **Conditional `n_ubatch = 128` headroom reinvestment (`O10` carryover):**
   - Only if Step 2 frees `>= 10 MiB` verified resident RAM on `floor-mobile`,
     evaluate `n_ubatch = 128` vs `64` on `ios-decision` (1 and 3 questions,
     EN and PL) on the owner `POL-01` branch (`promote/r2-<YYYY-MM-DD>` /
     `perf/*`) and adopt only if M1 improves beyond noise threshold while
     staying strictly under `< 115 MiB` on the `078p` real-load Safari
     tab-pressure check and `tcb_headroom_mib >= 0`.
4. **Evidence & records:** commit pre-run prediction manifests
   (`prediction_manifest_sha256`), `OPT-GUARD-01` / `POL-01` + `CLASS-01`
   reports, dated adopted/rejected records under `docs/measurements/`, and
   owner-approved `formal/hardware-tcb.yaml` / `engine-build-config.yaml` /
   `contract/profiles.yaml` updates on `promote/r2-<YYYY-MM-DD>` for any
   adopted winner.

## Verification and acceptance

- Every trial runs under `OPT-GUARD-01`, `DEV-REACH-01`, `CLASS-01` (`--mode
  fast-canary` in Tier 2, `--mode full-models` on `floor-mac` + `floor-mobile`
  in Tier 4), `PERF-13`, `TCB-01`, `MOD-01`, `BUILD-01` (confirming
  `max_active_patches <= 5`, mandatory `verify_test`, and zero `dev-telemetry`
  / `debug-tap` symbols in release XCFrameworks), `MODEL-05 <= 0.01`, and
  `078p` (`< 115 MiB` on `floor-mobile`).
- Rejected candidates keep dated records explaining the measured gap vs
  prediction so R3 `R3-02` starts from hard Apple numbers.

## Stop conditions

Do not start before `ENG-05` and `OPT-GUARD-R2-01` are `Done`. Never write a
hand-written kernel from scratch in R2, never exceed `max_active_patches: 5`
without an owner ADR, never ship `i8mm`-only instructions without runtime
dispatch on M1, and never relax `MODEL-05` or `115 MiB` `078p` caps.
