---
type: ADR
status: Accepted
amends: "0072 (aligns 078p real-load Safari tab-pressure gate to the tightest admitted >= 8 GB mobile floor device), 0074 (two-level ModelExecutor + unpolar-ggml-runtime seam, MOD-01 strict crate DAG modularity + unpolar-arena, versioned cross-platform unpolar-ffi C ABI with UnpolarByteSource/UnpolarTokenizerScratch/AtomicU8 3-state lease/13 UnpolarStatus codes/cancel_flag/caller error buffer, 256-byte .uvocab v1 header with normalizer_id/body_crc32/Section 2 piece_hash_table/Section 3 merges, GGML_METAL_EMBED_LIBRARY=ON and SwiftPM linkerSettings, canonical unprefixed forbidden_symbols), 0075 (splits ENG-04 into ENG-04 + ENG-04b, adds unpolar cutover card ENG-05b, defines LlamaRuntime coexistence isolation forbidding ld -r), 0076 (fixes PERF-13 milestone cumulative_anchor, per-metric thresholds, activation_release filtering, N>=20 + canary thermal gate + TelemetrySink + PrefillGraph/QuestionGraph lm_head slicing), 0080 (two-domain Static Arena Steady State + frozen ggml_backend_sched_reserve Compute Scratch, formal/hardware-tcb.yaml outside contract/, TLS fail-open TrackingSystemAlloc, backend-aware @autoreleasepool + bounded-delta libmalloc check, parametric small-N Kani + ASan/UBSan/TSan + BPE differential fuzzing + centered-logit ENG-05 parity), 0084 (fixes ENG-02a sealed traits, EngineSession Dirty/needs_reset Drop/active_lang, Bytes(u64) verify_plan, AdmittedModel->VerifiedPlan->BoundArena witness chain, Swift 6 ~Copyable + actor boundary, and overkill simplifications)"
amended_by: "0089 (shifts post-R2 SingleSlotKvTruncate / BYOM / ANE references from R3 to R4 and generalizes PrefixReuseStrategy::MacSystemPrefix3Slot to SystemPrefix3Slot gated fail-closed by per-profile allow_system_prefix_slot: bool, default false), 0091 (shifts post-R3 BYOM/ANE/imported-site references to R5 and open model tuning/CUDA to R6 while inserting dedicated R4 engine optimization after R3), 0093 (resolves Android page-size alignment: android-arm64 uses Alignment::Page16K = 16_384 bytes and 16 KiB ELF LOAD alignment for Android 15+ / Google Play 16 KB page compatibility; Alignment::Page4K applies strictly to x86_64), 0094 (adds opt-hillclimb draft skill, cargo xtask opt-trial, pre-commit/pre-push anti-tamper hooks, and CI verify-opt-trial-guard job under OPT-GUARD-01), 0095 (enforces R3 future cross-platform compatibility checks preserving Alignment::Page16K/Page4K and MOD-01 isolation prior to R4 multi-platform builds)"
---
# ADR-0085: R2 pre-implementation hardening — modular runtime seam, versioned cross-platform FFI ABI, sound type-level design, pragmatic formal/sanitizer verification, and predictable performance

## Context

**[user requirement, 2026-12-24 UTC]** Following the 4-release split of
[ADR-0084](0084-r2-engine-first-type-design-and-hardening.md), a six-angle
pre-implementation audit of the R2 architecture at commit `74a786c` surfaced
concrete engineering walls across modularity, type-level design, formal
verification, performance predictability, Apple XCFramework packaging, and
schedule before the Data Science Summit AI Edition talk in June 2027. The owner
approved resolving all identified walls in one coordinated hardening pass
across `unpolar-architecture`, `unpolar-inference`, and `unpolar-performance`
before R2 starts.

Facts verified in this repository:

1. `BoundedArenaBackend` single-slab pointer slicing (`ADR-0080`) conflicted
   with `ggml_backend_sched` (`ENG-04`, which owns `ggml_gallocr` for
   `BLAS`+`CPU` and `Metal`), lived in `crates/unpolar-ffi/src/arena_bind.rs`
   (leaking `ggml-sys` into the C-ABI crate), and coupled `unpolar-core`
   directly to `ggml` graphs and `&mut BoundArena` (breaking whole-model
   backends such as R3 `ANE-01`, LiteRT, or ONNX Runtime).
