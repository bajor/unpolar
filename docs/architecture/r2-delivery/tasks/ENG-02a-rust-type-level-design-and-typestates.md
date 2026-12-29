---
type: Issue
id: "ENG-02a"
trail: ENG
repository: github.com/bajor/unpolar-inference
depends_on: ["ENG-02", "ARCH-SYNC-R2-01"]
owner_gate: false
status: Deferred
release: R2
---
# ENG-02a. Pragmatic Rust type-level design and typestates in `unpolar-core` and `unpolar-admission` (R2)

**[user requirement, 2026-12-24 UTC; hardened by ADR-0085]** Implements the
mandatory pragmatic type-level design (Alexander Granin) for the R2
`#![no_std]` + `#![forbid(unsafe_code)]` Rust engine crates `unpolar-core` and
`unpolar-admission` (and tightens non-actor `CancelFlag` typing on the Swift 6
`~Copyable` / `actor` FFI wrapper shell created in `ENG-02`), making unverified
arena allocation, cross-item state poisoning, vocab/model mismatch, unit
confusion, invalid probabilities, and illegal platform backends unconstructable
at compile time with zero runtime overhead
([ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md),
[ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md),
[section 7](../../07-module-catalog-contracts.md),
[section 36](../../36-custom-model-verification-and-import.md)).

## Read first

- [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md) and
  [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)
- [ADR-0080](../../adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md) and
  [ADR-0083](../../adr/0083-withdraw-deterministic-inference.md)
- [Section 7, Contract-first component specification](../../07-module-catalog-contracts.md)
- [Qwen3.5 GGUF contract](../../specs/qwen35-gguf-contract.yaml) and
  [Unpolar FFI ABI contract](../../specs/unpolar-ffi-abi.md)
- [ENG-02](ENG-02-rust-core-and-declarative-build-configurator.md),
  [ENG-04](ENG-04-pluggable-backend-adapters-apple-and-cuda.md), and
  [FV-02](FV-02-static-arena-verify-plan-zero-alloc-and-ffi-kani.md)
- `github.com/bajor/unpolar-inference/docs/r2-engine-architecture.md`

## Deliver

1. **Newtypes and validated domain units (`unpolar-core`, `unpolar-admission`)
   — no raw `u64`/`usize`/`f32` for domain quantities or IDs (explicit
   conversion accessors such as `as_u64()`/`get()`/`len()` remain allowed):**
   - `Bytes(u64)` (checked arithmetic only) and `ContextTokens` /
     `PromptTokens` / `PostAllowanceTokens` for `n_ctx` / `PromptFitPort` math.
   - Distinct slab vs tensor alignment types:
     - `slab_align` (`Alignment::Page16K = 16_384` on Apple Silicon and Android
       `arm64` per [ADR-0093](../../adr/0093-r3-add-firefox-desktop-and-android-companion.md) /
       `Alignment::Page4K = 4_096` on `x86_64`) for contiguous arena slabs
       and Metal `newBufferWithBytesNoCopy:` / 16 KB Android page-rounding
       requirements;
     - `tensor_align = max(64, ggml_backend_buft_get_alignment())` (so
       `Alignment::Cpu64 = 64` strictly covers both CPU `64 B` SIMD and Metal
       `32 B` `buft` alignment cleanly) and
       `AlignedOffset { offset: Bytes, align: Alignment }` enforcing
       `offset <= isize::MAX as u64` and `offset % align == 0` (avoiding
       `const ALIGN` monomorphization bloat across mixed CPU+Metal profiles).
   - Separate file-level `FileQuantRecipe` (`Q8_0 | Q5_K_M | Q4_K_M`) from
     per-tensor `QuantFormat` (`F32 | F16 | BF16 | Q8_0 | Q6_K | Q5_K | Q4_K`)
     with exact `(block_size, type_size)` matching
     [`qwen35-gguf-contract.yaml`](../../specs/qwen35-gguf-contract.yaml) and
     `checked_tensor_bytes(dims: [u32; 4]) -> Result<Bytes, TensorLayoutErr>`
     verifying `dims[0] % block_size == 0` before any tensor reaches `ggml`.
   - `TokenId(u32)` and `SeqId(u8)` (distinct opaque types) plus
     `VocabDigest(VerifiedSha256)` carried by `BoundedTokens` (validated
     `len <= max_state_tokens` and `id < vocab_size`) and `VerifiedQuestion`
     (validated `option_count in 2..=5` and `option_tokens`), checked once in
     `O(1)` against the engine's `tokenizer_sha256` on session entry (pragmatic
     cross-vocab protection without FFI-hostile `GhostCell`).
   - `Logit(f32)` (finite), `TempScale(f32)` (`is_finite() && > 0.0`),
     `FiniteProb(f32)` (rejects `NaN`/`Inf`/outside `[0.0, 1.0]`, normalizes
     `-0.0 -> +0.0`), and `OptionProbs` constructed only via pure
     `OptionLogits::into_probs(cal: &Calibration) -> Result<OptionProbs, MathErr>`
     enforcing `len == question.option_count()` and sum within `PROB_SUM_EPS`
     (`1e-4`).
   - `VerifiedSha256([u8; 32])` constructed only by hash validation.
