---
type: Issue
id: "FV-03"
trail: FV
repository: github.com/bajor/unpolar-inference
depends_on: ["ENG-03", "ENG-04b", "FV-02", "PERF-R2-02"]
owner_gate: false
status: Deferred
release: R2
---
# FV-03. `.uvocab` v1 `Kani`/`Miri`/`cargo-fuzz`, `EngineSessionIsolation.tla`, blocking `TCB-01`, and `verify-engine-formal` skill

**[design choice]** Use `linux-opt-host` for deterministic tokenizer replay,
overnight differential fuzzing and bounded TLC checks in R2.

*(Note: this file retains its historical `-dti-` filename slug for link
stability; deterministic inference `DTI` was withdrawn by
[ADR-0083](../../adr/0083-withdraw-deterministic-inference.md), `FV-A14`.)*

**[user requirement, 2026-12-21 UTC]** Completes engine-side formal
verification, full-stack `DecisionKit` sanitizer verification, and blocking
hardware-TCB calibration before `ENG-05` replaces `llama.cpp`
([ADR-0080](../../adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md)).

## Read first

- [ADR-0080](../../adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md) and [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)
- [`uvocab-v1-format.md`](../../specs/uvocab-v1-format.md) and [`inference-ci.example.yml`](../../specs/inference-ci.example.yml)
- [ENG-03](ENG-03-independent-tokenizer-and-deterministic-checks.md), [ENG-04](ENG-04-pluggable-backend-adapters-apple-and-cuda.md), [ENG-04b](ENG-04b-qwen35-hybrid-graph-and-sliced-lm-head.md), [FV-02](FV-02-static-arena-verify-plan-zero-alloc-and-ffi-kani.md), and [PERF-R2-02](PERF-R2-02-engine-configuration-performance-matrix.md)
- Draft skill [`verify-engine-formal`](../../../agents/unpolar-inference/.agents/skills/verify-engine-formal/SKILL.md)
- `FORM-01`, `FORM-02`, `TCB-01`, and `PERF-13` in the [gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Extend `FORM-02` in `github.com/bajor/unpolar-inference` ([ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)):
   - **Parametric small-`N` `Kani` (under `formal/kani/**`) + pure-slice
     `Miri`** harnesses over `.uvocab` v1 ([`uvocab-v1-format.md`](../../specs/uvocab-v1-format.md)):
     **split `UvocabView::parse_layout`** (Kani bounded `<= 512 B` buffer:
     256-byte header, `normalizer_id`/flags, section `(offset, len)` bounds
     `<= file_len`, `8 B`/`4 B` alignment on `aarch64`, non-vacuity guard
     `MIN_VOCAB` + `kani::cover!(res.is_ok())` so Kani cannot vacuously pass on
     an unreachable `Ok` path, and open-addressed `piece_hash_table`
     termination `occupied < capacity = 2^k` proved symbolically at
     `capacity <= 8` with inductive step) **from `verify_canonical_sha256` and
     `body_crc32`** (covered by unit tests and `cargo-fuzz` to avoid CBMC SAT
     explosion on SHA-256; `FV-A03`), plus `StreamingBudgetTracker` for the
     1-file Pass 0/1/2 `<= 16 MiB` compiler state machine;
   - **Committed deterministic `cargo-fuzz` + `proptest` differential fuzzer**
     exercising `.uvocab` v1 and GGUF parsers up to 250k vocabularies **and**
     differentially fuzzing `unpolar-tokenizer` against **pinned Hugging Face
     `tokenizers`** (frozen deterministic corpus + dev-only `fuzz/` crate) as
     the sole permanent differential-fuzzing oracle surviving `ENG-05`'s
     removal of `llama.cpp` (`FV-A12`; NFD Polish, ZWJ emoji, invalid UTF-8,
     nested special tokens asserting `encode_ordinary` emits zero special IDs,
     and 2,400 B worst-case inputs asserting linear time and `0 B` hot-path
     alloc), run deterministically (`-runs=0` via `cargo xtask check-formal
     --suite fuzz-replay`) on PR Stage `B` and mutated (`--runs 250000` via
     `--suite fuzz-nightly`) on Nightly and release;
   - **Final full-stack `DecisionKit` sanitizer verification (`FV-A01`,
     `FV-A02`):** run the split sanitizer CI matrix
     ([`inference-ci.example.yml`](../../specs/inference-ci.example.yml)) over
     the real `ENG-04b` Qwen3.5 runtime (`eval_item` + `cancel` + `unload` +
     `PromptFitPort` concurrency): `ubuntu-latest` separate `ASan`+`UBSan` and
     `TSan` (`-Z build-std` + `rust-src`, target-scoped
     `CFLAGS_x86_64_unknown_linux_gnu`) jobs without `global-tracking-alloc`,
     plus `macos-26` separate CPU-only `UNPOLAR_SANITIZER_BACKEND=cpu-ref
     swift test --sanitize=address` and `--sanitize=thread` steps over
     `UnpolarReference` (root `Package.swift`, zero Metal under sanitizers).
2. Add `formal/tla/EngineSessionIsolation.tla` (`FORM-01`, checked on
   `ubuntu-latest` via `cargo xtask check-formal --suite tla` with pinned
   SHA-256 `tla2tools.jar` and `/statechart`) modeling the 9 `ADR-0085` actions
   (`PrefillChunk`, `EvalChunk`, `seq_copy`, `LangSwitchReprefill` [EN↔PL
   `seq 0` re-prefill], mid-op `AbortToDirty` [`ggml_abort_callback`],
   `SupersedeTimeout`, `Reset`, `Evict`, and `Reload`) plus an explicit `Done`
   stutter step (avoiding false TLC deadlock reports at `MaxGenerations`) over
   the Rust core of `ENG-04b` with explicit TLC exploration bounds
   (`MaxItems = 2`, `MaxLangs = 2`, `MaxChunks = 2`, `MaxGenerations = 3`) and
   explicit TLA+ invariants (`FV-A10`):
   - `NoEvalOnDirtyArena` (no `EvalChunk` or `seq_copy` runs while
     `ArenaState = Dirty`);
   - `Seq0MatchesActiveItemAndLang` (`seq 0` KV/GDN state matches the active
     item ID and language before any question evaluation);
   - `MonotonicGenerationNoStaleWrite` (superseded or timed-out generations
     never write results into the current generation);
   - `CleanAfterResetOrEvict` (`Reset` always restores `ArenaState = Clean`
     and clears active item bindings — clearing all KV/GDN under `DualSlotCopy`,
     or clearing post `seq0`/`seq1` + KV `[S..n_ctx)` while preserving
     language-bound `seq_sys` + KV `[0..S)` under optional
     `SystemPrefix3Slot` (when permitted by `allow_system_prefix_slot: true`);
     `Evict` always clears every slot including `seq_sys`);
   - `SystemPrefixSlotImmutable` (when optional
     `PrefixReuseStrategy::SystemPrefix3Slot` is enabled on a profile with
     `allow_system_prefix_slot: true`, both GDN `seq_sys`
     and unified KV `[0..S)` hold only the immutable system prefix for active
     `sys_lang` and never contain post-item state; re-prefilled on EN↔PL
     `LangSwitchReprefill`; absent and hard-rejected on `ios-decision` and any
     profile with `allow_system_prefix_slot: false`);
   paired with a stateful `proptest` trace-refinement suite driving the real
   `unpolar-ffi` handle while poisoning KV+GDN arena bytes between sessions
   ([ADR-0083](../../adr/0083-withdraw-deterministic-inference.md),
   [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)).
3. Wire blocking gate **`TCB-01`** into `make check-device-perf` (`PERF-11`),
   building on [PERF-R2-02](PERF-R2-02-engine-configuration-performance-matrix.md)'s
   `cargo xtask perf-matrix compare` (`PERF-13`) `TCB-01` check and confirming
   that `macos-decision.allocator_slack_mib` was calibrated in `PERF-R2-02`
   ahead of `FV-03`'s blocking `TCB-01` (`DC-16`):
   - **pre-touch BOTH Domain A (`SteadyStateArena`) AND Domain B
     (`compute_arena_mib` via worst-case dry-run)** before `TCB-01` baseline
     measurement (or track `dirty_arena_mib` across both domains) so
     demand-paged untouched arena pages never mask TCB residuals, and verify
     Metal compute scratch accounted in `compute_arena_mib`
     (`ggml_backend_sched_get_buffer_size()`) is **not double-counted** in
     `kernel_scratch_mib` (`FV-A05`);
   - verify `certified_arena_mib`, `measured_residual_mib = engine_peak_mib -
     certified_arena_mib` (on empty-cache `bench/` runs; `product_reserve_mib`
     and `product_overhead_mib` checked separately in `verify_plan`), and
     `tcb_headroom_mib = total_tcb_mib - measured_residual_mib` against
     `POL-01`-protected `formal/hardware-tcb.yaml` (outside `contract/`) with
     explicit **`calibrated_on` mismatch policy** (`warn` on PRs and routine
     `REL-02` `main` merges when `tcb_headroom_mib >= 0`; `fail` whenever
     `tcb_headroom_mib < 0` or on product release sign-off `REL-R2-01`;
     `FV-A05`) and stale-slack warning when `tcb_headroom_mib >
     stale_slack_warn_mib` on `floor-mobile` and `floor-mac`;
   - block merge/release on `tcb_headroom_mib < 0`, `null` TCB entries on
     release, per-thread `HOT_PATH_VIOLATIONS_TLS > 0` (asserted in
     `HotPathGuard::drop` / post-`eval_item`), or backend-aware
     `native_alloc_stability` failure (`delta(10->200) <= max_jitter_kib &&
     delta(100->200) <= max_jitter_kib` evaluated separately for Darwin
     `malloc_statistics_t.size_in_use` + `vm_deallocate` and
     `ledger_phys_footprint` after `ggml_backend_synchronize` +
     `@autoreleasepool` drain over 200 iterations of one fixed worst-case
     prompt, `FV-A04`,
     [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md));
   - publish the Static Arena vs TCB residual split in `unpolar-performance`
     reports (`PERF-12`, `pamiec.html` / `raporty.html`).
4. Generate and qualify `.agents/skills/verify-engine-formal/SKILL.md` using
   `create-formal-verification-skill` (from the draft, covering
   `crates/unpolar-core/src/**`, `crates/unpolar-admission/src/**`,
   `crates/unpolar-arena/src/**`, `crates/unpolar-tokenizer/src/**`,
   `crates/unpolar-ggml-spi/src/**`, `crates/backend-ggml-cpu/src/**`,
   `crates/backend-ggml-metal/src/**`, `crates/unpolar-ggml-runtime/src/**`,
   `crates/ggml-sys/**`, `crates/unpolar-ffi/src/**`, `formal/kani/**`,
   `formal/tla/**`, and `formal/hardware-tcb.yaml`), recording exact covered
   files as a **per-module rebase-invariant `module_tree_sha256` map**
   (`{ core, admission, arena, tokenizer, ggml_spi, backend_cpu, backend_metal,
   ggml_runtime, ggml_sys, ffi, kani, tla, hardware_tcb }`) paired with the
   crate dependency matrix (so local formal runs only re-verify proofs affected
   by modified modules — e.g. editing `unpolar-tokenizer` never invalidates
   `unpolar-arena` or `formal/tla/EngineSessionIsolation.tla` — while PR CI
   continues running the full correctness-first suite), and wire per-module
   `module_tree_sha256` drift detection + `MOD-01` verification into
   `verify_inference_contract.py`.

## Verification and acceptance

- Follow the [FV-01](FV-01-formal-verification-adr-tcb-schema-and-skills.md)
  local limits. Run `cargo xtask check-formal --suite fuzz-replay` and
  `cargo xtask check-formal --suite tla` on the candidate commit. During
  idle periods run the `fuzz-nightly` suite with the mutation budget above.
  Preserve minimized failures in the deterministic corpus and replay them
  after the fix. Keep full-stack Apple checks and hosted nightly jobs intact.
- `cargo xtask check-formal` (parametric small-`N` Kani with `30 min` timeout
  on `parse_layout` with `MIN_VOCAB` + `kani::cover!(res.is_ok())` without
  SHA-256 CBMC blow-up, Miri including `unpolar-arena`, split sanitizer jobs
  over the real `ENG-04b` `DecisionKit` + `ggml` boundary, `ubuntu-latest` TLC
  on `EngineSessionIsolation.tla` with `Done` stutter, and `cargo-fuzz` +
  pinned Hugging Face `tokenizers` differential corpus), `MOD-01` (`cargo xtask
  check-modularity`), and `TCB-01` (pre-touched Domain A + Domain B arenas,
  non-double-counted Metal scratch, `calibrated_on` mismatch policy, calibrated
  `macos-decision.allocator_slack_mib`, backend-aware split `malloc_zones` and
  `phys_footprint` `delta(10->200)` / `delta(100->200)` `<= max_jitter_kib`,
  `@autoreleasepool` on Metal) on `floor-mobile` and `floor-mac` all pass with
  zero errors.
- Seeded breaks each fail deterministically:
  - removing `occupied < capacity` in `.uvocab` v1 fails `FORM-02`;
  - removing state clear on `cancel` violates `NoEvalOnDirtyArena` /
    `CleanAfterResetOrEvict` with a `/statechart` counterexample in
    `EngineSessionIsolation.tla`;
  - lowering `total_tcb_mib` below measured residual (or mismatching
    `calibrated_on` on `REL-R2-01`) fails blocking `TCB-01`;
  - editing a covered Rust or `ggml-sys` file without updating its entry in
    `module_tree_sha256` flags drift for only the affected module and its
    dependents (while rebasing an unchanged covered tree passes cleanly, and
    editing `unpolar-tokenizer` leaves `unpolar-arena` / `EngineSessionIsolation.tla`
    hashes valid locally).