2. `TrackingSystemAlloc` returning `null_mut()` from `GlobalAlloc::alloc`
   under `panic = "abort"` triggers `handle_alloc_error -> SIGABRT` (crashing
   `.appex`/XPC instead of failing open), and a process-global
   `IN_DECODE_HOT_PATH` atomic breaks concurrent host threads. Meanwhile a
   uniform `<= 16 KiB` default-zone `libmalloc` check flakes on
   `backend-ggml-metal` (Objective-C command buffers, non-default zones,
   missing `@autoreleasepool`) and was omitted from `ENG-01`.
3. `ENG-02a` mandated sealed traits in `unpolar-core` (which cannot compile
   across sibling workspace crates), left `EngineSession<'a, S>` vulnerable to
   poisoned KV/Gated DeltaNet state on `Err`/`Drop` and blind to EN↔PL `seq 0`
   re-prefill, decoupled `VerifiedPlan` from `BoundArena`, mixed float `MiB`
   with `Bytes(u64)` in `verify_plan`, and omitted Swift 6 `~Copyable` /
   `actor` FFI safety.
4. `UnpolarEngine.xcframework` packaging omitted `GGML_METAL_EMBED_LIBRARY=ON`,
   assumed `libtool -static` links `libc++`/`Accelerate`/`Metal`, lacked
   `LlamaRuntime` vs `UnpolarEngine` `ggml_*` coexistence isolation during
   `ENG-02..ENG-05`, and lacked a product cutover card in `github.com/bajor/unpolar`
   after `ENG-05` removes `BasalRuntime`. In `BUILD-01`, `macos-decision`
   omitted `Metal`/`ggml_backend_metal_init` from required checks while bare
   `llama` in `forbidden_links` collided with our own `PreTokenizer::LlamaBpe`
   (`llama_bpe`).
5. `.uvocab` v1's 64-byte header had zero bytes for `normalizer_id`, BOS/EOS/
   byte-fallback flags, or section offsets despite `TOK-02` clause 6 requiring
   `normalizer_id`, and `ENG-03` left `qwen2` negative-lookahead pre-tokenization,
   zero-alloc hot-path tokenization, `encode_ordinary` special-token
   prohibition, BPE differential fuzzing, and 2-pass `<= 16 MiB` streaming
   compilation underspecified.
6. "Full Kani unwind bounds" risks CBMC SAT explosion on 250k-vocab hash tables
   and 1,000-tensor graphs; `Kani`/`Miri` cannot execute `ggml-sys`/Metal/Swift/
   `mmap` (leaving the primary `unsafe` FFI boundary without `ASan`/`UBSan`/
   `TSan`); and `ENG-05` probability-only `<= 0.01` parity is blinded by
   softmax saturation.
7. `PERF-13`'s `cumulative_anchor: last-release-or-eng05` reset to `0%` on
   every `main` merge because `REL-02` cuts a MINOR release on every merge;
   `PERF-R2-02` attempted to build R4 CUDA profiles in R2; `N = 10` p95 and
   lagging `thermalState` weakened thermal/variance control; and `078p`
   required an unowned/unadmitted 6 GB RAM iPhone while `ENG-05` omitted
   real-load Safari tab-pressure re-qualification.

## Decision

**[user requirement, 2026-12-24 UTC]**

