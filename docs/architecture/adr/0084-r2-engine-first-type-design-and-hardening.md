---
type: ADR
status: Accepted
amends: "0071 (BYOM-01 gates R3 BYOM/ANE/sites rather than R2 engine work), 0074 (R2 implements tok-bpe-bytelevel only and defers tok-unigram-spm and tok-wordpiece to R3/R4; adds pragmatic Rust type-level design in unpolar-core and unpolar-admission), 0075 (splits the former R2 into R2 engine-first before DSS June 2027 and R3 BYOM/ANE/sites after DSS or earlier if R2 finishes ahead of schedule; replaces binary ggml patch ban with POL-01-protected ggml.patches[]), 0076 (moves full windows-cuda and linux-cuda CI builds to R4 ENG-R4-01; extends PERF-13 with dual-baseline slow-creep guard, 4-phase breakdown, ru_majflt and cold_to_warm_ratio), 0080 (adds dual-threshold verify_plan 124/115 MiB + tightened allocator_slack_mib, closes C/C++ libmalloc blind spot alongside TrackingSystemAlloc, removes artificial CI time throttling in engine FORM-01/FORM-02, fixes section 4 CaptureSyncConsent.tla editorial leftover), 0081 (renumbers open model tuning from R3 to R4 so release identifiers are {R1, R2, R3, R4})"
amended_by: "0085 (refines ENG-02a type-level design, replaces full Kani unwind with parametric small-N Kani + 30 min timeout + ASan/UBSan/TSan, replaces default-zone 16 KiB with backend-aware malloc_get_all_zones + iter 10..100..200 slope <= 0, updates PERF-13 cumulative_anchor + per-metric drift caps, and splits ENG-04b and ENG-05b), 0087 (extends release identifiers to {R1, R2, R3, R4, R5} opening R5 after R4 for opt-in local pair collection, strictly local off-app AI pair-to-question labeling, and local personal fine-tuning with local-model evaluation and generalization guard), 0088 (extends release identifiers to {R1, R2, R3, R4, R5, R6} opening sketch Release R6 after R5 for optional one-time paid automation of the public R5 personalized training pipeline), 0089 (shifts all releases after R2 by +1 to {R1, R2, R3, R4, R5, R6, R7}, opening new Release R3 for desktop Chrome cross-platform limits research and native builds — Windows/macOS/Linux only, excluding Android, Edge, and Firefox — moving BYOM/ANE/imported sites to R4, open model tuning and ENG-R5-01 CUDA to R5, local opt-in pair collection to R6, and sketch paid automation to R7), 0091 (shifts releases after R3 by +1 to {R1, R2, R3, R4, R5, R6, R7, R8}: opens R4 for catalog-driven engine optimization, moves BYOM/ANE/imported sites to R5 and open model tuning/CUDA to R6), 0094 (adds R2 autonomous hill-climbing guardrail card OPT-GUARD-R2-01 and blocking gate OPT-GUARD-01 after PERF-R2-02 and FV-03, gating O12 and REL-R2-01), 0095 (adds RULESET-R2-01, DEV-REACH-R2-01, and blocking gate DEV-REACH-01 to R2 before REL-R2-01, and swaps R3 and R4 while keeping R5..R8 unchanged)"
---
# ADR-0084: R2/R3/R4 engine-first split, Rust type-level design, dual-threshold `verify_plan`, C/C++ allocation guard, correctness-first engine CI, controlled `ggml.patches[]`, and enhanced `PERF-13` tracking

**Amended on 2026-12-24 UTC by
[ADR-0085](0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md):**
hardens `ENG-02a` (drops cross-crate sealed traits, adds `Dirty` state and
integer `Bytes(u64)` `verify_plan`), replaces full Kani unwinds with parametric
small-`N` Kani + `30 min` timeout + `ASan`/`UBSan`/`TSan`, upgrades C/C++
allocation checks to `malloc_get_all_zones` + iter `10..100..200` slope `<= 0`,
pins `PERF-13` `cumulative_anchor` to named milestones with per-metric drift
caps, and adds `ENG-04b` and `ENG-05b`.

## Context