2. **End-to-end integer witness chain types for Admission and Static Arena
   (`unpolar-admission` + `unpolar-core::plan_validator`; full `verify_arena_layout`
   and `BoundedArenaBackend` runtime implementation live in `FV-02`):**
   - `unpolar-admission` defines `AdmittedModel` (binding `model_sha256`,
     `vocab_sha256`, `Provenance`, `FileQuantRecipe`, dense-only proof, and
     validated runtime envelope enforcing `n_ubatch <= n_batch <= n_ctx &&
     n_outputs_max >= n_seq_max`).
   - Pure integer `SteadyStateArena` sizing contract referencing the
     deterministic integer formula in
     [`qwen35-gguf-contract.yaml`](../../specs/qwen35-gguf-contract.yaml)
     (`slab_align` + per-tensor `tensor_align`, zero floats in `verify_plan`;
     YAML `MiB` converted conservatively at load: ceil TCB charges, floor caps).
   - Witness types `UnverifiedPlan` (carrying `prefix_reuse_strategy:
     PrefixReuseStrategy` — yielding `gdn_slot_count = 2` for `DualSlotCopy` or
     `3` for `SystemPrefix3Slot` — `graph_context_slots: u32` for
     `GraphProvider` [default `K = 1` in `ENG-04b`, `K >= 1` for `O12`
     `GraphCache`], and dynamic `block_count` / `full_attention_interval`
     derived from `AdmittedModel` rather than hardcoded `24 / 18 / 6`),
     `ArenaConstraints`, `CalibratedTcb` (rejecting any `null` entry in release
     builds), `ProfileCap` (carrying fail-closed `allow_system_prefix_slot:
     bool`, default `false`, populated from `engine-build-config.yaml`),
     `PlanAdmission { plan: VerifiedPlan, warnings }`,
     and `PlanReject` (`OverProfileCap` above `124.00 MiB`, `OverRealLoadGate`
     at `>= 115.00 MiB` for project defaults on `ios-decision`,
     `SystemPrefixSlotNotAllowed` if `PrefixReuseStrategy::SystemPrefix3Slot`
     is requested on any profile where `allow_system_prefix_slot == false`,
     `PlanWarning::NearRealLoadGate` for imported BYOM models), with
     `VerifiedPlan` constructible only inside
     `unpolar-core::plan_validator` / `unpolar-admission`.
   - Owning `BoundArena` type contract (no `'a`, implemented in
     `crates/unpolar-ggml-runtime` in `FV-02`) consuming `VerifiedPlan` via
     `BoundArena::try_alloc_once(plan: VerifiedPlan)` with a non-faulting
     `BoundArena::drop` teardown order: `synchronize -> buffer_free -> free slab`
     (zeroing active GDN/KV slots happens only in `reset()` while the backend
     buffer is still mapped and synchronized, never after unmap or during a
     GPU-in-flight drop).