1. **Two-level engine modularity seam and policy/mechanism split (`ENG-02`,
   `ENG-04`, `ENG-04b`, `FV-02`).**
   - `crates/unpolar-core` (`#![no_std]` + `alloc`, `#![forbid(unsafe_code)]`)
     owns a backend-agnostic `ModelExecutor` trait (`prefill`,
     `checkpoint_or_copy_state`, `eval_suffix`, `reset`) and parameterizes
     `EngineSession<'a, E: ModelExecutor, S>` over `&'a mut E`, plus three
     clean internal seams (implementing only R2 concrete types, zero speculative
     R3 code): `ModelFamily` (R2: `Qwen35Hybrid`), `DecisionContract` (R2:
     `BasalFormat2`), and `TokenizerEngine` (R2: `tok-bpe-bytelevel`).
   - A dedicated `crates/unpolar-arena` crate (zero `ggml-sys` dependency so
     `Kani` and `Miri` verify `ArenaSlicer` directly), a thin contract crate
     `crates/unpolar-ggml-spi` (`[unpolar-core, ggml-sys]`, defining the
     `GgmlBackendProvider` trait that bridges `backend-ggml-*` adapters and
     `unpolar-ggml-runtime` cleanly under `MOD-01` without raw pointers), and
     `crates/unpolar-ggml-runtime` own the pure arena slicing, GGUF v3
     `mmap` weight loader, Qwen3.5 hybrid forward graph (dynamically derived
     `block_count` / `full_attention_interval` — 18 Gated DeltaNet + 6 GQA
     Attention on `pico`/`pico-t` — with unified 1-slot KV + 2-slot GDN
     `HybridStateSlots`, `GraphProvider` seam with `graph_context_slots = K`
     for `O12`, and feature-gated `#[cfg(feature = "debug-tap")]` `DebugTap`
     layer-by-layer tensor comparison), plus `BoundedArenaBackend` (removed
     from `crates/unpolar-ffi/src/arena_bind.rs` so `unpolar-ffi` stays a
     thin, backend-agnostic C-ABI facade with zero direct `ggml-sys` or
     `unpolar-ggml-spi` imports). **[user requirement, 2026-12-26 UTC]** In R2
     we add only `unpolar-ggml-spi` (keeping the R2 workspace at 10 production
     crates plus dev-only `crates/unpolar-testkit`), deferring any further
     split of `unpolar-ggml-runtime` into standalone `unpolar-gguf` and
     `unpolar-graph-qwen35` crates to **R3** when a second BYOM model arrives.
     Blocking gate **`MOD-01`** (`cargo xtask check-modularity`) enforces the
     strict crate dependency DAG (including forbidding `pub use unpolar_ggml_spi`
     re-exports so `unpolar-ffi` uses closed enum dispatch rather than
     `dyn GgmlBackendProvider`), dev-only isolation of `unpolar-testkit`
     (default deps `[unpolar-core]` with zero `ggml-sys` so pure crates run
     Miri/`dev-check` in `< 30 s`, optional feature `ggml-spi` for
     `assert_backend_provider_contract`, and forbidden as a dev-dep of
     `unpolar-core` to prevent duplicate-crate cycles), and independent
     `--no-default-features` crate builds on every commit and PR so engine
     optimizations cannot erode module isolation. Whole-model backends (R3
     `ANE-01`, future LiteRT/ONNX Runtime) implement `ModelExecutor` directly
     with zero `ggml` or host-arena coupling.
   - Split Static Arena into two verified domains: **(a) Steady State Arena**
     (KV cache, dynamically derived `gdn_layer_count` — 18 on R2 `pico`/`pico-t`
     — Gated DeltaNet recurrent/conv states, option logits) allocated once as a
     contiguous buffer sliced strictly by `VerifiedPlan`; **(b) Compute Scratch**
     reserved once at model load via `ggml_backend_sched_reserve` on the
     worst-case graph shape (plus `K * graph_context` metadata for
     `GraphProvider`), queried via `ggml_backend_sched_get_buffer_size`,
     validated against `verify_plan`'s `compute_arena_bytes` cap before
     admission, and frozen (zero reallocations during `eval_item`).
   - Separate pure arena math (`unpolar_core::plan_validator::verify_arena_layout`
     with profile-parameterized `min_align_bytes` supporting both `16 KiB` Apple
     Silicon and `4 KiB` x86_64/Android) from platform/product policy
     (`unpolar_admission::verify_profile_policy` owning `124/115 MiB` tiering,
     `artifact_cap_bytes`, `PromptFit`, and backend flags).