**[user requirement, 2026-12-24 UTC]** On 2026-12-24, during a deep-dive review
of the R2 engine architecture, verification stack, and performance tracking
(on top of [ADR-0083](0083-withdraw-deterministic-inference.md)'s withdrawal of
deterministic inference), the owner reviewed concrete architectural friction
points and approved ten targeted changes to keep the R2 engine work fast,
safe, and aligned with the June 2027 Data Science Summit AI Edition talk.

Facts:

1. Prior to this ADR, physical iPad spike
   [`ENG-01`](../r2-delivery/tasks/ENG-01-ios-rust-staticlib-and-tokenizer-memory-spike.md)
   and `ENG-06` waited on closing all eight open questions of
   [`BYOM-01`](../r2-delivery/tasks/BYOM-01-custom-model-verification-architecture.md)
   (including six BYOM-only UX/archive decisions alongside two engine-core
   design items), inverting risk discovery order **[verified in this repository]**.
2. `hardware-tcb.example.yaml` declared both `profile_cap_mib: 124.00` and
   `real_load_gate_mib: 115.00`, but `verify_plan` checked only
   `<= profile_cap_mib`, and `allocator_slack_mib: 13.00` carried legacy
   `llama.cpp` overhead (`12.78 MiB`) that could mask Rust startup leaks after
   `ENG-05` **[verified in this repository]**.
3. Alexander Granin's pragmatic type-level design was documented only for the
   Swift/TypeScript product layer in [section 7](../07-module-catalog-contracts.md),
   not yet locked into the Rust engine crates (`unpolar-core`,
   `unpolar-admission`) **[verified in this repository]**.
4. `TrackingSystemAlloc` intercepts only Rust's `#[global_allocator]` and does
   not observe direct C/C++ `malloc` / `std::async` calls inside `ggml` or
   Apple Accelerate (`libmalloc`) **[verified]**.
5. `ENG-03` required writing and verifying three tokenizer algorithms
   (`tok-bpe-bytelevel`, `tok-unigram-spm`, `tok-wordpiece`) even though both
   bundled defaults (`pico-t`, `basal-omni-pico`) and nearly all current small
   dense models use byte-level BPE **[verified]**.
6. `ENG-04` required full `windows-cuda` and `linux-cuda` CI builds on
   `windows-latest` and `ubuntu-latest` despite R2 shipping Apple platforms
   only and the device pool holding no Windows machine or owned NVIDIA GPU
   **[verified]**.
7. `BUILD-01` banned any diff in the pinned `ggml` source tree, which would
   prevent carrying winning R1 optimization patches (such as `O07` or `O05`)
   into the R2 Rust engine **[verified]**.
8. `ADR-0080` capped PR `FORM-02` at `<= 3 min` (deferring full Kani unwind
   bounds and `cargo-fuzz` to Nightly) and section 4 still contained an
   editorial mention of `4 production state machines` including the withdrawn
   `CaptureSyncConsent.tla` **[verified]**.
9. `PERF-13` compared each commit only against the last green `main` record
   (vulnerable to slow creep across sequential `+2%` commits), lacked a 4-phase
   latency breakdown in `HIST-01`, and omitted `ru_majflt` and
   `cold_to_warm_ratio` from `engine-perf-matrix.example.yaml`
   **[verified in this repository]**.

## Decision

**[user requirement, 2026-12-24 UTC]**

