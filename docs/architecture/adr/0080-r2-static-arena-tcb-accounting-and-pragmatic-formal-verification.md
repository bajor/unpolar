---
type: ADR
status: Accepted
amends: "0074 (adds Static Arena + verify_plan + TrackingSystemAlloc zero-alloc hot path and FORM-02 Kani/Miri/cargo-fuzz over unsafe/FFI/tokenizer boundaries; R1 unchanged), 0075 (requires FORM-01, FORM-02 and TCB-01 green via FV-03 before ENG-05 removes llama.cpp), 0076 (extends engine-perf-matrix and PERF-13 with blocking TCB-01 residual validation against contract/hardware-tcb.yaml)"
amended_by: "0081 (the capture and sync TLA+ model is withdrawn), 0083 (withdraws deterministic inference DEC-03; EngineSessionIsolation.tla remains for cross-item state isolation and cancel safety), 0084 (adds dual-threshold verify_plan 124/115 MiB + tightened allocator_slack_mib, closes C/C++ libmalloc blind spot, removes artificial CI time throttling in engine FORM-01/FORM-02, adds mandatory Rust type-level design ENG-02a, and corrects section 4 state-machine count), 0085 (moves two-domain Static Arena binding to crates/unpolar-ggml-runtime, switches TrackingSystemAlloc to TLS fail-open counter without null_mut() SIGABRT, replaces default-zone 16 KiB with backend-aware malloc_get_all_zones + iter 10..100..200 slope <= 0, and sets parametric small-N Kani + 30 min wall-clock timeout + ASan/UBSan/TSan)"
---
# ADR-0080: R2 Static Arena execution, calibrated TCB memory accounting (`TCB-01`), and pragmatic formal verification (`FORM-01`, `FORM-02`)

**Amended on 2026-12-24 UTC by
[ADR-0085](0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md):**
Static Arena binding is split into two domains (`SteadyStateArena` +
`ggml_backend_sched_reserve`) inside `crates/unpolar-ggml-runtime` (not
`unpolar-ffi/src/arena_bind.rs`), `TrackingSystemAlloc` uses a TLS hot-path
guard that fails open in production by incrementing `HOT_PATH_VIOLATIONS`
without returning `null_mut()`, native allocation stability checks all Darwin
zones (`malloc_get_all_zones`) + monotonic slope `<= 0` over iter `10..100..200`
with `@autoreleasepool` on Metal, and `FORM-02` uses parametric small-`N` Kani
with a `30 min` timeout plus `ASan`/`UBSan`/`TSan`.

## Context

**[user requirement, 2026-12-21 UTC; design choice where marked]**
In R2, `github.com/bajor/unpolar-inference` replaces `llama.cpp`'s model layer
with the project's own modular Rust core over existing `ggml` and Core ML
kernels ([ADR-0074](0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md),
[ADR-0075](0075-r2-before-the-talk-and-one-rust-engine.md),
[ADR-0076](0076-r2-engine-platforms-and-per-configuration-performance-matrix.md)).
On `floor-ipad` (`iPad Air M3`), the real `SafariWebExtensionHandler` peaks at
`107.89 MiB` against the `124 MiB` cap (`cap_headroom_mib = 16.11 MiB`,
`jetsam_headroom_mib = 72.11 MiB` under the `180.00 MiB` kernel Jetsam limit,
**[measured, M-2026-12-09]**).

Three concrete gaps remain in the pre-`ADR-0080` R2 design when evolving and
optimizing the Rust engine safely without risking runtime crashes, silent
memory creep, or decision drift:

1. **Dynamic allocation during inference prevents hard runtime RAM bounds.**
   When tensor buffers or scratch memory are allocated dynamically on the heap
   during per-item decode (`eval_item`), an optimization or long browsing
   session can introduce heap fragmentation or transient spikes that breach
   `124 MiB` only after hours of operation, and `try_reserve` reacts only after
   memory pressure is already present.