2. **Versioned, cross-platform `unpolar-ffi` C ABI and multi-browser readiness
   (`ENG-02`, `docs/06`, `docs/07`).**
   - Lock the C ABI before `cbindgen` freezes `unpolar_ffi.h`:
     `unpolar_abi_version() -> u32`, `struct_size` on config/out structs
     (caller sets `struct_size = sizeof(Struct)`; Rust rejects
     `struct_size < BASE_SIZE` with `UNPOLAR_STATUS_ABI_MISMATCH` and ignores
     trailing zero-initialized extension bytes when `struct_size > BASE_SIZE`),
     `unpolar_capabilities()`; `UnpolarByteSource` represented as a C struct
     `#[repr(C)] struct UnpolarByteSource { struct_size: u32, kind: u32, data:
     UnpolarByteSourceData }` (validated via `TryFrom<u32>` on `kind` so no
     raw `#[repr(C)] enum` crosses FFI) supporting `PathUtf8` (`1`),
     `PosixFd { fd, offset, len }` (`2`, requiring 16 KiB aligned `offset` for
     Metal), `Win32Handle` (`3`), and
     `MappedSlice { ptr, len, release_cb, release_ctx }` (`4`, 16 KiB aligned
     for Metal, where caller guarantees backing memory stays immutable and
     valid until `unpolar_*_destroy`, which invokes optional
     `release_cb(release_ctx)` exactly once; R2 implements `PathUtf8`,
     `MappedSlice`, and POSIX `fd` `mmap`); separate opaque handles
     (`UnpolarTokenizer*` `Sync` + `UnpolarTokenizerScratch*` for zero-alloc
     hot-path encoding, `UnpolarEngine*` owning weights/arena/per-engine
     `ggml_threadpool` with 3-state `AtomicU8` lease `FREE=0/LEASED=1/DESTROYING=2`,
     `UnpolarSession*`); explicit diagnostics and warm-up entry points
     (`unpolar_engine_diagnostics` reading `UnpolarEngineDiagnostics` including
     atomic `HOT_PATH_VIOLATIONS`, `vbuffer_realloc_count`, and
     `warmup_runs_completed`, plus `unpolar_engine_warmup` for Metal shader
     warm-up and `O13` bounded prefetch); closed 13-code `UnpolarStatus` integer codes (`OK = 0`
     through `BUFFER_TOO_SMALL = 11` plus `UNKNOWN = 255`, with `out_ids ==
     NULL` size query); mandatory caller-owned `(char* err_buf, size_t
     err_buf_len)` (including `capabilities` and `engine_destroy`, forbidding
     shared static error buffers); and optional `const uint8_t* cancel_flag` on
     `prefill` and `eval_question` (caller guarantees pointer validity for the
     duration of the FFI call; Rust reads via `AtomicU8::load(Ordering::Acquire)`
     inside `ggml_abort_callback` and at Metal chunk boundaries and returns
     `UNPOLAR_STATUS_CANCELLED`). Full C-ABI rules live in
     [`docs/specs/unpolar-ffi-abi.md`](../specs/unpolar-ffi-abi.md).
   - Enforce compile-time ABI assertions: distinct incomplete C structs (never
     `void*`), `#[repr(transparent)]` raw `u32` inputs converted via `TryFrom`
     (never raw `#[repr(C)] enum` across FFI), Rust `const { assert!(size_of /
     align_of / offset_of) }` + C `_Static_assert` + `cargo xtask
     check-ffi-header` diff gate (`BUILD-01`).
   - Confine Apple `PreparationStamp`, App Group, `UnpolarBundledModel.framework`,
     and XPC strictly to Swift `DecisionKit`/`platform-apple` (zero Apple/Safari
     leakage in Rust), and document a thin `NativeTransport` port in
     `platform/web-extension` (Safari `sendNativeMessage` now; Chrome/Firefox/
     Edge persistent `connectNative` 4-byte length-prefixed stdio + `1 MiB`
     reply cap + MV3 `service_worker` later).

3. **Sound Pragmatic Type-Level Design and overkill trims (`ENG-02a`, `ENG-02`,
   `ENG-03`, `ENG-05`).**
   - Drop standard Rust sealing on cross-crate adapter traits (enforce via
     Cargo feature isolation, `compile_error!` guards, and `DEP-01`).
   - Add `Dirty` typestate + safe `Drop` cleanup invariant + `ArenaState { Clean,
     Dirty }` + `active_lang: PromptLanguage` and `PrefixReuseStrategy`
     (`DualSlotCopy` default in R2; `MacSystemPrefix3Slot` optional macOS-only
     variant for section 34.5 lead 7's 37-token system prefix, hard-rejected on
     `ios-decision` by `verify_profile_policy`; `SingleSlotKvTruncate` slot
     for R3 non-hybrid BYOM models) on `EngineSession`, mirrored by a runtime
     FSM + monotonic `generation_id` in `unpolar-ffi`. To avoid Rust `E0509` (cannot move out of a type that
     implements `Drop`) without `unsafe` and without an `Option` wrapper in
     `#![forbid(unsafe_code)]` `unpolar-core`, `EngineSession<'a, E, S>` wraps
     a non-`Copy` `SessionInner<'a, E>` that owns `impl Drop` and carries
     `needs_reset: bool` (starting `false` in `Idle`, set `true` upon entering
     `Prefilled`/`Evaluated`/`Dirty`, and cleared on clean `reset()`):
     consuming state transitions move `inner` cleanly without `E0509` (since
     `EngineSession` itself has no `Drop` impl), while abnormal drop of
     `SessionInner` calls `executor.reset()` only when `needs_reset == true`
     (avoiding a wasted ~50 MiB reset when dropping cleanly from `Idle`).
   - Wire the complete witness chain strictly in integer `Bytes(u64)` without
     impossible cross-crate sealing: `AdmittedModel` ->
     `verify_plan(&AdmittedModel, UnverifiedPlan, &CalibratedTcb, &ProfileCap)
     -> Result<PlanAdmission, PlanReject>` -> owning
     `BoundArena::try_alloc_once(plan: VerifiedPlan)` (no `'a`, owns plan +
     digests) -> `EngineSession::with_session(&mut E, &dyn HotPathHook, |sess|
     ...)` (where `unpolar-core` defines the `HotPathHook` trait and
     `unpolar-ffi` passes its TLS `TrackingSystemAlloc` hook; `NoopHotPathHook`
     is used in pure unit tests).
   - Add `Logit(f32)`, `TempScale(f32)` (`finite && > 0.0`), `-0.0 -> +0.0`
     normalization in `FiniteProb`, `VocabDigest`-tagged `BoundedTokens` and
     `VerifiedQuestion` (O(1) 32-byte digest check, no `GhostCell`), and
     `QuantFormat::checked_tensor_bytes(dims)`.
   - Enforce `[workspace.lints]` (`#![forbid(unsafe_code)]` in pure crates;
     `deny(unsafe_op_in_unsafe_fn, clippy::undocumented_unsafe_blocks,
     clippy::unwrap_used, clippy::expect_used, clippy::panic,
     clippy::indexing_slicing, clippy::arithmetic_side_effects,
     clippy::cast_possible_truncation, clippy::cast_sign_loss,
     clippy::cast_possible_wrap)` + `#[must_use]`), Swift 6 `~Copyable` handle
     RAII + `actor RustDecisionExecutor` + `throws(DecisionEngineError)` in
     `DecisionKit`, and **8 core `trybuild` compile-fail tests + 1
     feature-gated `ios-decision` compile-fail test** (`MetalBackend` absent
     under `--no-default-features --features ios-decision`) on pinned
     `rust-toolchain.toml`.
   - Simplify overkill: replace `AlignedOffset<const ALIGN: usize>` with
     profile-parameterized `Alignment` (`Cpu64 | Page4K | Page16K`), scope the
     no-raw-primitive rule to domain quantities/IDs (not `.as_u64()`/`.len()`),
     and assert `size_of::<Idle>() == 0 && size_of::<EngineSession<E, Idle>>()
     == size_of::<EngineSession<E, Prefilled>>()`.