1. **Split releases into four clean identifiers `{R1, R2, R3, R4}` (`R2`
   Engine-first, `R3` BYOM/ANE/imported sites, `R4` open model tuning and full
   CUDA builds), unblocking `ENG-01` from `BYOM-01`.**
   - **R2 (Engine-first, before DSS June 2027):** starts immediately after R1
     release (`065`) and frozen 3-device baseline (`065a`) with R2 start gates (`PERF-R2-01`, `POL-R2-01`,
     `CI-R2-01`, `DEAD-R2-01`, `ARCH-SYNC-R2-01`, optional `BMB-R2-01`), then
     track `ENG` (`ENG-01`, `ENG-02`, `ENG-02a`, `ENG-03`, `ENG-04`, `ENG-05`,
     `ENG-06`), engine formal verification (`FV-01`..`FV-03`), `PERF-R2-02`,
     and engine optimization cards (`O12`, `O14`, `O15`). Neither `ENG-01` nor
     `ENG-06` (nor any other R2 card transitively) depends on `BYOM-01`; the
     former section 36.4 engine-design questions (items 7 and 8) move directly
     into the R2 cards (`ENG-01`, `ENG-02`, `ENG-02a`, `FV-01`, `FV-02`),
     leaving six R3 BYOM-specific design questions in `BYOM-01`.
   - **R3 (BYOM, Core ML ANE, imported sites):** starts after `BYOM-01` closes
     and `ENG-05` replaces `llama.cpp` — scheduled after DSS June 2027, **or
     immediately before the talk if R2 finishes ahead of schedule** (owner
     note: the team works efficiently). Covers `BYOM-01`..`BYOM-06`, `077`,
     `FV-04`, `ANE-01`, imported site documents (`080`..`082a`), and Bombadil
     Safari recheck (`BMB-R3-01`).
   - **R4 (Open model tuning and full CUDA builds):** renumbers the former R3
     open model tuning release (`ADR-0081`) to `R4`, adding full
     `windows-cuda`/`linux-cuda` engine builds (`ENG-R4-01`) alongside `066b`/`066e`/`066f`/`066h`/`066j`/`078d`,
     loops `L0`, `L1`, `L2`, `L5`, and track `D` (`D-01`, `D-02`).
   - Allowed `REL-01` release identifiers become `{R1, R2, R3, R4}` (`docs/20`,
     `docs/05`, `docs/25`, `linear_plan.py`).
2. **Dual-threshold `verify_plan` and tightened `allocator_slack_mib`.**
   - On `ios-decision`, `verify_plan` evaluates the static plan total
     `plan_total_mib = certified_arena_mib + total_tcb_mib + product_reserve_mib`
     against two thresholds in `contract/hardware-tcb.yaml` (single home):
     - **Hard reject (`PlanReject::OverProfileCap`):** `plan_total_mib > profile_cap_mib`
       (`124.00 MiB`) for every model (bundled default or imported).
     - **Real-load gate (`real_load_gate_mib: 115.00 MiB`):**
       `plan_total_mib >= 115.00 MiB` fails with
       `PlanReject::OverRealLoadGate` for project default (basal) models and
       emits a structured warning for user-imported BYOM models.
   - `ENG-01` and `ENG-05` must tighten `allocator_slack_mib` in protected
     `contract/hardware-tcb.yaml` from the legacy `13.00 MiB` down to the
     actual measured value + at most `2.00 MiB` margin.
3. **Mandatory pragmatic Rust type-level design (Alexander Granin) in
   `unpolar-core` and `unpolar-admission` (`ENG-02`, `ENG-02a`, `FV-02`).**
   - Newtypes & validated units (`Bytes(u64)`, `AlignedOffset<const ALIGN: usize>(u64)`,
     `TokenId(u32)`, `SeqId(u8)`, `FiniteProb(f32)` rejecting `NaN`/`Inf`/outside
     `[0, 1]`, `VerifiedSha256([u8; 32])`) — zero raw `u64`/`usize` in public
     signatures.
   - Compile-time proof token typestate for Static Arena: `UnverifiedPlan ->
     verify_plan(&tcb, &profile) -> Result<VerifiedPlan, PlanReject>`
     (`VerifiedPlan` constructor private to `plan_validator`) ->
     `BoundArena<'a>`, preventing `BoundedArenaBackend::bind` on an unverified
     plan.
   - Session-isolation typestate (`EngineSession<'a, Idle>` -> `prefill()` ->
     `EngineSession<'a, Prefilled>` -> `eval_question()` / consuming
     `reset_or_cancel(self) -> EngineSession<'a, Idle>`, zero-byte
     `PhantomData<S>`, paired with RAII `HotPathGuard`) encoding
     `EngineSessionIsolation.tla` invariants at compile time (note: bit-exact
     determinism `DEC-03` remains withdrawn per
     [ADR-0083](0083-withdraw-deterministic-inference.md)).
   - Sum types (ADTs) and sealed traits replacing `bool` flags
     (`Provenance::ProjectSigned(Ed25519Proof) | UserImportedUnverified`,
     `Calibration::Fitted(TempScale) | Uncalibrated`, and Cargo-feature-level
     absence of `MetalBackend` in `ios-decision`).
   - Delivered explicitly via R2 card
     [`ENG-02a`](../r2-delivery/tasks/ENG-02a-rust-type-level-design-and-typestates.md)
     and wired into `ENG-02`, `FV-02`, `docs/07`, `docs/36`,
     `unpolar-inference`, and `unpolar-performance`.
