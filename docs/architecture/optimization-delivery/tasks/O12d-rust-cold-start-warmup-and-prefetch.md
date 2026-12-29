---
id: "O12d"
trail: O
repository: github.com/bajor/unpolar-inference
depends_on: ["ENG-05", "OPT-GUARD-R2-01"]
optional_inputs: ["O13"]
status: Planned
week: "after ENG-05, before O12 closure and the mid-2027 milestone (ADR-0075)"
---
# O12d. Rust cold-start warmup and bounded prefetch (`unpolar_engine_warmup` / `madvise`, `O13` carryover)

**[design choice, 2026-12-29 UTC]** Closes the measured `~14%` fresh-process
vs warm-process latency gap and `766.55 ms` cold-load spike
([M-2026-11-27](../../measurements/2026-11-27-33-8-energy/index.md),
[M-2026-12-09](../../measurements/2026-12-09-review-measurements/index.md))
directly on the R2 Rust engine through `unpolar_engine_warmup` (`bit0 =
metal_shaders` on `macos-decision`, `bit1 = bounded_prefetch` selective
`madvise`/`F_RDADVISE` on `ios-decision` and `macos-decision`), while strictly
protecting iOS's `< 115 MiB` `078p` Jetsam ceiling.

## Read first

- [Section 34.3 & 34.5 Lead 6](../../34-inference-optimization.md#345-leads) and
  [O13](O13-fresh-and-warm.md)
- [ENG-04](../../r2-delivery/tasks/ENG-04-pluggable-backend-adapters-apple-and-cuda.md)
  (OS-scoped `mmap` seam and whole-file `MADV_WILLNEED` ban on `ios-decision`)
- [Unpolar FFI ABI specification §2 & §3](../../specs/unpolar-ffi-abi.md)
  (`unpolar_engine_warmup` `AtomicU8` lease, `ArenaState::Clean`, and `flags`)
- OSIE catalog anchors: `llama.cpp T5/T12`, `ExecuTorch T13/T31`, `LiteRT-LM T5`

## Deliver

1. **Measure cold-start anatomy with dev-only `--features dev-telemetry`:**
   - Across 3 fresh processes on `floor-mobile` (`iPad Air M3`) and `floor-mac`
     (`Mac16,12`), record `model_load_cold_ms`, `model_load_warm_ms`,
     `cold_to_warm_ratio`, post-load `ru_majflt`, `peak_phys_footprint_bytes`,
     and 7-phase `PhaseTimingsUs` for item #1 vs items #2..#20.
2. **Tune `unpolar_engine_warmup` behind the OS-scoped mapping seam (`MOD-01`):**
   - **`ios-decision` (`bit1 = bounded_prefetch`):** evaluate selective
     `madvise` / `F_RDADVISE` over `.uvocab` v1 tables + early/embedding pages
     and/or a bounded 1-token warmup decode (strictly forbidding whole-file
     `MADV_WILLNEED` or `mlock` over the `~572 MiB` GGUF file, which faults
     weight pages into Jetsam-visible memory), verifying `peak_phys_footprint`
     stays strictly `< 115 MiB` under `078p` real-load Safari tab pressure.
   - **`macos-decision` (`bit0 = metal_shaders | bit1 = bounded_prefetch`):**
     trigger eager Metal shader/pipeline compilation at handler/XPC startup
     plus bounded weight prefetch, verifying `model_load_cold_ms`,
     `cold_to_warm_ratio`, and `wired_memory_delta_mib`.
   - Keep all OS hints behind `#[cfg(unix)]` / portable trait shims so
     `x86_64-unknown-linux-gnu` compiles and tests cleanly (`MOD-01`).
3. **Concurrency & cleanliness proofs (`FORM-01`, `FORM-02`):**
   - Confirm `unpolar_engine_warmup` acquires `CAS(FREE -> LEASED)` and
     restores `FREE` unconditionally via scope guard, clears all arena slots
     (including any `seq_sys` on Mac) to `ArenaState::Clean` before exit,
     marks `engine_arena_state = Dirty` on reset failure, rejects unknown flag
     bits and `bit0 = metal_shaders` on Metal-free profiles with
     `UNPOLAR_STATUS_INVALID_ARG`, and increments `warmup_runs_completed`.
4. **Isolated trial & records:** execute via `cargo xtask opt-trial`
   (`OPT-GUARD-01` + `CLASS-01 --mode full-models` + `PERF-13` + `TCB-01`),
   recording `cold_to_warm_ratio`, `ru_majflt`, M1, M2, M3, and adopted/rejected
   decisions under `docs/measurements/`.

## Verification and acceptance

- Measured `cold_to_warm_ratio` and first-item latency improve beyond noise
  threshold on `floor-mobile` and/or `floor-mac` without increasing
  `peak_phys_footprint` past `TCB-01` or `078p` (`< 115 MiB` on iPad) and
  without regressing warm-item latency or `ru_majflt` caps.
- `OPT-GUARD-01`, `CLASS-01` (`--mode full-models`), `FORM-01`, `FORM-02`
  (including `TSan` concurrent `warmup`/`session_create`/`destroy`), `MOD-01`,
  and `BUILD-01` (zero `dev-telemetry` in release XCFrameworks) all pass.

## Stop conditions

Do not start before `ENG-05` and `OPT-GUARD-R2-01` are `Done`. Never issue
whole-file `MADV_WILLNEED` or `mlock` on `ios-decision`.
