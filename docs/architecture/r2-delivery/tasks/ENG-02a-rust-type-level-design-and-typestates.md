---
type: Issue
id: "ENG-02a"
trail: ENG
repository: github.com/bajor/unpolar-inference
depends_on: ["ENG-02"]
status: Deferred
release: R2
---
# ENG-02a. Pragmatic Rust type-level design and typestates in `unpolar-core` and `unpolar-admission` (R2)

**[user requirement, 2026-12-24 UTC; hardened by ADR-0085]** Implements the
mandatory pragmatic type-level design (Alexander Granin) for the R2
`#![no_std]` + `#![forbid(unsafe_code)]` Rust engine crates `unpolar-core` and
`unpolar-admission` (plus the Swift 6 `~Copyable` / `actor` FFI wrapper in
`DecisionKit`), making unverified arena allocation, cross-item state poisoning,
vocab/model mismatch, unit confusion, invalid probabilities, and illegal
platform backends unconstructable at compile time with zero runtime overhead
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
- [ENG-02](ENG-02-rust-core-and-declarative-build-configurator.md) and
  [FV-02](FV-02-static-arena-verify-plan-zero-alloc-and-ffi-kani.md)
- `github.com/bajor/unpolar-inference/docs/r2-engine-architecture.md`

## Deliver

1. **Newtypes and validated domain units (`unpolar-core`, `unpolar-admission`)
   — no raw `u64`/`usize`/`f32` for domain quantities or IDs (explicit
   conversion accessors such as `as_u64()`/`get()`/`len()` remain allowed):**
   - `Bytes(u64)` (checked arithmetic only) and `ContextTokens` /
     `PromptTokens` / `PostAllowanceTokens` for `n_ctx` / `PromptFitPort` math.
   - `Alignment` closed enum (`Cpu64 = 64`, `Page4K = 4_096`, `Page16K =
     16_384` — avoiding `const ALIGN` monomorphization bloat across mixed
     CPU+Metal profiles and supporting future 4 KiB x86_64/Android pages) and
     `AlignedOffset { offset: Bytes, align: Alignment }` enforcing
     `offset <= isize::MAX as u64` and `offset % align == 0`.
   - `QuantFormat` (`F32 | F16 | Q8_0 | Q5_K | Q4_K`) with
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
2. **End-to-end integer witness chain for Admission and Static Arena
   (`unpolar-admission` + `unpolar-core::plan_validator`):**
   - `unpolar-admission` produces `AdmittedModel` (binding `model_sha256`,
     `vocab_sha256`, `Provenance`, dense-only proof, and validated runtime
     envelope enforcing `n_ubatch <= n_batch <= n_ctx && n_outputs_max >= n_seq_max`).
   - Pure mechanism `verify_arena_layout(raw: UnverifiedPlan, constraints:
     &ArenaConstraints)` validates interval disjointness, alignment, and
     checked `Bytes(u64)` totals (zero floats in `verify_plan`; YAML `MiB`
     converted conservatively at load: ceil TCB charges, floor caps).
   - Policy wrapper `verify_plan(admitted: &AdmittedModel, raw: UnverifiedPlan,
     tcb: &CalibratedTcb, profile: &ProfileCap) -> Result<PlanAdmission,
     PlanReject>` (where `CalibratedTcb` rejects any `null` entry in release
     builds and `PlanAdmission { plan: VerifiedPlan, warnings }`) enforces
     dual thresholds on `ios-decision` using `contract/hardware-tcb.yaml`
     (single home): hard reject `PlanReject::OverProfileCap` above `124.00 MiB`
     for all models, and `PlanReject::OverRealLoadGate` at `>= 115.00 MiB` for
     project defaults (emitting `PlanWarning::NearRealLoadGate` for imported
     BYOM models).
   - `BoundArena` (in `crates/unpolar-ggml-runtime`, owning — no `'a`)
     **consumes and owns** `VerifiedPlan` via `BoundArena::try_alloc_once(plan:
     VerifiedPlan)` so mismatched plan/arena/model binding is unconstructable.