4. **Safe `TrackingSystemAlloc`, backend-aware `libmalloc` guard, parametric
   Kani, FFI sanitizers, tokenizer hardening, and raw-logit `ENG-05` parity
   (`ENG-01`, `ENG-03`, `ENG-04`, `FV-01`..`FV-03`, `ENG-05`).**
   - Scope `TrackingSystemAlloc` strictly per-thread via a stable Rust
     thread-local hot-path depth counter
     (`thread_local! { static HOT_PATH_DEPTH: Cell<u32> = const { Cell::new(0) }; }`,
     zero contention, zero nightly `#[thread_local]` dependency, and safe under
     concurrent host threads; gated behind Cargo feature `global-tracking-alloc`
     so future Rust hosts do not hit duplicate `#[global_allocator]`). Enforce
     hard failure **only** in tests/`bench/`/`TCB-01` (`strict-alloc-audit`);
     production release builds allow the allocation (true fail-open, zero
     `SIGABRT`) and increment an atomic diagnostic counter
     (`HOT_PATH_VIOLATIONS`).
   - Mandate `@autoreleasepool` inside the Metal `eval_item` boundary
     (`ENG-04`/`ENG-04b`), inspect all zones via `malloc_get_all_zones`
     (`malloc_statistics_t.size_in_use` + `vm_deallocate`, gated to bench/
     telemetry builds and excluded from App Store release) behind an OS-scoped
     `MemoryTelemetry` adapter, calibrate `ios-decision` CPU jitter and
     bounded-delta stability (`delta(10->200) <= max_jitter_kib &&
     delta(100->200) <= max_jitter_kib` checked separately for `malloc_zones`
     and `ledger_phys_footprint` over 200 iterations of one fixed worst-case
     prompt after `ggml_backend_synchronize` + `@autoreleasepool` drain) in
     `ENG-01` and `macos-decision` Metal jitter in `ENG-04`/`PERF-R2-02`, and
     pin `calibrated_on: { device_model, os_version, os_build, ggml_tag }` +
     per-profile stale-slack warnings (`tcb_headroom_mib > 5.0 MiB` on
     `ios-decision`, `> 15.0 MiB` on `macos-decision`) in `POL-01`-protected
     `formal/hardware-tcb.yaml` (placed under `formal/` outside `contract/` so
     recalibrations never force a `MODEL-08` MAJOR bump).
   - Replace unbounded "full Kani unwind bounds" with explicit parametric
     small-`N` symbolic bounds (`N <= 8` tensor intervals, `capacity <= 8` hash
     table with inductive proof, pure slice cores for Miri, 30 min CI hang
     timeout), pair with 250k-scale `proptest` + `cargo-fuzz`, and add a
     platform-split **`ASan` + `UBSan` + `TSan`** matrix over `ggml-sys` + C++
     shims + `unpolar-ffi` + `DecisionKit` to `FORM-02` (mutually exclusive
     jobs — never combining `ASan` and `TSan` in one binary):
     - **Linux `x86_64` CI:** `ASan + UBSan` job and separate `TSan` job over
       `ggml-sys` (CPU) + `unpolar-ggml-runtime` + `unpolar-ffi`.
     - **macOS `arm64` CI/local:** `ASan + UBSan` job on hosted macOS CI runs
       CPU-only `UnpolarReference` + `unpolar-ffi` + `DecisionKit` Swift
       harness (with the Metal FFI boundary covered on local Apple Silicon /
       self-hosted hardware), plus a separate CPU-only `TSan` job (excluding
       Apple Metal driver internals, which are not TSan-instrumented).
   - Upgrade `.uvocab` v1 header to a fixed **256-byte** little-endian,
     8-byte-aligned layout (normative binary specification in
     [`docs/specs/uvocab-v1-format.md`](../specs/uvocab-v1-format.md),
     including 1-file streaming section ordering, `header_crc32` +
     `body_crc32`, and unified `canonical_vocab_sha256` matching `TOK-02` Tier
     2):
     - `0..8` (`8 B`): `magic = b"UVOCAB01"`
     - `8..56` (`12 × u32 = 48 B`): `format_version`, `algorithm_id`,
       `pretokenizer_id`, `normalizer_id` (the sole authoritative normalizer
       field — no duplicate `nfc_normalize` flag bit), `flags` (`byte_fallback`,
       `add_bos`, `add_eos`, `add_dummy_prefix`),
       `vocab_size`, `merge_count`, `special_count`, `bos_id`, `eos_id`,
       `unk_id`, `header_size (= 256)`
     - `56..64` (`8 B`): `total_file_bytes: u64`
     - `64..96` (`32 B`): `canonical_vocab_sha256` (binding algorithm,
       pretokenizer, normalizer, vocab, sorted `(left_id, right_id)` merges,
       and specials — excluding `bos/eos/unk/add_bos/add_eos` so GGUF and
       `tokenizer.json` agree identically)
     - `96..192` (`6 × (offset: u64, length: u64) = 96 B`): `section_table`
       (`0: token_offsets`, `1: token_bytes_blob`, `2: piece_hash_table`,
       `3: merges`, `4: special_tokens`, `5: reserved_section`)
     - `192..196` (`4 B`): `header_crc32` (IEEE CRC-32 over `[0..192]` + `[196..256]`)
     - `196..200` (`4 B`): `body_crc32` (IEEE CRC-32 over payload `[256..total_file_bytes]`, verified in `ModelPreparation`, skipped by `.appex` `from_bytes_header_only`)
     - `200..256` (`56 B`): zero-filled `reserved` bytes (validated `== 0`).
     Split `TokenizerEngine` into `encode_ordinary` (`SpecialTokenMode::Forbid`
     against untrusted post special-token injection) and
     `encode_template_with_specials`, specify a zero-alloc hand-written `qwen2`/
     `qwen35` pre-tokenizer + `encode_into(&mut scratch)` (`TokenizerScratch`
     sized to `7,200 B` post-NFC ordinary / `>= 8,192 B` template) + 1-file
     Pass 0/1/2 `mmap` streaming compiler (`<= 16 MiB` heap on 248k `pico`) +
     pre-compiled `.uvocab` published in `unpolar-inference` model releases, and
     add BPE differential fuzzing against the sole pinned Hugging Face
     `tokenizers` oracle in `ENG-03`/`FV-03`.
   - Strengthen `ENG-05` parity beyond saturated probabilities: `ENG-04b`
     implements feature-gated `#[cfg(feature = "debug-tap")]` `DebugTap`
     (using upstream `ggml_backend_sched_set_eval_callback`, forbidden in
     production release artifacts by `BUILD-01` and excluded from
     `strict-alloc-audit`) and verifies live against the still-present
     `llama.cpp b12110` runtime; dedicated card **`ENG-04c`** runs
     layer-by-layer `DebugTap` tensor parity across all 24 layers (18 GDN + 6
     GQA) plus `token_embd`, `output_norm`, and `lm_head` and freezes
     `POL-01`-protected `perf/debug-tap-ref-b12110-{floor-mobile,floor-mac}.jsonl`
     (outside `contract/`) before switchover; and `ENG-05` freezes centered
     pre-temperature option logits (`logit_k - mean_j logit_j`) + top-16
     last-position logits from `llama.cpp b12110` under `POL-01`-protected
     `perf/parity-ref-b12110-*.jsonl` (outside `contract/`) before removing
     it — enforcing binding centered option-logit parity (`max_abs_diff <= 1e-2`),
     `MODEL-05 <= 0.01` on calibrated probabilities across `DEC-01`,
     `n_ubatch`/`n_batch` boundaries (`63/64/65/511/512/513`), multi-question
     (`1/3/9`) + EN↔PL switches, and the `071b` 200–300 post PL+EN corpus
     (`Flip Rate <= 0.5%`, `Delta ECE <= 0.005`), extends
     `EngineSessionIsolation.tla` (`FV-03`) with `PrefillChunk`/`EvalChunk`/
     `AbortToDirty`/`LangSwitchReprefill`/`SupersedeTimeout`/`Reload`/`Done`
     (plus optional macOS-only `seq_sys` + KV `[0..S)` invariant), and replaces
     single-hash formal drift tracking in `verify-engine-formal` with
     per-module `module_tree_sha256` (covering all 10 production crates,
     `formal/kani`, `formal/tla`, and `formal/hardware-tcb.yaml`) + dependency
     matrix so local formal refreshes only re-run proofs affected by changed
     modules (keeping full CI PR proofs unchanged).

