---
type: Issue
id: "FV-02"
trail: FV
repository: github.com/bajor/unpolar-inference
depends_on: ["ENG-02", "ENG-02a"]
owner_gate: false
status: Deferred
release: R2
---
# FV-02. Two-domain Static Arena (`verify_plan`), TLS fail-open `TrackingSystemAlloc`, backend-aware `libmalloc` guard, and `FORM-02` Kani/Miri/Sanitizers

**[design choice]** Run the portable Static Arena proofs and synthetic FFI
checks locally on `linux-opt-host` before submitting R2 changes for CI.

**[user requirement, 2026-12-21 UTC; hardened by ADR-0085]** Implements the
pre-`ENG-04` formal and Static Arena foundation: the pure `#![no_std]` +
`#![forbid(unsafe_code)]` Static Arena layout validator (`verify_arena_layout`)
and admission policy (`verify_profile_policy`), Domain A `BoundArena` +
`ArenaSlicer` and the dry-run `ggml_backend_sched_reserve_size` contract on a
synthetic graph in `crates/unpolar-ggml-runtime`, the stable TLS fail-open
`TrackingSystemAlloc` hot-path guard, the backend-aware `MemoryTelemetry`
native-allocation check verified on a synthetic C `malloc` leak, and `FORM-02`
verification (`Kani` + `Miri` + split sanitizer matrix over synthetic
`unpolar-ffi` stubs + C++ `try/catch`) over arena slicing, `unpolar-ffi`, and
`unpolar-admission`
([ADR-0080](../../adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md),
[ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)).

**Explicit pre-`ENG-04` scope boundary (`FV-A01`, `DC-09`):** real
`ggml_backend_sched_reserve` on Qwen3.5 graphs, real Metal `@autoreleasepool`
verification, and full-stack `DecisionKit` `eval_item`/`cancel`/`unload`/
`PromptFitPort` sanitizer tests are explicitly deferred to
[ENG-04](ENG-04-pluggable-backend-adapters-apple-and-cuda.md),
[ENG-04b](ENG-04b-qwen35-hybrid-graph-and-sliced-lm-head.md), and
[FV-03](FV-03-uvocab-kani-fuzz-dti-tla-tcb01-and-engine-skill.md).

## Read first

- [ADR-0080](../../adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md),
  [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md), and
  [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)
- [`unpolar-ffi-abi.md`](../../specs/unpolar-ffi-abi.md) (deterministic `SteadyStateArena` sizing formula, ABI layout, and error-buffer rules) and
  [`inference-ci.example.yml`](../../specs/inference-ci.example.yml) (split sanitizer CI matrix)
- [ENG-02](ENG-02-rust-core-and-declarative-build-configurator.md),
  [ENG-02a](ENG-02a-rust-type-level-design-and-typestates.md), and
  [FV-01](FV-01-formal-verification-adr-tcb-schema-and-skills.md)
