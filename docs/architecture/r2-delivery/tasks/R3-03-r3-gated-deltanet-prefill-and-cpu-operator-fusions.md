---
type: Issue
id: "R3-03"
trail: R3-CORE
release: R3
repository: github.com/bajor/unpolar-inference
depends_on: ["R3-01"]
owner_gate: false
execution_host: "linux-opt-host"
required_devices: ["linux-opt-host"]
status: Deferred
---
# R3-03. 18-layer Gated DeltaNet CPU prefill, streaming `conv1d`, operator fusions, and tiled CPU FlashAttention (Linux screening -> Apple Mac/iPad promotion)

**[user requirement, 2026-12-27 UTC; swapped to R3 Apple-first by [ADR-0095](../../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md); Deferred to R3; [ADR-0091](../../adr/0091-r4-engine-optimization-from-open-source-catalog-and-release-shift.md); R3 Pillar 2 — Priority #2]**
Second-highest-priority R3 workstream ([section 38.1.1](../../38-r4-engine-optimization.md#3811-r3-north-star-ranked-4-pillar-priority-order-and-open-source-inference-engines-filter-playbook)):
accelerate the **18 Gated DeltaNet layers (75% of model depth)**, 6 attention
layers, and elementwise graph hops of `qwen35` on CPU — executing in strict
risk-adjusted order: **(1) zero-drift 2-pass / register-resident F32 GDN
state update first** (eliminating `ggml@b12110`'s 4 full passes over 64 KiB
state per token with bit-equivalent F32 math), **(2) chunked WY/UT prefill
crossover** on `64..600` EN+PL tokens, **(3) NEON streaming `conv1d` &
gate/up/norm fusions**, and **(4) tiled CPU FlashAttention** — developed and
screened on `linux-opt-host` and authoritatively verified on **`iOS/iPadOS`
ARM64 (`floor-mobile`)** and **`macOS` (`floor-mac`)** in `R3-07b` (zero
Windows/Android variants tested in R3) using the highest-impact GDN and fusion
techniques cataloged in `github.com/bajor/open-source-inference-engines`.

## Read first

- [Task R3-01](R3-01-r3-engine-optimization-catalog-and-profiling-gate.md)
- [Section 38](../../38-r4-engine-optimization.md)
- [docs/specs/qwen35-gguf-contract.yaml](../../specs/qwen35-gguf-contract.yaml)
- [Gate catalog (`OPT-01`, `OPT-GUARD-01`, `CLASS-01`, `PERF-13`, `MODEL-05`, `TCB-01`, `MOD-01`, `BUILD-01`)](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. **Two-pass & register-resident Gated DeltaNet CPU recurrence:**
   - Evaluate fused GDN CPU kernels that reduce full state passes per token
     from four to two or keep state rows in registers (`ik_llama.cpp T11`,
     `MNN T10`, `mllm T7`, `uzu T20`, `CTranslate2 T29`) with per-head
     parallelism and zero additional heap/arena buffers.
2. **Chunked GDN prefill (`WY/UT` / `FLA` block form) vs fused sequential:**
   - Benchmark chunked CPU GDN prefill (`ChatLLM.cpp T2`, `Crane T2`,
     `ExecuTorch T9`, `uzu T5`, `ExLlamaV3 T15`, `llama.cpp T43`) across real
     unpolar prompt lengths (`64..600` tokens, EN and PL) against the two-pass
     fused kernel and adopt the faster path (or exact token-count crossover)
     per profile.
3. **GDN, normalization, residual, and FFN operator fusions:**
   - Benchmark token-major streaming `conv1d` with register window (`ExLlamaV3
     T17`, `uzu T21`), fused `beta`/`g` gating + gated `RMSNorm` with `SiLU` +
     residual-add (`ExLlamaV3 T18`, `candle-vllm T16`, `MLC LLM T16`,
     `llama.cpp T21/T45/T47`), fused `gate`/`up` FFN and attention sigmoid gate
     (`ik_llama.cpp T8`, `uzu T47`, `llama.cpp T48` / `candle-vllm T29` /
     `MLC LLM T17` where compatible with read-only GGUF weights and scratch
     limits).
4. **Tiled CPU FlashAttention with online softmax:**
   - Evaluate tiled CPU FlashAttention (`llama.cpp T33`, `ik_llama.cpp T6`,
     `MNN T8`) for the 6 full-attention layers, verifying online softmax
     memory savings and `MODEL-05 <= 0.01` numerical parity.
5. **Parallel trial execution (`next-ticket-r3` / `OPT-GUARD-01`), `opt/linux-frontier` integration & 3-repo docs:**
   - Execute each `OPT-R3-<nnn>` candidate in an isolated `git worktree` via
     `opt-hillclimb` and `cargo xtask opt-trial` (primary crate scope:
     `crates/unpolar-ggml-runtime`, `crates/ggml-sys` GDN/fusion patches;
     serialized Linux screening under `bench-lock` proving `x86_64` CPU
     portability), auto-merging Linux-verified Pareto winners onto
     `opt/linux-frontier` for authoritative Apple promotion in `R3-07b`,
     archiving dated rejection records with `PhaseTimingsUs` / `M6` deltas,
     and documenting every merged winner across `unpolar-inference`,
     `unpolar-architecture`, and `unpolar-performance` ([ADR-0094](../../adr/0094-r2-autonomous-perf-hillclimbing-guardrails-and-r4-linux-multitrack-factory.md)).

## Verification and acceptance

- Every adopted GDN/fusion/attention optimization passes `OPT-01`, `CLASS-01`
  (`--mode linux-screening` -> `--mode full-models` in `R3-07b`), `PERF-13`,
  `MODEL-05` (`<= 0.01` drift), `TCB-01`, `MOD-01` (zero Apple-only leakage
  into `unpolar-ggml-runtime`), `BUILD-01`, `x86_64-unknown-linux-gnu`
  compile/test parity, and `FORM-02`.
- Rejected candidates retain dated measurement records.

## Stop conditions

Do not start before `R3-01` is owner-approved. Never break `MOD-01` crate
isolation or introduce unverified non-`POL-01` `ggml` diffs.