2. **Engine memory accounting conflates deterministic engine buffers with
   external OS/driver/kernel overhead.**
   In `contract/profiles.yaml`, deterministic buffer sizes (`12.00 MiB` KV
   cache, `38.54 MiB` recurrent state, `9.40 MiB` compute buffer, `0.31 MiB`
   output) sit alongside external overhead (`25.6 MiB` measured `ggml-blas`
   scratch / `25.65 MiB` ledger bound, `~12.78 MiB` unattributed allocator/OS
   overhead, `72.48 MiB` Metal backend,
   **[measured, M-2026-11-24 / M-2026-11-27 / M-2026-12-09]**). Without an
   explicit, machine-checked Trusted Computing Base (TCB) residual contract, an
   OS upgrade or `ggml` bump that silently adds dirty pages is indistinguishable
   from a Rust-core regression.
3. **Formal verification (`FORM-01`, [section 23.3](../23-feature-maps-and-formal-verification.md#233-formal-checks-form-01))
   covers only two Swift product state machines.**
   It does not yet guard the new R2 Rust `unsafe` surface (`unpolar-ffi`
   `extern "C"` C ABI, `BoundedArenaBackend` pointer slicing, `.uvocab` v1
   read-only `mmap` parsing, GGUF `MODEL-06` integer bounds) or the new R2/R3
   concurrent/crash protocols (`OnDeviceQualificationProbe` Jetsam `SIGKILL`
   recovery in `BYOM-03`, and KV/GDN session state isolation under `cancel` in
   `DTI-02` *[amended by ADR-0083: `DTI-02` withdrawn; `EngineSessionIsolation.tla` remains for cross-item state isolation and cancel safety]*).

**R1 is strictly unchanged.** Per [ADR-0055](0055-inference-only-until-dss-2027.md),
this ADR adds zero R1 cards, zero R1 gates, and zero changes to R1 Swift
`DecisionKit` or `llama.cpp b12110`.

## Decision

**[user requirement, 2026-12-21 UTC; design choice where marked]**

1. **Static Arena execution, `verify_plan`, and zero-allocation hot path (`TrackingSystemAlloc`).**
   In R2 (`ENG-02`, `ENG-04`, `FV-02`), the Rust inference core moves all
   steady session buffers (KV cache, recurrent GDN state, output logits) and
   intermediate compute scratch into a pre-allocated **Static Arena** sized once
   at model load:
   - A pure `#![no_std]` plan validator (`verify_plan` in `unpolar-core` /
     `unpolar-admission`, zero `unsafe`, returning a privately constructed
     `VerifiedPlan` proof token per [ADR-0084](0084-r2-engine-first-type-design-and-hardening.md))
     checks every proposed static `ExecutionPlan` before a single byte of model
     memory is allocated: non-overlapping live tensor byte intervals
     (`live(a) ∩ live(b) => disjoint(a, b)`), alignment (`64 B` CPU / `16 KiB`
     GPU/page), checked `u64` arithmetic with hard reject above
     `steady_arena_bytes + compute_arena_bytes + tcb.total_bytes + product_reserve_bytes <= profile.cap_bytes`
     plus, on `ios-decision`, a warning / stricter limit `< 115.00 MiB`
     (`real_load_gate_mib`) for project default models ([ADR-0084](0084-r2-engine-first-type-design-and-hardening.md)),
     `artifact_bytes <= profile.artifact_cap_bytes`, backend/ISA admissibility
     (no forbidden backends, no `CPU_REPACK`, `MMAP` only, `sequences_per_decode = 1`),
     and `PromptFit` / `vocab_size <= embed_rows`.
   - `BoundedArenaBackend` (implemented in `crates/unpolar-ffi/src/arena_bind.rs`
     *[amended by ADR-0085: moved to `crates/unpolar-ggml-runtime` with
     two-domain `SteadyStateArena` + frozen `ggml_backend_sched_reserve`]*)
     passes the single pre-allocated contiguous slab to `ggml`
     (`ggml_backend_cpu_buffer_from_ptr` on CPU profiles, and an explicit
     pre-eval ceiling check `backend_alloc_bytes <= plan.compute_arena_bytes` on
     driver-managed backends such as Metal and Core ML) and binds tensor data
     pointers strictly to validated `arena_base + plan.offset[i]` offsets.
   - `TrackingSystemAlloc` wraps `std::alloc::System` in `crates/unpolar-ffi`
     with two `Atomic` counters (`IN_DECODE_HOT_PATH`, `HOT_PATH_VIOLATIONS`,
     zero extra heap overhead). During `eval_item`, any unexpected Rust heap
     allocation fails deterministically in tests and returns `null_mut()` ->
     `UNPOLAR_ERR_OOM` (fail-open) in production *[amended by ADR-0085: TLS
     hot-path depth counter fails open in production by incrementing
     `HOT_PATH_VIOLATIONS` without returning `null_mut()` `SIGABRT`; closed
     `UNPOLAR_STATUS_*` codes replace `UNPOLAR_ERR_*`]*, guaranteeing `0 B` Rust heap
     growth and zero heap fragmentation drift across arbitrarily many posts.
     Because `TrackingSystemAlloc` does not observe direct C/C++ `malloc` /
     `std::async` calls inside `ggml` or Apple Accelerate (`libmalloc`), tests
     and `bench/` additionally enforce a `malloc_zone_statistics` gate on the
     default `libmalloc` zone plus a `ledger_phys_footprint` stability check
     between iteration 10 and iteration 100 of `eval_item` (`delta <= 16 KiB`,
     [ADR-0084](0084-r2-engine-first-type-design-and-hardening.md)) *[amended
     by ADR-0085: replaced by backend-aware `malloc_get_all_zones` +
     `@autoreleasepool` on Metal + monotonic slope `<= 0` across iter
     `10..100..200`]*.

2. **Explicit TCB residual contract (`contract/hardware-tcb.yaml`) and blocking gate `TCB-01`.**
   Every memory charge outside deterministic Rust Static Arenas (OS handler
   baseline, upstream `ggml`/Accelerate/Metal scratch and driver charges, clean
   `mmap` page-table overhead, and pre-hot-path allocator slack) is declared in
   one protected file, `contract/hardware-tcb.yaml`
   ([`hardware-tcb.example.yaml`](../specs/hardware-tcb.example.yaml)), citing
   measurement records (`BUDGET-03`).
   - On every `PERF-11` and `PERF-13` device-lab run (`floor-mobile` and
     `floor-mac`), blocking gate **`TCB-01`** (`cargo xtask perf-matrix compare`)
     computes `measured_residual_mib = ledger_phys_footprint_peak_mib - certified_arena_mib`
     and fails the change or release whenever `measured_residual_mib > tcb.total_mib`
     (forcing explicit recalibration of `contract/hardware-tcb.yaml` under
     `POL-01` and re-validation of `verify_plan` against the profile cap).
   - `github.com/bajor/unpolar-performance` reports the split between
     deterministic Static Arena bytes, calibrated TCB ceiling, and measured
     physical residual per `(configuration × language)` row without altering
     its non-authoritative role.

3. **Rust code-level safety and UB gate `FORM-02` (`Kani` + `Miri` + `cargo-fuzz`).**
   In `github.com/bajor/unpolar-inference` (`FV-02`, `FV-03`), gate **`FORM-02`**
   verifies the thin `unsafe` and parser surface directly on real Rust code
   without requiring a separate proof language:
   - **`Kani`** (CBMC-backed bounded model checking) runs `#[kani::proof]`
     harnesses over `verify_plan` arithmetic, `BoundedArenaBackend` pointer
     binding (`arena_base + offset` stays strictly within `[base, base + len)`
     and aligned), `unpolar-ffi` (`null`, `len = 0`, `len > isize::MAX`, OOM
     error codes, zero panic/unwind), `.uvocab` v1 header/offset parsing and
     open-addressed `piece_hash_table` termination (`occupied < capacity = 2^k`),
     streaming compiler `<= 16 MiB` buffer state bounds, and GGUF `MODEL-06`
     archive/tensor overflow checks.
   - **`Miri`** runs unit and property suites over `unpolar-core`,
     `unpolar-admission`, `unpolar-tokenizer`, and the Rust side of `unpolar-ffi`
     / `BoundedArenaBackend` to catch UB, alignment faults, and aliasing
     violations.
   - **`cargo-fuzz`** maintains a deterministic committed regression corpus for
     `.uvocab` v1 and GGUF parsers at realistic sizes (up to 250k vocabularies)
     beyond Kani's bounded input limits.
   - **Correctness-first CI policy and anti-cheating rules (amended by [ADR-0084](0084-r2-engine-first-type-design-and-hardening.md)):**
     engine verification optimizes strictly for correctness without artificial
     PR CI time caps (`<= 3 min` / `<= 20 min` throttling removed): `cargo xtask
     check-formal` runs full `Kani` unwind bounds *[amended by ADR-0085:
     replaced by parametric small-`N` Kani + `30 min` CI timeout +
     `ASan`/`UBSan`/`TSan`]*, `Miri`, and the committed
     deterministic `cargo-fuzz` corpus (up to 250k vocabularies) on PR Stage
     `B` as well as Nightly (`N`) and release (`R`). Under `LINT-01` and
     `POL-01`, every `kani::assume(...)` must cite a documented contract
     invariant, and every harness must pass a **seeded-break** check proving it
     fails when the guarded check is removed.

4. **Expanded `FORM-01` (`TLA+ / TLC` via `/statechart`) to 3 production state machines (amended by [ADR-0081](0081-no-premium-no-collection-open-model-tuning-in-r3.md) and [ADR-0084](0084-r2-engine-first-type-design-and-hardening.md)).**
   `FORM-01` ([section 23.3](../23-feature-maps-and-formal-verification.md#233-formal-checks-form-01))
   covers three compact TLA+ models checked by pinned JRE/TLC and reported in
   plain words via the `statechart` skill (a fourth model, `CaptureSyncConsent.tla`,
   was withdrawn by `ADR-0081` when collection and sync were removed):
   - `EngineSessionIsolation.tla` (`unpolar-inference`, `FV-03` / `ENG-04`):
     interleavings of `prefill`, `seq_copy`, `eval_question`, `cancel`,
     `evict`, and `handler_restart` *[amended by ADR-0085: extended with
     `PrefillChunk`, `EvalChunk`, `AbortToDirty`, `LangSwitchReprefill`,
     `SupersedeTimeout`, and `Reload`]*, proving zero cross-item KV/GDN state leak
     (`A, B, A` isolation) and no stale generation applying results; runs on
     PR (`Stage B`), Nightly, and release per [ADR-0084](0084-r2-engine-first-type-design-and-hardening.md).
   - `ByomJetsamProbe.tla` (`unpolar`, `FV-04` / `BYOM-03`): `probe_in_progress`
     marker lifecycle with non-deterministic `JetsamSigkill` at every step,
     proving an OOM-killed candidate never corrupts the active `ModelTuple`
     (`REQ-MODEL-ATOMIC`) or creates an infinite crash loop.
   - `ModelActivationRollback.tla` (`unpolar`, `FV-04` / `077`, `BYOM-04`):
     atomic swap, `PromptFitPort` check, and rollback.

5. **Anti-drift verification skills (`bajor/skills` + repo-local skills).**
   Both `github.com/bajor/unpolar-inference` and `github.com/bajor/unpolar`
   vendor the existing generic skills `create-formal-verification-skill`,
   `maintain-formal-verification-skill`, and `statechart` from
   `github.com/bajor/skills` via `skills.lock.json` (`SKL-01`), and generate
   repo-local verification skills (`verify-engine-formal` in `unpolar-inference`,
   draft at [`agents/unpolar-inference/.agents/skills/verify-engine-formal/SKILL.md`](../../agents/unpolar-inference/.agents/skills/verify-engine-formal/SKILL.md);
   `verify-product-formal` in `unpolar`). Each local skill records the exact
   covered source paths and a `sync_commit`; `FORM-01` and `FORM-02` flag any
   change to a covered file past `sync_commit` until re-checked via
   `maintain-formal-verification-skill`.

## Rejected alternatives

- **Translating production Rust MIR via `Charon -> Aeneas -> Lean 4`:** pins an
  unstable nightly `rustc` toolchain, breaks proofs on routine loop/borrow
  refactors during `O12` engine optimization, and requires interactive theorem
  proving expertise that raises review friction without adding meaningful
  runtime safety over Static Arena + `verify_plan` + `Kani` + `Miri` + `TCB-01`.
- **Proving wall-clock latency (`5,000 ms`) with an analytical Roofline model in
  Lean 4:** wall-clock ms on Apple Silicon depend on DVFS thermal state, cache
  contention, Safari tab load, and OS scheduling; an analytical formula gives
  false precision compared to physical device-lab measurements per
  `(configuration × language)` under `PERF-13` (`engine-perf-matrix`).
- **Keeping an optional `Lean 4` `Spec-as-Oracle` track (`FORM-03`) in R2:**
  rejected by owner decision (2026-12-21 UTC) in favor of the leaner 4-card
  Rust + `Kani`/`Miri` + `TLA+` + `TCB-01` core (`FV-01`..`FV-04`) to keep
  toolchain count and review burden minimal.
- **Blocking every routine PR on full-bound solvers (superseded by
  [ADR-0084](0084-r2-engine-first-type-design-and-hardening.md) Decision 4):**
  originally this ADR kept a `<= 3 min` fast `Kani` + `Miri` subset on PR Stage
  `B`, which ADR-0084 removed in favor of correctness-first engine CI.
- **Formally verifying upstream `ggml` kernels or statistical ML quality:**
  upstream kernels are outside our codebase (`ADR-0075`) and model answer
  quality is statistical; numerical parity (`MODEL-05 <= 0.01`) and device-pool
  matrices (`PERF-13`) remain the right guards there (`DEC-03` was later
  withdrawn by [ADR-0083](0083-withdraw-deterministic-inference.md)).

## Consequences and verification

- New spec [`docs/specs/hardware-tcb.example.yaml`](../specs/hardware-tcb.example.yaml)
  and updates to `engine-build-config.example.yaml`,
  `engine-perf-matrix.example.yaml`, and `docs/specs/index.md`.
- [Section 20](../20-enforcement.md#203-gate-catalog) updates `FORM-01` and
  adds R2-only blocking gates `FORM-02` and `TCB-01` (mirrored in
  `verify_architecture.py` `R2_ONLY_GATES`).
- [Section 21](../21-skills.md), [section 23](../23-feature-maps-and-formal-verification.md),
  [section 27](../27-functional-core-verification.md), [section 29](../29-device-performance.md),
  [section 35](../35-deterministic-inference.md), and [section 36](../36-custom-model-verification-and-import.md)
  record the Static Arena, `TCB-01`, `FORM-02`, expanded `FORM-01`, and
  anti-drift skills.
- [R2 delivery backlog](../r2-delivery/README.md) adds track `FV`
  (`FV-01`..`FV-04`) and updates `BYOM-01`, `ENG-01`..`ENG-05`, `DTI-02`, and
  `PERF-R2-02`; `ENG-05` waits for `FV-03` so `llama.cpp` is removed only once
  Static Arena, `FORM-01`, `FORM-02`, and `TCB-01` pass on both floor devices.
- `github.com/bajor/unpolar-performance` reflects the R2 Static Arena + TCB
  accounting split after this ADR merges to `main`.

Acceptance: R1 remains untouched (`ADR-0055`); `verify_architecture.py all`,
`next_ticket.py --check`, and strict `verify_performance_sync.py all` pass with
zero errors; `FV-01`..`FV-04` each require a passing seeded-break check before
closing.