4. **Correctness-first engine CI (no artificial CI runtime throttling in
   `unpolar-inference`).**
   - Optimize engine verification strictly for correctness, never trading away
     proof depth for arbitrary `<= 3 min` / `<= 20 min` CI time caps.
   - In `unpolar-inference`, `FORM-02` (`cargo xtask check-formal`: full Kani
     unwind bounds, Miri, and the committed deterministic `cargo-fuzz` corpus)
     and `FORM-01` (`EngineSessionIsolation.tla` via `/statechart`) run in
     full on PR (`Stage B`) as well as Nightly and release (`N`, `R`).
5. **Close the C/C++ `libmalloc` blind spot alongside `TrackingSystemAlloc`.**
   - Keep `TrackingSystemAlloc` for Rust heap allocations (`0 B` during
     `eval_item`), and add in tests and `bench/` two complementary C/C++
     hot-path checks across `eval_item` iterations 10..100: (a)
     `malloc_zone_statistics` over the default `libmalloc` zone failing if
     `size_in_use` grows by `> 16 KiB`, and (b) `ledger_phys_footprint` growth
     `<= 16 KiB` (`TCB-01`, `FV-02`, `FV-03`, `ENG-05`). The `16 KiB` threshold
     (one Apple Silicon page) is an **[assumption]** until calibrated on
     physical `floor-ipad` in `ENG-01` (section 18).
6. **Tokenizer scope in R2: `tok-bpe-bytelevel` only.**
   - Keep the `TokenizerEngine` trait and the `algorithm_id` field in `.uvocab`
     v1, but in R2 (`ENG-03`) implement and verify only `tok-bpe-bytelevel`.
   - Defer `tok-unigram-spm` and `tok-wordpiece` to **R3** (when a concrete
     BYOM model needs them) or **R4**.
7. **Move full `windows-cuda` and `linux-cuda` builds and CI runners to R4.**
   - In R2 (`ENG-04`), verify core portability with pure
     `cargo check --target x86_64-unknown-linux-gnu` (and optionally
     `x86_64-pc-windows-msvc` without CUDA SDK).
   - Full `windows-cuda` and `linux-cuda` builds (`windows-latest` /
     `ubuntu-latest` CUDA Toolkit, `dumpbin`/`ldd`, RunPod `optional` CUDA
     matrix runs) move to **R4** card
     [`ENG-R4-01`](../r2-delivery/tasks/ENG-R6-01-windows-and-linux-cuda-full-builds.md).
8. **Controlled `POL-01`-protected `ggml.patches[]` list in `BUILD-01` +
   editorial fix in `ADR-0080`.**
   - Replace the binary ban on patching `ggml` in `engine-build-config.yaml` /
     `BUILD-01` with an explicit, `POL-01`-protected `ggml.patches[]` list
     where each patch declares `path`, `sha256`, and an `upstream_pr` URL.
     Unlisted changes to the pinned `ggml` tree still fail `BUILD-01`, and
     hand-written kernels from scratch remain forbidden ([ADR-0075](0075-r2-before-the-talk-and-one-rust-engine.md)).
   - Correct the editorial leftover in `ADR-0080` section 4 (`4 production
     state machines` / `CaptureSyncConsent.tla` -> 3 production state machines,
     noting `CaptureSyncConsent.tla` was withdrawn by `ADR-0081`).