5. **Packaging, linkage, coexistence isolation, and `unpolar` cutover card
   (`ENG-02`, `ENG-04`, `ENG-04b`, `ENG-05`, `ENG-05b`, `BUILD-01`).**
   - Pin `crates/ggml-sys` explicitly to the `ggml/` subtree of pinned
     `ggml-org/llama.cpp` (guaranteeing every Qwen3.5 Gated DeltaNet op), and
     harden `ggml.patches[]` in `BUILD-01` with a hard cap of
     **`max_active_patches: 5`** (exceeding 5 requires an explicit owner ADR to
     prevent silently forking `llama.cpp`) plus a mandatory **`verify_test`**
     regression test per patch entry verifying after every `ggml` tag bump that
     the patch still works and is still needed.
   - Mandate `GGML_METAL_EMBED_LIBRARY=ON` (and `GGML_METAL_SHADER_DEBUG=OFF`)
     when Cargo feature `metal` is enabled, define `cargo xtask
     assemble-xcframework` + SwiftPM wrapper `UnpolarEngine` `linkerSettings`
     (`.linkedLibrary("c++")`, `Accelerate`, `Foundation`, and `.when(platforms:
     [.macOS])` for `Metal`/`MetalKit`) + per-slice `PrivacyInfo.xcprivacy`,
     isolate `UnpolarEngine.xcframework` from `LlamaRuntime.xcframework` during
     `ENG-02..ENG-05` strictly via disjoint SwiftPM test/bench targets never
     linking both in one Mach-O binary (`ld -r` is explicitly forbidden), add
     `Metal` + `ggml_backend_metal_init` to `macos-decision` required checks,
     and split `forbidden_links` (Mach-O `LC_LOAD_*` framework/dylib names) from
     canonical unprefixed `forbidden_symbols` (exact C-API prefixes like
     `llama_model_`, `llama_decode`, with leading `_` stripped by the auditor,
     preventing false positives on Rust `LlamaBpe`).
   - Split `ENG-04` into `ENG-04` (GGUF v3 `mmap` loader + `ggml-sys` +
     `unpolar-ggml-spi` + Apple backend adapters + `ggml_threadpool`/QoS/
     `GGML_NATIVE=OFF` + Metal residency/GPU proof), `ENG-04b` (Qwen3.5 hybrid
     GDN+Attention graph + dynamic `block_count`/`full_attention_interval`
     `HybridStateSlots` + `GraphProvider` + `PrefillGraph`/`QuestionGraph`
     sliced `lm_head` + `#[cfg(feature = "debug-tap")]` `DebugTap` + raw-logit
     parity), and `ENG-04c` (layer-by-layer `DebugTap` parity verification
     against `llama.cpp b12110` prior to `ENG-05` switchover), and add
     `ENG-05b` in `github.com/bajor/unpolar` covering the MAJOR `DecisionKit`
     bump, `BasalRuntime` removal, macOS XPC cutover, `.uvocab` v1
     provisioning, and `REL-01` qualification.