- `FORM-02`, `PURE-01`, `TCB-01`, and `BUILD-01` in the [gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Implement pure `#![no_std]` + `#![forbid(unsafe_code)]` Static Arena
   validation strictly in integer `Bytes(u64)` (zero float math; YAML `MiB`
   converted conservatively at load: ceil TCB charges, floor caps):
   - **Mechanism (`unpolar_core::plan_validator::verify_arena_layout`):**
     checks non-overlapping byte intervals for all live tensor pairs
     (`live(a) ∩ live(b) => disjoint(a, b)`), distinguishing **`slab_align`**
     (`16 KiB` on Apple Silicon / `4 KiB` on 4 KiB-page targets) from
     **`tensor_align`** (`64 B` CPU cache-line / backend tensor alignment;
     `RC-02`, `RC-08`), `offset <= isize::MAX as u64`, and checked `u64`
     arithmetic matching the deterministic `SteadyStateArena` sizing formula
     in [`unpolar-ffi-abi.md`](../../specs/unpolar-ffi-abi.md).
   - **Policy (`unpolar_admission::verify_profile_policy` / `verify_plan`):**
     takes `&AdmittedModel`, `UnverifiedPlan` (populated after the dry-run
     `ggml_backend_sched_reserve_size` query below), `&CalibratedTcb`
     (rejecting `null` entries in release), and `&ProfileCap`, returning
     `Result<PlanAdmission { plan: VerifiedPlan, warnings }, PlanReject>`:
     checks `plan_total_bytes = steady_arena_bytes + compute_arena_bytes +
     total_tcb_bytes + product_reserve_bytes + product_overhead_bytes` against
     `formal/hardware-tcb.yaml` (hard reject `PlanReject::OverProfileCap` above
     `profile_cap_bytes` for all models; on `ios-decision`,
     `PlanReject::OverRealLoadGate` at `>= 115.00 MiB` for project defaults,
     `PlanReject::SystemPrefixSlotNotAllowed` if
     `PrefixReuseStrategy::SystemPrefix3Slot` is requested on any profile where
     `allow_system_prefix_slot != true` (fail-closed default `false`, rejecting
     `ios-decision`, `macos-cpu-ref`, and any profile not explicitly opting in
     via `engine-build-config.yaml`), and `PlanWarning::NearRealLoadGate` for
     imported BYOM models),
     dynamic `block_count` / `full_attention_interval` layer counts (zero
     hardcoded `24 / 18 / 6`), explicit `K * graph_context` metadata budgeting
     (`graph_context_slots = K`), `artifact_bytes <= artifact_cap_bytes`,
     backend/ISA admissibility (`MMAP` only, `repack = false`, `mlock = false`,
     `sequences_per_decode = 1`), and `PromptFit` / `vocab_size <= embed_rows`.
2. Implement pure `ArenaSlicer` in **`crates/unpolar-arena`** (zero `ggml-sys`
   or OS dependency under `MOD-01`, so `Kani` and `Miri` prove non-overlapping
   slicing directly without C/C++ FFI) and the **two-domain Static Arena
   (`BoundedArenaBackend`)** in `crates/unpolar-ggml-runtime` (never in
   `crates/unpolar-ffi/src/arena_bind.rs`, keeping `unpolar-ffi` free of
   `ggml-sys`; [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)),
   exercised in `FV-02` on a synthetic CPU graph (real Qwen3.5 and Metal
   wiring follow in `ENG-04`/`ENG-04b`):
   - **Domain A — Steady State Arena:** owning `BoundArena` (no `'a`) consumes
     `VerifiedPlan` via `BoundArena::try_alloc_once(plan)` and allocates one
     pre-allocated contiguous slab aligned to `slab_align` (`16 KiB` / `4 KiB`)
     for unified 1-slot KV cache + dynamic `gdn_layer_count` (18 on R2
     `pico`/`pico-t`) 2-slot Gated DeltaNet recurrent/conv states (or 3 slots
     under `SystemPrefix3Slot` when permitted by `allow_system_prefix_slot:
     true`, `HybridStateSlots`) + option
     logits (`ggml_backend_cpu_buffer_from_ptr` / Metal shared buffer) sliced
     strictly by `unpolar_arena::ArenaSlicer` at `arena_base + plan.offset[i]`
     (with `tensor_align = max(64, buft_align)` per tensor), with
     `ArenaState { Clean, Dirty }` and **non-faulting `BoundArena::drop`**
     ordering (`backend synchronize -> ggml_backend_buffer_free -> free slab`;
     active slots are zeroed in `reset()` while mapped and synchronized, never
     after unmap; `RC-08`).
   - **Domain B — Frozen Compute Scratch & pre-allocated `ggml_context`:**
     query worst-case scratch size via dry-run
     `ggml_backend_sched_reserve_size` **before** calling `verify_plan`
     (`RC-02`, `RC-16`), admit Domain B `compute_arena_bytes =
     sched_reserve_bytes + K * graph_context_meta_bytes` (`graph_context_slots
     = K`, `graph_size_cap = 64 * block_count` = `1536` on 24-layer R2,
     preparing `GraphProvider` for `O12` `GraphCache`) through `verify_plan`,
     reserve the scratch **once** at model load, and reuse pre-allocated
     `ggml_context` buffers (`no_alloc = true`, reset via `ggml_reset` per
     step) with zero `sched_reserve` or `vbuffer_realloc_count == 0` during
     `eval_item` (readable via `unpolar_engine_diagnostics`).
3. Verify the **per-thread fail-open `TrackingSystemAlloc`** (non-default
   Cargo feature `global-tracking-alloc`) and **OS-scoped `MemoryTelemetry`**
   (`RC-03`, `FV-A03`, `FV-A04`):
   - Use **stable zero-alloc TLS** via `.try_with()` (safe during thread
     teardown, never panicking with `AccessError`, never nightly
     `#[thread_local]`) with both `HOT_PATH_DEPTH: Cell<u32>` and per-thread
     `HOT_PATH_VIOLATIONS_TLS: Cell<u64>` plus a re-entrancy guard inside
     `GlobalAlloc`, so concurrent host threads calling
     `PromptFitPort`/`cancel`/tests are never intercepted and never race on a
     shared violation counter; forbid allocating Rust callbacks on `ggml` worker
     threads.
   - Inside `GlobalAlloc`, **never** panic or `SIGABRT` (which would crash
     under `panic = "abort"`): increment `HOT_PATH_VIOLATIONS_TLS` (and the
     global diagnostic counter) and allow the allocation to proceed (true
     fail-open in production), while enforcing `strict-alloc-audit` via
     per-thread delta `assert_eq!(violations_delta, 0)` in `HotPathGuard::drop`
     and post-`eval_item` in tests/`bench/`/`TCB-01`.
   - Verify Darwin `MemoryTelemetry` (`bench/telemetry` feature only —
     explicitly excluded from App Store release builds: summing
     `malloc_statistics_t.size_in_use` across all zones with null-checked
     `introspect` + `vm_deallocate` and `ledger_phys_footprint` separately over
     200 iterations of one fixed worst-case prompt) on a synthetic C `malloc`
     leak using the non-flaky bounded-delta stability rule:
     `delta(10->200) <= max_jitter_kib && delta(100->200) <= max_jitter_kib`
     evaluated **separately** for `malloc_zones` and `phys_footprint`
     (`FV-A04`). Real Metal `@autoreleasepool` and physical jitter calibration
     run in `ENG-04`/`PERF-R2-02`/`FV-03`.
4. Write `FORM-02` verification harnesses (placing all `kani::assume(...)`
   annotations strictly under `formal/kani/**` included via
   `#[cfg(kani)] #[path = "../../formal/kani/..."]`, `FV-A06`):
   - **Parametric small-`N` `Kani` (`#[kani::proof]` with explicit
     `#[kani::unwind(K)]` bounds and 30 min CI hang timeout)** over
     `unpolar-core` (`verify_arena_layout`), `unpolar-admission`
     (`verify_profile_policy` + GGUF/archive `MODEL-06` integer-overflow
     bounds with fixed `MAX_KV`/`MAX_TENSORS` arrays), **`unpolar-arena`
     (`ArenaSlicer` bounds/alignment `slab_align` vs `tensor_align`)**,
     `TrackingAlloc<MockInner>` + `Drop`, and `unpolar-ffi` marshalling
     isolated behind `--no-default-features` (zero `ggml-sys` / Apple framework
     linkage: `null`, `len = 0`, `len > isize::MAX`, OOM error returns,
     caller-owned error buffer; `FV-A03`); pair with `proptest` at full
     1,000-tensor model scale.
   - **`Miri`** over syscall-free pure-Rust slices (`unpolar-core`,
     `unpolar-admission`, **`unpolar-arena` `ArenaSlicer`** over Rust-allocated
     aligned buffers, with `#[cfg(not(miri))]` boundary wrappers around
     `ggml_*`/`mmap`).
   - **Split sanitizer CI matrix (`FV-A02`, `FV-A01`, via `cargo xtask
     check-formal --suite ...`):** run on synthetic `unpolar-ffi` stubs + C++
     `try/catch` shims + synthetic `ggml-sys` CPU graph:
     - `ubuntu-latest` job 1 (`ASan` Rust+C + `UBSan` C++ harness, target-scoped
       `CFLAGS_x86_64_unknown_linux_gnu`, without `global-tracking-alloc`);
     - `ubuntu-latest` job 2 (`TSan` with `-Z build-std` + `rust-src`,
       target-scoped `CFLAGS_x86_64_unknown_linux_gnu`, without
       `global-tracking-alloc`);
     - `macos-26` separate `UNPOLAR_SANITIZER_BACKEND=cpu-ref swift test
       --sanitize=address` and `--sanitize=thread` over synthetic CPU-only
       `DecisionKit` FFI stubs (root `Package.swift`, never mixing Rust nightly
       `compiler-rt` with Xcode `libclang_rt.*.dylib`);
     plus compile-time Rust `const` and C `_Static_assert` ABI layout checks
     (`size_of`/`align_of`/`offset_of`) and `MOD-01` (`cargo xtask
     check-modularity`). Full-stack `DecisionKit` (`eval_item` + `cancel` +
     `unload` + `PromptFitPort`) sanitizer verification runs in
     [FV-03](FV-03-uvocab-kani-fuzz-dti-tla-tcb01-and-engine-skill.md).

## Verification and acceptance

- Under the [FV-01](FV-01-formal-verification-adr-tcb-schema-and-skills.md)
  local limits, run Kani, pure Rust Miri and the two Ubuntu sanitizer
  configurations at the same source revision, one binary at a time.
  Record each result separately and demonstrate that a seeded out-of-bounds
  arena access fails verification before removal. Retain the native Apple
  allocator checks on Apple hardware.
- `cargo xtask check-formal` passes on PR Stage `B`, Nightly, and release
  (correctness-first with explicit parametric small-`N` `#[kani::unwind(K)]`
  bounds + 30 min CI hang guard + split sanitizer jobs on synthetic FFI/C++
  stubs per [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md)
  and [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)).
- Seeded breaks each fail `FORM-02` deterministically:
  - removing live-interval overlap check, violating `slab_align` /
    `tensor_align`, exceeding `profile_cap_bytes` by 1 byte, or exceeding
    `real_load_gate_mib` (`115 MiB`) for a project default on `ios-decision`
    fails `verify_plan` / `Kani`;
  - allowing `offset + aligned_len > arena_len` fails `ArenaSlicer` `Kani`;
  - removing `null`/`len`/caller-error-buffer validation fails `--no-default-features`
    `unpolar-ffi` `Kani`;
  - allocating `1 B` in Rust inside a `HotPathGuard` scope increments
    `HOT_PATH_VIOLATIONS` without aborting inside `GlobalAlloc` and fails
    `assert_eq!(HOT_PATH_VIOLATIONS, 0)` on `HotPathGuard::drop` under
    `strict-alloc-audit`, while a concurrent non-hot-path thread allocating
    succeeds;
  - a seeded synthetic C `malloc` leak fails `delta(10->200) <= max_jitter_kib
    && delta(100->200) <= max_jitter_kib` in `MemoryTelemetry`, and a seeded
    C++ out-of-bounds write or data race across synthetic FFI stubs fails the
    respective `ASan+UBSan` / `TSan` job.