3. **Poison-proof, tokenizer-free session-isolation typestate
   (`EngineSession<'a, E: ModelExecutor, S>`):**
   - Zero-size marker types `Idle`, `Prefilled`, and `Dirty` (`PhantomData<S>`)
     borrowing `&'a mut E` (`E: ModelExecutor`) through a scoped entry point
     `EngineSession::with_session(&mut E, &dyn HotPathHook, |sess| ...)` (where
     `unpolar-core` defines the `HotPathHook` trait and `unpolar-ffi` supplies
     its TLS `TrackingSystemAlloc` guard while pure unit tests pass
     `NoopHotPathHook`, keeping `unpolar-core` free of globals and `unsafe`):
     - `EngineSession<'a, E, Idle>::prefill(self, item: &BoundedTokens, lang:
       PromptLanguage) -> Result<EngineSession<'a, E, Prefilled>,
       (EngineSession<'a, E, Dirty>, EngineErr)>`
     - `EngineSession<'a, E, Prefilled>::eval_question(self, q:
       &VerifiedQuestion) -> Result<(EngineSession<'a, E, Prefilled>,
       OptionProbs), (EngineSession<'a, E, Dirty>, EngineErr)>`
       (parameterized by `PrefixReuseStrategy::DualSlotCopy` default in R2,
       optional `PrefixReuseStrategy::SystemPrefix3Slot` for
       section 34.5 lead 7's 37-token system prefix — gated fail-closed by
       per-profile `allow_system_prefix_slot: bool` [default `false`; `true` on
       `macos-decision`, `false` on `ios-decision` and `macos-cpu-ref`, and
       declaratively opt-in for R4 desktop profiles in
       `engine-build-config.yaml` without changing
       `unpolar-core`/`unpolar-admission`] — and
       R5 slot `SingleSlotKvTruncate` for non-hybrid BYOM models). `EngineSession`
       stays completely **tokenizer-free**: EN↔PL `LangSwitchReprefill` is
       orchestrated by the caller detecting `active_lang != question.lang`,
       calling `reset_or_cancel()`, and re-invoking
       `prefill(new_lang_tokens, new_lang)` with freshly tokenized prompt
       tokens.
     - `reset_or_cancel(self) -> Result<EngineSession<'a, E, Idle>,
       (EngineSession<'a, E, Dirty>, EngineErr)>` available on both `Prefilled`
       and `Dirty`, clearing KV/GDN buffers and returning `Idle` only when
       backend reset succeeds (otherwise keeping `Dirty` with the typed error).
       Under `DualSlotCopy` (default), reset clears all `seq0`/`seq1` GDN and
       KV buffers; under optional `SystemPrefix3Slot` (when permitted by
       `allow_system_prefix_slot: true`), inter-item
       reset clears post buffers (`seq0`/`seq1` and KV `[S..n_ctx)`) while
       preserving the immutable language-bound system prefix (`seq_sys` + KV
       `[0..S)`, where `S` is derived dynamically from the active template —
       37 tokens on the R2 default). On `prefill()`, `seq_sys` is reused ONLY
       when `lang == sys_lang` AND `token_ids[0..S]` match the cached prefix
       tokens bit-for-bit; otherwise `seq_sys` + KV `[0..S)` are cleared and
       rebuilt (and also cleared on `Evict`/`Reload` or `warmup`).
   - **Clean `Drop` without `Option` or `unreachable!()` and zero wasted `Idle`
     reset:** implement `Drop` on the inner field `SessionInner<'a, E>` (which
     carries `needs_reset: bool`, initialized `false` in `Idle`, set `true` on
     entering `Prefilled` or `Dirty`, and cleared on clean `reset_or_cancel()`)
     rather than on `EngineSession<'a, E, S>` itself. Because `EngineSession`
     has no direct `Drop` impl, consuming transitions move `self.inner` into
     the next typestate directly with zero `Option`, zero `E0509`, zero
     `unreachable!()`, and zero `unsafe` under `#![forbid(unsafe_code)]` and
     `deny(clippy::panic)`. When `SessionInner` is dropped cleanly from `Idle`
     (`needs_reset == false`), `Drop::drop` is a zero-cost no-op (avoiding a
     wasted ~50 MiB KV/GDN zero-fill); when dropped abnormally while non-`Idle`
     (`needs_reset == true`), `Drop::drop` calls `self.executor.reset()` to
     zero KV/GDN state and mark `ArenaState::Clean` (or `Dirty` if reset fails).
   - Across `extern "C"`, `unpolar-ffi` mirrors this FSM using a 3-state
     `AtomicU8` single-session lease (`FREE=0, LEASED=1, DESTROYING=2`) on
     `UnpolarEngine` (rejecting concurrent session acquisition or destroy-while-
     leased with `UNPOLAR_STATUS_BUSY` per
     [`unpolar-ffi-abi.md`](../../specs/unpolar-ffi-abi.md)).
