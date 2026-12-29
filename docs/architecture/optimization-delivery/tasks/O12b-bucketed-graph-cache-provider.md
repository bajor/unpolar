---
id: "O12b"
trail: O
repository: github.com/bajor/unpolar-inference
depends_on: ["ENG-05", "OPT-GUARD-R2-01"]
optional_inputs: ["O09"]
status: Planned
week: "after ENG-05, before O12 closure and the mid-2027 milestone (ADR-0075)"
---
# O12b. Data-driven `BucketedGraphCacheProvider` on `ENG-04b`'s `GraphProvider` seam

**[design choice, 2026-12-29 UTC]** Eliminates repeated `ggml` graph
construction and tensor binding (`phase_timings_us.graph_bind_us`) across
items by dropping `BucketedGraphCacheProvider` into `ENG-04b`'s
`GraphProvider` trait — **strictly gated by measured dev-only `PhaseTimingsUs`
data** so zero cache complexity or extra arena memory is added if
`graph_bind_us` is already negligible.

## Read first

- [ENG-04b](../../r2-delivery/tasks/ENG-04b-qwen35-hybrid-graph-and-sliced-lm-head.md)
  (`GraphProvider` trait and `RebuildGraphProvider` `K = 1` baseline)
- [Unpolar FFI ABI specification §5](../../specs/unpolar-ffi-abi.md#5-steadystatearena-sizing-formula-alignment-and-drop-order)
  (Domain B `compute_arena_bytes = sched_reserve_bytes + K * single_graph_ctx_bytes`)
- [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)
- [`opt-hillclimb`](../../../agents/unpolar-inference/.agents/skills/opt-hillclimb/SKILL.md)

## Deliver

1. **Pre-implementation measurement gate (dev-only `--features dev-telemetry`):**
   - Inspect `ENG-05` / `PERF-R2-02` `PhaseTimingsUs` (`graph_bind_us` share of
     total item latency across `1/3` questions on `floor-mobile` and `1/3/9`
     questions on `floor-mac`, EN and PL).
   - **Skip threshold (anti-bloat rule):** if `graph_bind_us` is `< 3%` of
     median item latency **and** `< 10 ms` per item on **both** `floor-mobile`
     and `floor-mac`, do **not** add cache complexity — record a dated
     measurement decision under `docs/measurements/rejected/` keeping
     `RebuildGraphProvider` (`K = 1`) and close this card as a justified no-op.
2. **If above threshold — implement `BucketedGraphCacheProvider` in `crates/unpolar-ggml-runtime`:**
   - Implement shape-bucketed graph reuse (e.g., power-of-2 / `n_ubatch`-aligned
     buckets for `PrefillGraph` and fixed question-length buckets for
     `QuestionGraph`) behind the existing `GraphProvider` trait with bounded
     `K = graph_context_slots` pre-allocated `ggml_context` buffers (no rewrite
     of `ENG-04b` forward-graph code and zero `unpolar-core` / `unpolar-ffi`
     coupling per `MOD-01`).
   - Account for `K * align_up(single_graph_ctx_bytes, tensor_align)` inside
     Domain B `compute_arena_bytes` in `unpolar_core::plan_validator::verify_arena_layout`
     (`Bytes(u64)`) so `verify_plan`, `TCB-01`, and `078p` (`< 115 MiB`) bound
     the exact memory cost upfront (`0 B` Rust heap allocation and
     `vbuffer_realloc_count == 0` during `eval_item`).
   - Prove via `Kani` / `Miri` (`FORM-02`) and `EngineSessionIsolation.tla`
     (`FORM-01`) that cached graph slots hold zero cross-item state or stale
     tensor pointers across `Prefilled -> Dirty -> Idle` resets and EN↔PL
     switches.
3. **Isolated trial & records:** run on an isolated `opt/<trial-id>` worktree
   via `cargo xtask opt-trial` (`OPT-GUARD-01` + `CLASS-01` + `PERF-13` +
   `TCB-01`), recording the pre-run prediction manifest, `graph_bind_us`
   before/after delta, and adopted/rejected record.

## Verification and acceptance

- Either (a) a dated `PhaseTimingsUs` skip record proves `graph_bind_us` is
  below `< 3%` and `< 10 ms` on both Apple floor devices, OR (b)
  `BucketedGraphCacheProvider` improves M1 beyond noise threshold with
  `vbuffer_realloc_count == 0`, `0 B` hot-path alloc, green `OPT-GUARD-01`,
  `CLASS-01` (`--mode full-models`), `PERF-13`, `TCB-01`, `FORM-01`,
  `FORM-02`, `MOD-01`, `BUILD-01` (zero `dev-telemetry` in release), and
  `078p` (`< 115 MiB`).

## Stop conditions

Do not start before `ENG-05` and `OPT-GUARD-R2-01` are `Done`. Never add
dynamic unbounded graph caching or skip `compute_arena_bytes` budgeting in
`verify_plan`.