9. **Enhanced `PERF-13` / `HIST-01` tracking and `unpolar-performance` trend
   chart (`PERF-R2-02`).**
   - **Dual-baseline against slow creep:** `cargo xtask perf-matrix compare`
     checks both (a) delta vs last green `main` and (b) cumulative delta vs
     last release / `ENG-05` anchor (hard alarm above `+5%` cumulative drift),
     and reports reference delta vs frozen R1 `B0` in every PR report and in
     `unpolar-performance`.
   - **4-phase latency breakdown in every `HIST-01` / `perf-matrix` entry**
     *[amended by [ADR-0085](0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md):
     superseded by 7-phase `PhaseTimingsUs` in `TelemetrySink` and
     [`docs/specs/perf-matrix-record.schema.json`](../specs/perf-matrix-record.schema.json)]*:
     `tokenize_ms`, `rust_graph_and_bind_ms`, `ggml_compute_ms`, and
     `state_copy_and_readout_ms`.
   - **Page-fault and warm-up metrics:** add `ru_majflt` (major page faults)
     and `cold_to_warm_ratio` to `engine-perf-matrix.yaml` and `PERF-13`.
   - **Combined R1 -> R2 trend chart in `unpolar-performance` (`postep.html`):**
     show R1 (`B0`, `O05`..`O11`) and R2 (`O12`..`O15`) on one timeline with a
     vertical `ENG-05` switch marker and the repeat noise band.
10. **Engine architecture documentation in `unpolar-performance` + start-of-R2
    `verify-engine-arch-sync` skill in `unpolar-inference` (`ARCH-SYNC-R2-01`,
    gate `ARCH-SYNC-01`).**
    - `unpolar-inference` (`docs/r2-engine-architecture.md` and
      `docs/r2-model-requirements.md`) is the authoritative source of truth for
      the R2 engine architecture and diagrams.
    - `unpolar-performance` publishes a clear, diagrammed Polish explanation of
      the R2 engine architecture and the R1 vs R2 comparison table
      (`src/silnik-r2.html`).
    - Card [`ARCH-SYNC-R2-01`](../r2-delivery/tasks/ARCH-SYNC-R2-01-engine-architecture-sync-skill.md)
      runs at the start of R2 in `unpolar-inference` to create and qualify the
      local `verify-engine-arch-sync` pre-push verification skill (gate
      `ARCH-SYNC-01`) keeping `unpolar-performance/src/silnik-r2.html` synced
      with `unpolar-inference`.

## Rejected alternatives

- **Keeping `ENG-01` blocked on full `BYOM-01`:** delays physical iPad Rust
  headroom discovery behind unrelated BYOM UX and archive decisions.
- **Keeping a `<= 3 min` PR fast subset for engine `FORM-02`:** trades away
  correctness guarantees on PRs just to trim CI minutes; the owner explicitly
  prioritizes correctness over CI runtime budget for the engine.
- **Encoding full tensor shapes `[B, H, D]` in Rust `const generics`:** breaks
  runtime BYOM GGUF generality and inflates `staticlib` size via
  monomorphization.
- **Keeping an absolute ban on patching `ggml`:** could prevent carrying a
  proven R1 optimization (`O07` / `O05`) into the R2 engine.

## Consequences and verification

- R1 remains strictly untouched ([ADR-0055](0055-inference-only-until-dss-2027.md)).
- New cards `ARCH-SYNC-R2-01` (R2 start), `ENG-02a` (R2 type-level design),
  and `ENG-R4-01` (R4 full CUDA builds); `BMB-R3-01` sits in R3 alongside
  imported sites (`080`..`082a`); new R2-only gate `ARCH-SYNC-01`
  mirrored in `docs/20-enforcement.md` and `verify_architecture.py`.
- Updated specs: `hardware-tcb.example.yaml`, `engine-build-config.example.yaml`,
  `engine-perf-matrix.example.yaml`.
- Synchronized documentation in `github.com/bajor/unpolar-inference`
  (`docs/r2-engine-architecture.md`, `docs/r2-model-requirements.md`) and
  `github.com/bajor/unpolar-performance` (`src/silnik-r2.html`,
  `src/bezpieczenstwo-r2.html`, `src/postep.html`, `src/index.html`).

Acceptance: `verify_architecture.py all`, `next_ticket.py --check`, and strict
`verify_performance_sync.py all` pass with zero errors; `unpolar-inference` and
`unpolar-performance` pass their full local checks and pin the merged commits.