6. **Predictable performance, `078p` floor alignment, CI ergonomics, and DSS
   June 2027 critical path (`PERF-R2-01`, `PERF-R2-02`, `078p`, `ENG-01`,
   `CI-R2-01`, `DEAD-R2-01`, `ARCH-SYNC-R2-01`).**
   - Pin `PERF-13` `cumulative_anchor` to an explicit owner-approved milestone
     SHA/tag in `POL-01`-protected `engine-perf-matrix.yaml` (never
     auto-advancing on `REL-02` MINOR tags), split drift thresholds per metric
     (`%` latency, `+1.0 MiB` iOS / `+10.0 MiB` macOS RAM, absolute band for
     `model_load_ms`), filter `perf-matrix` by `activation_release <=
     current_release`, align `PERF-13` stage to `B (main/perf/*/bump/*) N R I`,
     and unify verdict strings (`cumulative-drift` + `tcb-exceeded`) across
     `PERF-R2-02` and `engine-perf-matrix/SKILL.md`.
   - Harden benchmark statistics: `warmup >= 3`, `measured >= 20`, 3-process
     aggregation (`median` latency, `max` RAM/`ru_majflt`), inter-row cooldown
     + 1-item canary-throughput thermal gate (`±5%` of cold-nominal reference),
     explicit noise-band formula in percentage points
     (`max(3.0, ceil(300.0 * IQR / median))`), and wireless `devicectl`
     `systemCrashLogs` + on-device timestamp check.
   - Add zero-cost `TelemetrySink` (`NoopTelemetry` ZST in prod,
     `MachClockTelemetry` -> `#[repr(C)] PhaseTimingsUs` in `bench/`) and two
     static graphs (`PrefillGraph` skipping `lm_head`; `QuestionGraph` slicing
     `lm_head` via `ggml_get_rows` to 2–5 option-code rows) + configurable
     KV/GDN dtype (`O11`) and `madvise` (`O13`).
   - Align `078p` to the tightest owned/admitted mobile floor (`>= 8 GB`
     `floor-ipad` or admitted `8 GB` iPhone under 12–15 Safari tabs, since
     `iphone-performance-gaming-tier` admits only `>= 8 GB` devices
     **[assumption until 33.12 / P17 passes]**) and require re-running `078p`
     real-load Safari pressure in `ENG-05`/`ENG-05b`.
   - De-risk CI and schedule: batch `ci.example.yml` `macos-26` jobs within the
     5-job cap (`CI-R2-01`); move whole-repo `Periphery` (`DEAD-R2-01`) to PR
     Stage B / Nightly (keeping fast `rustc -D dead_code`/`cargo-machete`/
     `knip`/`vulture` in `pre-push`); add `UNPOLAR_PERFORMANCE_REPO` and
     non-deadlocking two-repo merge order to `ARCH-SYNC-R2-01`; decouple
     read-only `ENG-01` from `DEAD-R2-01`/`ARCH-SYNC-R2-01` (while gating
     `ENG-05` on both so neither is an orphan); run `ENG-02a` right after
     `ENG-02`, then parallelize `FV-02` and `ENG-03` after `ENG-02a` (with
     `ENG-04` starting after `FV-02`); and set a `2027-03-01` calendar cutoff
     on `llama.cpp`-only R1
     experiments (`O10`/`O11`/`O13`, kept as soft optional inputs to `O14`) so
     R2 lands cleanly before DSS June 2027.

