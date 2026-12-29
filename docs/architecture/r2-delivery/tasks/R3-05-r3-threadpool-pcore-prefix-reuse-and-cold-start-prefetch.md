---
type: Issue
id: "R3-05"
trail: R3-CORE
release: R3
repository: github.com/bajor/unpolar-inference
depends_on: ["R3-01"]
owner_gate: false
execution_host: "linux-opt-host"
required_devices: ["linux-opt-host"]
status: Deferred
---
# R3-05. P-core threadpool scheduling, 37-token system prefix reuse, and cold-start prefetch/warmup (Apple primary + portable OS hooks)

**[user requirement, 2026-12-27 UTC; swapped to R3 Apple-first by [ADR-0095](../../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md); Deferred to R3; [ADR-0091](../../adr/0091-r4-engine-optimization-from-open-source-catalog-and-release-shift.md); R3 Pillar 4b]**
Building on R2 [`O12c`](../../optimization-delivery/tasks/O12c-macos-system-prefix-3slot.md)
and [`O12d`](../../optimization-delivery/tasks/O12d-rust-cold-start-warmup-and-prefetch.md),
cut scheduling overhead, CPU power draw and sustained `M5` thermal load
(`300 s` / 5-min saturated-duty on `floor-ipad`; `2,100 s` / 35-min on
`floor-mac`), repeated system-prompt prefill, and fresh-process first-item latency
(`cold_to_warm_ratio`, `ru_majflt`) on Apple (`floor-mobile`, `floor-mac`)
while keeping OS threadpool/prefetch hooks cleanly `cfg`-abstracted with
portable fallbacks for future R4 Windows, Linux, and Android targets, using
the threading (`ExecuTorch T10`, `MNN T14`, `mllm T15`, `ik_llama.cpp T23`,
`llama.cpp T17` #32378), prefix-reuse, and startup techniques cataloged in
`github.com/bajor/open-source-inference-engines`.

## Read first

- [Task R3-01](R3-01-r3-engine-optimization-catalog-and-profiling-gate.md)
- [Section 38](../../38-r4-engine-optimization.md)
- [Section 34.5 Leads](../../34-inference-optimization.md#345-leads)
- [Gate catalog (`OPT-01`, `OPT-GUARD-01`, `CLASS-01`, `PERF-13`, `MODEL-05`, `TCB-01`, `FORM-01`)](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. **P-core-only persistent threadpool, pause/spin tuning & QoS:**
   - Benchmark pinning the persistent engine threadpool strictly to
     performance cores (P-cores), tuning grain thresholds, hybrid spin/pause
     between graph runs, and setting `userInteractive` QoS on Apple (`ExecuTorch
     T10/T11`, `llama.cpp T17` #32378, `CTranslate2 T8`, `MLC LLM T27`) behind
     portable OS-hook traits (clean no-op/POSIX/Win32-ready fallbacks on
     non-Apple targets so future R4 builds compile and test cleanly), recording
     both latency (`M1`) and sustained energy/thermal impact (`M5`) on
     `floor-mobile` and `floor-mac`.
2. **37-token static system prefix reuse (`SystemPrefix3Slot`):**
   - Measure and tune `PrefixReuseStrategy::SystemPrefix3Slot` (`allow_system_prefix_slot: true`
     on desktop `macos-decision` and future R4 desktop profiles; fail-closed
     `false` on `ios-decision` unless `R3-04` frees verified headroom under
     `< 115 MiB` real-load gate `078p` and an owner ADR permits it) based on
     `llama.cpp T34`, `CTranslate2 T17`, `ExLlamaV2 T9`, `ExLlamaV3 T19`,
     `candle-vllm T18`, `Cactus T15/T16`, `uzu T24`, and `MLC LLM T60`.
   - Verify exact cross-item isolation (`EngineSessionIsolation.tla`, `FORM-01`)
     and `MODEL-05 <= 0.01` parity vs cold-decoded prompts.
3. **Cold-start prefetch (`madvise`/`F_RDADVISE`) & startup warmup:**
   - Benchmark selective read-ahead (`madvise(MADV_WILLNEED)` / `F_RDADVISE`,
     cleanly `cfg`-gated with portable POSIX/Windows-ready wrapper), bounded
     startup warmup (`unpolar_engine_warmup`), and compiled-artifact caching
     (`llama.cpp T5/T12`, `ExecuTorch T13/T31`, `LiteRT-LM T5`), measuring
     `model_load_cold_ms`, `cold_to_warm_ratio`, `ru_majflt`, and peak
     `phys_footprint` (`M2`) across three fresh processes on `floor-mobile`
     and `floor-mac`.
4. **Parallel trial execution (`next-ticket-r3` / `OPT-GUARD-01`), `opt/linux-frontier` integration & 3-repo docs:**
   - Execute each `OPT-R3-<nnn>` candidate in an isolated `git worktree` via
     `opt-hillclimb` and `cargo xtask opt-trial` (primary crate scope:
     `crates/unpolar-ffi`, `crates/unpolar-ggml-runtime` scheduler/prefix/
     warmup; serialized bench under `bench-lock`), auto-merging Linux-verified
     Pareto winners onto `opt/linux-frontier` for authoritative Apple `PERF-13`
     + `M5` promotion in `R3-07b`, archiving dated rejection records, and
     documenting every merged winner across `unpolar-inference`,
     `unpolar-architecture`, and `unpolar-performance` ([ADR-0094](../../adr/0094-r2-autonomous-perf-hillclimbing-guardrails-and-r4-linux-multitrack-factory.md)).

## Verification and acceptance

- Every adopted scheduling/prefix/warmup optimization passes `OPT-01`,
  `CLASS-01` (`--mode linux-screening` -> `--mode full-models` in `R3-07b`),
  `PERF-13`, `MODEL-05` (`<= 0.01` drift), `TCB-01`, `FORM-01`, `FORM-02`, and
  `x86_64-unknown-linux-gnu` compile/test portability with verified `M5`
  non-regression.
- Rejected candidates retain dated measurement records.

## Stop conditions

Do not start before `R3-01` is owner-approved. Never enable
`allow_system_prefix_slot: true` on `ios-decision` without passing `078p`
real-load `< 115 MiB` and explicit owner approval.
