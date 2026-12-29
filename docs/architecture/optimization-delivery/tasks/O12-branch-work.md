---
id: "O12"
trail: O
repository: github.com/bajor/unpolar-inference
depends_on: ["ENG-05", "OPT-GUARD-R2-01"]
optional_inputs: ["O09", "O10", "O11"]  # consumed when recorded; O12 uses PERF-R2-02 / ENG-05 PhaseTimingsUs directly so R2 never deadlocks on pre-cutover OPT experiments
status: Planned
week: "after ENG-05, before the talk; the owner sets the weeks (ADR-0075)"
---
# O12. The project's own engine above the kernels

**Question.** How far can changes to the Rust core above ggml's kernels
move M1 and M2, with M3 within 0.01, without writing a kernel
([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md))?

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

1. Re-measure, on the Rust engine, each result adopted by O05 to O08 (and O10
   or O11 if run), and keep/tune it only where it still holds on top of the
   `ENG-04`/`ENG-04b`/`ENG-05` baseline.
2. Post-cutover optimizations ranked highest by predicted gain from `ENG-05` /
   `PERF-R2-02` `PhaseTimingsUs` profiles (plus `O09` if recorded), one per
   change, strictly above the mandatory `ENG-04`/`ENG-04b` baseline (which
   already ships `PrefillGraph` skipping `lm_head`, `QuestionGraph` sliced
   `lm_head`, persistent `ggml_threadpool_t`, and zero-alloc 2-slot
   `HybridStateSlots` copy) and preserving `MOD-01` crate DAG isolation:
   - graph caching and shape-bucketed reuse across items via
     `BucketedGraphCacheProvider` implementing `ENG-04b`'s `GraphProvider`
     trait with `K = graph_context_slots` budgeted in `verify_plan`
     (eliminating repeated graph construction/binding in
     `phase_timings_us.graph_bind_us` without rewriting `ENG-04b`),
   - carryover tuning of `O05`–`O11` parameters on the Rust `ExecutionPlan`
     (thread counts, `n_ubatch`/`n_ctx` envelope, KV/GDN dtype, plus optional
     `PrefixReuseStrategy::SystemPrefix3Slot` where `allow_system_prefix_slot:
     true` for the 37-token system prefix of section 34.5 lead 7),
   - bounded `madvise` / read-ahead prefetch tuning on mapped weights and
     `.uvocab` v1 pages (`O13` carryover via `unpolar_engine_warmup`),
   - `POL-01`-protected `ggml.patches[]` entries (`path`, `sha256`,
     `upstream_pr`, `verify_test`; capped at `max_active_patches: 5` unless an
     owner ADR raises the cap) with owner approval where a proven upstream
     `ggml` patch (`O07`, `O11`) improves M1 or M2 without adding a
     hand-written kernel
     ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md),
     [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md),
     [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)).
   A change that writes a new kernel from scratch is out of scope.
3. Execute every `O12` change on an isolated `opt/<trial-id>` worktree branch
   via `opt-hillclimb` and `cargo xtask opt-trial` (`OPT-GUARD-01` +
   `CLASS-01`: `--mode fast-canary` in Tier 2 and `--mode full-models` on
   `floor-mac` + `floor-mobile` in Tier 4 under `tools/device-lock`), recording
   each change's pre-run prediction manifest (`prediction_manifest_sha256`
   bound in its raw record), M1, M2, M3, `CLASS-01` parity report, and build
   digests (PERF-08, BUILD-01).
4. The Rust engine reaches the app only in a DecisionKit release (REL-02,
   PERF-11).

## Acceptance

A record per change, the
owner's decision on each, and no change that adds a kernel.
