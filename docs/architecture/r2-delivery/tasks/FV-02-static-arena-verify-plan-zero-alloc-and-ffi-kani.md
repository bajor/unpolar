---
type: Issue
id: "FV-02"
trail: FV
repository: github.com/bajor/unpolar-inference
depends_on: ["ENG-02", "ENG-02a"]
status: Deferred
release: R2
---
# FV-02. Two-domain Static Arena (`verify_plan`), TLS fail-open `TrackingSystemAlloc`, backend-aware `libmalloc` guard, and `FORM-02` Kani/Miri/Sanitizers

**[user requirement, 2026-12-21 UTC; hardened by ADR-0085]** Implements the
pure `#![no_std]` + `#![forbid(unsafe_code)]` Static Arena layout validator
(`verify_arena_layout`) and admission policy (`verify_profile_policy`), the
two-domain `BoundedArenaBackend` in `crates/unpolar-ggml-runtime`, the
per-thread fail-open `TrackingSystemAlloc` hot-path guard, the backend-aware
C/C++ `libmalloc` stability check, and `FORM-02` verification (`Kani` + `Miri`
+ `ASan`/`UBSan`/`TSan`) over arena slicing, `unpolar-ffi`, and
`unpolar-admission` ([ADR-0080](../../adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md),
[ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)).

## Read first

- [ADR-0080](../../adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md),
  [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md), and
  [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)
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
     (`live(a) ∩ live(b) => disjoint(a, b)`), profile-parameterized
     `min_align_bytes` (`64 B` CPU / `4 KiB` or `16 KiB` page/GPU),
     `offset <= isize::MAX as u64`, and checked `u64` arithmetic.
   - **Policy (`unpolar_admission::verify_profile_policy` / `verify_plan`):**
     takes `&AdmittedModel`, `UnverifiedPlan`, `&CalibratedTcb` (rejecting
     `null` entries in release), and `&ProfileCap`, returning
     `Result<PlanAdmission { plan: VerifiedPlan, warnings }, PlanReject>`:
     checks `plan_total_bytes = steady_arena_bytes + compute_arena_bytes +
     total_tcb_bytes + product_reserve_bytes` against `contract/hardware-tcb.yaml`
     (hard reject `PlanReject::OverProfileCap` above `profile_cap_bytes` for
     all models; on `ios-decision`, `PlanReject::OverRealLoadGate` at
     `>= 115.00 MiB` for project defaults and `PlanWarning::NearRealLoadGate`
     for imported BYOM models), `artifact_bytes <= artifact_cap_bytes`,
     backend/ISA admissibility (`MMAP` only, `repack = false`, `mlock = false`,
     `sequences_per_decode = 1`), and `PromptFit` / `vocab_size <= embed_rows`.
2. Implement the **two-domain Static Arena (`BoundedArenaBackend`)** in
   `crates/unpolar-ggml-runtime` (never in `crates/unpolar-ffi/src/arena_bind.rs`,
   keeping `unpolar-ffi` free of `ggml-sys`; [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)):
   - **Domain A — Steady State Arena:** owning `BoundArena` (no `'a`) consumes
     `VerifiedPlan` via `BoundArena::try_alloc_once(plan)` and allocates one
     pre-allocated contiguous slab for KV cache + 18-layer Gated DeltaNet
     recurrent/conv states (`HybridStateSlots`: `seq0` prefix + `seq1` work) +
     option logits (`ggml_backend_cpu_buffer_from_ptr` / Metal shared buffer)
     sliced strictly at `arena_base + plan.offset[i]`, with `ArenaState {
     Clean, Dirty }` and `Drop` zeroing.
   - **Domain B — Frozen Compute Scratch:** reserved **once** at model load
     via `ggml_backend_sched_reserve` on the worst-case graph shape, queried
     via `ggml_backend_sched_get_buffer_size()`, validated against
     `VerifiedPlan.compute_arena_bytes` before admission, and frozen (zero
     `sched_reserve` or reallocation calls during `eval_item`).
3. Verify the **per-thread fail-open `TrackingSystemAlloc`** (feature-gated
   `global-tracking-alloc`, using a thread-local hot-path depth counter
   `#[thread_local]` / `pthread_getspecific` TLS so concurrent host threads
   calling `PromptFitPort`/`cancel`/tests are never intercepted; hard-fail
   **only** in tests/`bench/`/`TCB-01` via
   `#[cfg(any(test, feature = "strict-alloc-audit"))]`, while production
   release builds allow the allocation for true fail-open without `SIGABRT`
   and increment `HOT_PATH_VIOLATIONS`), **and** the **OS-scoped,
   backend-aware `MemoryTelemetry` native-allocation check** (on Apple:
   `malloc_get_all_zones` — not default zone alone — plus
   `ledger_phys_footprint` monotonic linear-slope `<= 0` across iter
   `10..100..200` with CPU vs Metal calibrated jitter bounds from `ENG-01`
   [iOS CPU] and `ENG-04`/`ENG-05` [macOS Metal], and mandatory
   `@autoreleasepool` around Metal `eval_item`).
4. Write `FORM-02` verification harnesses covering both pure Rust and the real
   C++/FFI/Swift boundary:
   - **Parametric small-`N` `Kani` (`#[kani::proof]` with explicit bounded
     symbolic scope, e.g. `N <= 8` tensor intervals, plus 30 min CI hang
     timeout)** over `verify_arena_layout`, `verify_profile_policy`,
     `ArenaSlicer` bounds/alignment, `TrackingAlloc<MockInner>` + `Drop`,
     `unpolar-ffi` marshalling (`null`, `len = 0`, `len > isize::MAX`, OOM
     error returns, caller-owned error buffer), and `unpolar-admission`
     GGUF/archive `MODEL-06` integer-overflow bounds; pair with `proptest` at
     full 1,000-tensor model scale.
   - **`Miri`** over syscall-free pure-Rust slices and Rust-allocated aligned
     buffers (`#[cfg(not(miri))]` boundary wrappers around `ggml_*`/`mmap`).
   - **`ASan` + `UBSan` + `TSan`** over `ggml-sys` + C++ `try/catch` shims +
     `unpolar-ffi` + `DecisionKit` Swift↔Rust tests (`eval_item` + `cancel` +
     `unload` + `PromptFitPort` concurrency), plus compile-time Rust `const`
     and C `_Static_assert` ABI layout checks (`size_of`/`align_of`/`offset_of`).

## Verification and acceptance

- `cargo xtask check-formal` passes on PR Stage `B`, Nightly, and release
  (correctness-first with explicit parametric small-`N` Kani bounds + 30 min
  CI hang guard + `ASan`/`UBSan`/`TSan` on the FFI/C++ boundary per
  [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md) and
  [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)).
- Seeded breaks each fail `FORM-02` deterministically:
  - removing live-interval overlap check, exceeding `profile_cap_bytes` by
    1 byte, or exceeding `real_load_gate_mib` (`115 MiB`) for a project
    default on `ios-decision` fails `verify_plan` / `Kani`;
  - allowing `offset + aligned_len > arena_len` fails `ArenaSlicer` `Kani`;
  - removing `null`/`len`/caller-error-buffer validation fails `unpolar-ffi`
    `Kani`;
  - allocating `1 B` in Rust inside `eval_item` fails `strict-alloc-audit`
    while a concurrent non-decode thread allocating succeeds;
  - a seeded C/C++ `malloc` leak inside `eval_item` fails `malloc_get_all_zones`
    / monotonic slope check, and a seeded C++ out-of-bounds write or data race
    across FFI fails `ASan`/`TSan`.