3. **Poison-proof session-isolation typestate (`EngineSession<'a, E: ModelExecutor, S>`):**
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
       (handles `active_lang` EN↔PL `seq 0` re-prefill and
       `PrefixReuseStrategy::DualSlotCopy` cleanly; R3 slot
       `SingleSlotKvTruncate` for non-hybrid BYOM models)
     - `reset_or_cancel(self) -> EngineSession<'a, E, Idle>` available on both
       `Prefilled` and `Dirty`, clearing KV/GDN buffers and marking
       `ArenaState::Clean`.
   - To satisfy Rust's move rules without `E0509` or `unsafe` under
     `#![forbid(unsafe_code)]`, `EngineSession<'a, E, S>` wraps its handle in
     `Option<SessionInner<'a, E>>`: consuming transitions call `.take()` to
     move cleanly into the next typestate, while `impl Drop for
     EngineSession<'_, E, S>` sees `Some(inner)` on abnormal drop (e.g. `?`
     early return) and unconditionally calls `inner.executor.reset()` to zero
     KV/GDN state and mark `ArenaState::Clean` (or `Dirty` if reset fails).
     `unpolar-ffi` mirrors this FSM plus a monotonic `generation_id` across
     `extern "C"`.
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
   - In `DecisionKit` (`ENG-02`/`ENG-05`), wrap opaque C pointers in Swift 6
     `UnpolarEngineHandle: ~Copyable` inside `actor RustDecisionExecutor`
     (compile-time exclusive `&mut` access and RAII `deinit`), keep
     `UnpolarTokenizerHandle` immutable `Sendable`, and map `UnpolarStatus`
     exhaustively with `throws(DecisionEngineError)`.
5. **Focused `trybuild` compile-fail matrix (8 core cases + 1 feature-gated
   `ios-decision` case on pinned `rust-toolchain.toml`) and `proptest` suites
   (`TYPE-01`, `PROP-01`):**
   - **8 core `trybuild` compile-fail fixtures:** (1) `eval_question` on `Idle`,
     (2) `eval_question` on `Dirty`, (3) `eval_question` after `reset_or_cancel`,
     (4) constructing `VerifiedPlan` outside `plan_validator`, (5) calling
     `verify_plan` without `AdmittedModel`, (6) constructing `BoundArena`
     without `VerifiedPlan`, (7) mixing `Logit` / `FiniteProb` / `TempScale`,
     (8) mixing `ContextTokens` / `Bytes`.
   - **1 feature-gated `ios-decision` compile-fail fixture** (invoked via
     `cargo test --no-default-features --features ios-decision`): referencing
     `MetalBackend` fails compilation on `ios-decision`.
   - `proptest` suites verifying `FiniteProb` (including `-0.0` normalization),
     `TempScale`, `AlignedOffset`, `QuantFormat::checked_tensor_bytes`, and
     `EngineSession` `Drop`/error cleanup.

## Verification and acceptance

- Every domain quantity/ID in public signatures of `crates/unpolar-core` and
  `crates/unpolar-admission` uses validated newtypes/ADTs; `#![forbid(unsafe_code)]`
  and `[workspace.lints]` pass with zero warnings.
- All 8 core `trybuild` tests plus the 1 feature-gated `ios-decision`
  `trybuild` test fail compilation for invalid states and pass the suite;
  `PURE-01`, `Miri`, and `Kani` pass with zero UB and zero typestate marker
  overhead (`size_of::<Idle>() == 0 && size_of::<Prefilled>() == 0 &&
  size_of::<Dirty>() == 0 && size_of::<EngineSession<E, Idle>>() ==
  size_of::<EngineSession<E, Prefilled>>()`).
- `verify-engine-arch-sync` (`ARCH-SYNC-01`) confirms `docs/r2-engine-architecture.md`
  and `unpolar-performance/src/silnik-r2.html` match the delivered types.

## Stop conditions

Do not introduce Free Monad / heavy effect frameworks ([ADR-0014](../../adr/0014-functional-feature-core.md)),
`GhostCell` / `for<'v>` lifetimes across FFI, `const generic` tensor dimensions
`[B, H, D]`, or withdrawn `DEC-03` bit-exact determinism
([ADR-0083](../../adr/0083-withdraw-deterministic-inference.md)).