4. **Sum types (ADTs), Cargo-feature isolation, and Swift 6 FFI safety
   (no cross-crate sealed-trait trap):**
   - `Provenance::ProjectSigned(Ed25519Proof) | UserImportedUnverified`,
     `Calibration::Fitted(TempScale) | Uncalibrated`, `BackendProfile`,
     `PrefixReuseStrategy`.
   - Do **not** use standard Rust private-supertrait sealing on cross-crate
     adapter traits (`TokenizerEngine`, `ModelExecutor`), which prevents
     sibling workspace crates from implementing them; enforce adapter isolation
     via Cargo features, `compile_error!` target guards (so `MetalBackend`
     does not exist in `ios-decision` builds), and `DEP-01`.
   - Reference the Swift 6 `UnpolarEngineHandle: ~Copyable` / `actor
     RustDecisionExecutor` shell created in `ENG-02` and add strict non-actor
     `CancelFlag` typing (wrapping the atomic `uint8_t` cancellation pointer
     from [`unpolar-ffi-abi.md`](../../specs/unpolar-ffi-abi.md) so cancel
     signals bypass actor isolation cleanly).
5. **Focused `trybuild` compile-fail matrix (8 core cases on pinned
   `rust-toolchain.toml`) and `proptest` suites (`TYPE-01`, `PROP-01`):**
   - **8 core `trybuild` compile-fail fixtures (owned by `ENG-02a`):**
     (1) `eval_question` on `Idle`,
     (2) `eval_question` on `Dirty`,
     (3) `eval_question` after `reset_or_cancel`,
     (4) constructing `VerifiedPlan` outside `plan_validator`,
     (5) calling `verify_plan` without `AdmittedModel`,
     (6) constructing `BoundArena` without `VerifiedPlan`,
     (7) mixing `Logit` / `FiniteProb` / `TempScale`,
     (8) mixing `ContextTokens` / `Bytes`.
   - *(The 9th `trybuild` fixture — referencing `MetalBackend` fails
     compilation on `ios-decision` — is owned by
     [ENG-04](ENG-04-pluggable-backend-adapters-apple-and-cuda.md), where
     `crates/backend-ggml-metal` is created.)*
   - `proptest` suites verifying `FiniteProb` (including `-0.0` normalization),
     `TempScale`, `AlignedOffset`, `QuantFormat::checked_tensor_bytes` (all 7
     tensor formats including `BF16` and `Q6_K`), `FileQuantRecipe`, and
     `EngineSession` `SessionInner::drop` / fallible `reset_or_cancel` cleanup.

## Verification and acceptance

- Every domain quantity/ID in public signatures of `crates/unpolar-core` and
  `crates/unpolar-admission` uses validated newtypes/ADTs; `#![forbid(unsafe_code)]`
  and `[workspace.lints]` (including `deny(clippy::panic)`) pass with zero
  warnings and zero `Option`/`unreachable!()` workarounds in `EngineSession`.
- All 8 core `trybuild` tests fail compilation for invalid states and pass the
  suite; `PURE-01`, `Miri`, and `Kani` pass with zero UB and zero typestate
  marker overhead (`size_of::<Idle>() == 0 && size_of::<Prefilled>() == 0 &&
  size_of::<Dirty>() == 0 && size_of::<EngineSession<E, Idle>>() ==
  size_of::<EngineSession<E, Prefilled>>()`).
- `verify-engine-arch-sync` (`ARCH-SYNC-01`) confirms `docs/r2-engine-architecture.md`
  and `unpolar-performance/src/silnik-r2.html` match the delivered types.

## Stop conditions

Do not introduce Free Monad / heavy effect frameworks ([ADR-0014](../../adr/0014-functional-feature-core.md)),
`GhostCell` / `for<'v>` lifetimes across FFI, `const generic` tensor dimensions
`[B, H, D]`, or withdrawn `DEC-03` bit-exact determinism
([ADR-0083](../../adr/0083-withdraw-deterministic-inference.md)).