## Consequences and verification

- Updated specs: `engine-build-config.example.yaml`,
  `engine-perf-matrix.example.yaml`, `hardware-tcb.example.yaml`,
  `modules.example.yaml`, `state-freshness-contract.yaml`,
  `r1-delivery-contract.yaml`, `budgets.example.yaml`.
- Updated/new R2 cards: `ENG-01`, `ENG-02`, `ENG-02a`, `ENG-03`, `ENG-04` +
  `ENG-04b` + `ENG-04c` (`DebugTap` layer-by-layer switchover parity), `ENG-05`,
  `ENG-05b` (new `github.com/bajor/unpolar` cutover card), `FV-01`..`FV-03`,
  `PERF-R2-01`, `PERF-R2-02`, `CI-R2-01`, `DEAD-R2-01`, `ARCH-SYNC-R2-01`, plus
  `078p` floor alignment.
- Synchronized docs in `github.com/bajor/unpolar-inference`
  (`docs/r2-engine-architecture.md`, `docs/r2-model-requirements.md`) and
  simplified Polish explanations in `github.com/bajor/unpolar-performance`
  (`src/silnik-r2.html`, `src/bezpieczenstwo-r2.html`, `src/pamiec.html`,
  `src/slownik.html`, `data/plan.json`, `data/meta.json`).

Acceptance: `verify_architecture.py all`, `next_ticket.py --check`,
`unpolar-inference` checks, and strict `verify_performance_sync.py all` pass
with zero errors.
