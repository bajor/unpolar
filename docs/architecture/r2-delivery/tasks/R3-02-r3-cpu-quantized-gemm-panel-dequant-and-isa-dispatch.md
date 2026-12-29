---
type: Issue
id: "R3-02"
trail: R3-CORE
release: R3
repository: github.com/bajor/unpolar-inference
depends_on: ["R3-01"]
owner_gate: false
execution_host: "linux-opt-host"
required_devices: ["linux-opt-host"]
status: Deferred
---
# R3-02. CPU quantized GEMM, panel dequantization, runtime ISA dispatch, and packed weight cache studies (Linux screening -> Apple Mac/iPad promotion)

**[user requirement, 2026-12-27 UTC; swapped to R3 Apple-first by [ADR-0095](../../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md); Deferred to R3; [ADR-0091](../../adr/0091-r4-engine-optimization-from-open-source-catalog-and-release-shift.md); R3 Pillar 1 — Priority #1]**
Highest-priority R3 workstream ([section 38.1.1](../../38-r4-engine-optimization.md#3811-r3-north-star-ranked-4-pillar-priority-order-and-open-source-inference-engines-filter-playbook)):
starting directly from what R2 [`O12a`](../../optimization-delivery/tasks/O12a-arm-isa-and-blas-scratch-elimination.md)
measured/adopted inside `max_active_patches <= 5`, implement and screen on
`linux-opt-host` the deeper CPU matrix-multiplication, dequantization, and
runtime ISA dispatch optimizations prioritized in `R3-01` from
`github.com/bajor/open-source-inference-engines`, targeting **`iOS/iPadOS`
ARM64** and **`macOS` CPU reference** as authoritative R3 targets (`R3-07b`)
while keeping `x86_64-unknown-linux-gnu` clean (`MOD-01`, `BUILD-01`,
`MODEL-05`). Windows and Android variants are NOT tested in R3 (deferred to R4).

## Read first

- [Task R3-01](R3-01-r3-engine-optimization-catalog-and-profiling-gate.md)
- [Section 38](../../38-r4-engine-optimization.md)
- [Section 34](../../34-inference-optimization.md)
- [Gate catalog (`OPT-01`, `OPT-GUARD-01`, `DEV-REACH-01`, `CLASS-01`, `PERF-13`, `MODEL-05`, `TCB-01`, `MOD-01`, `BUILD-01`, `LIC-01`)](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. **Panel / sliced weight dequantization (eliminating large F32 scratch):**
   - Evaluate fixed-buffer panel/slice dequantization on the CPU BLAS fallback
     path (adapting the bounded-buffer slicing pattern from `ExLlamaV2 T5`
     `max_dq_size` and `ExLlamaV3 T6` `MAX_RECONSTRUCT_SLICE_N`, originally
     designed for GPU reconstruction, to CPU `ggml-blas`/panel GEMM) wherever
     the CPU path still allocates a full-matrix F32 dequant buffer, measuring
     peak `phys_footprint` (`M2`) and `n_ubatch` headroom on `floor-mobile`.
2. **Direct int8 GEMM & on-the-fly tile repacking (`Q8_0 × Q8_0` / `iqk`):**
   - Benchmark direct int8 quantized GEMM with dynamically quantized
     activations and on-the-fly tile repacking (`llama.cpp T1/T13/T14/T16`,
     `ik_llama.cpp T1/T3/T36`, `MNN T1`, `ExecuTorch T2`, `LiteRT-LM T21`) on
     Apple ARM64 (`SDOT`/`i8mm`/`SME`) with portable x86_64 (`AVX2`) parity on
     `linux-opt-host`, comparing prefill latency (`M1`), peak memory (`M2`),
     and drift (`MODEL-05 <= 0.01`, `M3`) against the post-R2 baseline.
3. **Single-binary runtime CPU ISA dispatch (Apple floor + clean Linux fallback):**
   - Where `R3-01` selects ARM64 instructions unavailable on every admitted Apple
     floor CPU (e.g., `i8mm`/`SME` on A17+/M2+/M3+ vs M1 iPad), implement safe
     runtime feature dispatch (`MNN T7`, `Cactus T17`) gated by `BUILD-01`,
     keeping clean `x86_64` compilation/fallback on `linux-opt-host` (Windows
     and Android target testing stays in R4).
4. **Offline-packed read-only `MAP_SHARED` weight cache study (optional adopt):**
   - Measure whether an explicit-version, read-only `MAP_SHARED` packed weight
     file outside `phys_footprint` (`MNN T16`, `ExecuTorch T14`, `LiteRT-LM T7`,
     [section 34.5](../../34-inference-optimization.md#345-leads)) yields a
     qualifying gain over direct on-the-fly int8 GEMM without breaking
     read-only weight mapping, disk caps, cross-OS portability, or stock-GGUF
     fallback.
5. **Parallel trial execution (`next-ticket-r3` / `OPT-GUARD-01`), `opt/linux-frontier` integration & 3-repo docs:**
   - Execute each `OPT-R3-<nnn>` candidate in an isolated `git worktree` via
     `opt-hillclimb` and `cargo xtask opt-trial` (primary crate scope:
     `crates/backend-ggml-cpu`, `crates/ggml-sys` patches; serialized Linux
     screening under `bench-lock` proving `x86_64-unknown-linux-gnu` compile/
     test/`MODEL-05` compatibility), auto-merging Linux-verified Pareto winners
     onto `opt/linux-frontier` (`frontier-merge-lock`) for authoritative Apple
     promotion in `R3-07b`, archiving dated records for every rejected trial,
     and documenting every merged winner across `unpolar-inference`,
     `unpolar-architecture`, and `unpolar-performance` ([ADR-0094](../../adr/0094-r2-autonomous-perf-hillclimbing-guardrails-and-r4-linux-multitrack-factory.md)).

## Verification and acceptance

- Every adopted technique passes `OPT-01`, `CLASS-01` (`--mode linux-screening`
  during screening, `--mode full-models` in `R3-07b`), `PERF-13` (zero regressions across
  all active Apple `(configuration × language)` rows plus `x86_64-unknown-linux-gnu`
  portability & `MODEL-05 <= 0.01` drift), `TCB-01`, `MOD-01`, `BUILD-01`, and
  `FORM-02`.
- Rejected candidates retain dated measurement records explaining why they were
  not adopted.

## Stop conditions

Do not start before `R3-01` is owner-approved. Never adopt a technique that
copies weights into writable heap memory, breaks `REQ-DEVICE-FLOOR` on M1 or
future AVX2 / Android `arm64` floor hardware, or drifts beyond `MODEL-05`.
