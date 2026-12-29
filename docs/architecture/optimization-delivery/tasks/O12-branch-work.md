---
id: "O12"
trail: O
repository: github.com/bajor/unpolar-inference
depends_on: ["ENG-05", "OPT-GUARD-R2-01", "O12a", "O12b", "O12c", "O12d"]
optional_inputs: ["O09", "O10", "O11", "O13"]  # consumed when recorded; O12a-O12d use dev-only PERF-R2-02 / ENG-05 PhaseTimingsUs directly so R2 never deadlocks on pre-cutover OPT experiments
status: Planned
week: "after ENG-05 and O12a-O12d, before the mid-2027 milestone; the owner sets the weeks (ADR-0075)"
---
# O12. Consolidated R2 Rust-engine optimization integration and `DecisionKit` handoff

**Question.** When all adopted atomic R2 wins from
[O12a](O12a-arm-isa-and-blas-scratch-elimination.md) (ARM ISA + `25.6 MiB`
BLAS scratch elimination + conditional `n_ubatch`),
[O12b](O12b-bucketed-graph-cache-provider.md) (data-driven
`BucketedGraphCacheProvider`),
[O12c](O12c-macos-system-prefix-3slot.md) (macOS 37-token `SystemPrefix3Slot`),
and [O12d](O12d-rust-cold-start-warmup-and-prefetch.md) (cold-start
`unpolar_engine_warmup` / bounded prefetch) run together on the Rust core above
`ggml` kernels, what combined M1, M2, and M3 do they deliver without writing a
kernel ([ADR-0075](../../adr/0075-r2-rust-engine.md))?

## Read first

- The record of [O09](O09-gate-g1.md) and [section 34.6](../../34-inference-optimization.md#346-gate-g1-patch-llamacpp-or-write-an-engine)
- [ENG-04](../../r2-delivery/tasks/ENG-04-pluggable-backend-adapters-apple-and-cuda.md),
  [ENG-04b](../../r2-delivery/tasks/ENG-04b-qwen35-hybrid-graph-and-sliced-lm-head.md),
  and [ENG-05](../../r2-delivery/tasks/ENG-05-replace-llama-cpp-with-the-rust-engine.md),
  which already deliver the mandatory baseline (`PrefillGraph` without
  `lm_head`, `QuestionGraph` sliced `lm_head`, persistent `ggml_threadpool_t`,
  and zero-alloc 2-slot `HybridStateSlots` state copy) and replace `llama.cpp`
- [OPT-GUARD-R2-01](../../r2-delivery/tasks/OPT-GUARD-R2-01-autonomous-perf-hillclimbing-guardrails.md),
  [CLASS-R2-01](../../r2-delivery/tasks/CLASS-R2-01-formal-engine-classification-parity-skill-and-gate.md),
  [`verify-engine-classification`](../../../agents/unpolar-inference/.agents/skills/verify-engine-classification/SKILL.md),
  and [`opt-hillclimb`](../../../agents/unpolar-inference/.agents/skills/opt-hillclimb/SKILL.md)
  (`OPT-GUARD-01` & `CLASS-01` autonomous worktree hill-climbing and
  same-model classification parity guardrails)
- Every technique rated for unpolar: <https://bajor.github.io/open-source-inference-engines/unpolar/>

## Deliver

1. **Consolidate and re-verify the four atomic R2 optimization cards (`O12a`–`O12d`) together:**
   - Confirm each adopted win from [O12a](O12a-arm-isa-and-blas-scratch-elimination.md),
     [O12b](O12b-bucketed-graph-cache-provider.md),
     [O12c](O12c-macos-system-prefix-3slot.md), and
     [O12d](O12d-rust-cold-start-warmup-and-prefetch.md) composes cleanly on top
     of `ENG-04`/`ENG-04b`/`ENG-05`'s mandatory baseline (`PrefillGraph`
     skipping `lm_head`, 2–5 row sliced `QuestionGraph` `lm_head`, `.uvocab` v1
     `mmap`, persistent `ggml_threadpool_t`, and zero-alloc `HybridStateSlots`
     with `vbuffer_realloc_count == 0`) with zero interaction regressions across
     EN and PL on `floor-mobile` (`iPad Air M3`) and `floor-mac` (`Mac16,12`),
     while preserving `MOD-01` crate DAG isolation and `max_active_patches <= 5`
     (`POL-01` `ggml.patches[]`, zero hand-written kernels from scratch).
   - Re-measure any pre-cutoff R1 `O05`–`O08`/`O10`/`O11`/`O13` finding not
     already subsumed by `O12a`–`O12d`, keeping a dated rejection record for
     every dropped candidate so R3 [`R3-01`](../../r2-delivery/tasks/R3-01-r3-engine-optimization-catalog-and-profiling-gate.md)
     inherits a clean measured frontier.
2. **Full physical verification & dev-only telemetry release audit:**
   - Run full `PERF-13` (`cargo xtask perf-matrix run` — which internally
     builds the local `bench/` harness with `--features dev-telemetry` while
     keeping shipped release XCFrameworks free of it — followed by
     `cargo xtask perf-matrix compare --enforce-tcb01`), `CLASS-01` (`cargo xtask verify-classification
     --mode full-models` on `floor-mac` + `floor-mobile`), `TCB-01`, `078p`
     real-load Safari tab pressure (`< 115 MiB` on `floor-mobile`), `FORM-01`,
     and `FORM-02` on the combined R2 candidate.
   - Verify via `BUILD-01` (`cargo xtask verify-artifact`) that the release
     `UnpolarEngine.xcframework` built for `DecisionKit` contains **zero**
     `debug-tap` and **zero** `dev-telemetry` / `MachClockTelemetry` symbols
     (`NoopTelemetry` ZST only; zero user tracking).
3. **Publish `DecisionKit` release for `O14`:** publish the combined R2
   optimized engine strictly as a verified `DecisionKit` release passing
   `REL-02`, `PERF-11`, `PERF-13`, and `CLASS-01`, and update
   `unpolar-performance` (`postep.html`) with the `O12a`–`O12d` ledger.

## Acceptance

A combined physical qualification record covering every adopted and rejected
outcome of `O12a`–`O12d`, owner approval on each, green `PERF-13` + `CLASS-01`
+ `TCB-01` + `078p` + `BUILD-01` (zero `dev-telemetry` in shipped artifacts),
and zero custom kernels added in R2.
