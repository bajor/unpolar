---
type: Issue
id: "ENG-05"
trail: ENG
repository: github.com/bajor/unpolar-inference
depends_on: ["ENG-04b", "ENG-04c", "CLASS-R2-01", "ENG-06", "PERF-R2-02", "FV-03", "DEAD-R2-01", "ARCH-SYNC-R2-01"]
owner_gate: true
status: Deferred
release: R2
---
# ENG-05. Replace llama.cpp with the project's own Rust engine on existing kernels

**[user requirement, 2026-12-18 UTC]** In R2 the project's own Rust engine
replaces llama.cpp, and the project writes no kernel
([ADR-0075](../../adr/0075-r2-rust-engine.md)). This
card freezes llama.cpp's readouts, qualifies the Rust core of `ENG-04b` on both
floor devices, then removes llama.cpp's model layer and `BasalRuntime` in
one change. R2 is not released before this card merges.

## Read first

- [ADR-0075](../../adr/0075-r2-rust-engine.md),
  [ADR-0074](../../adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md), and
  [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)
- [ENG-04](ENG-04-pluggable-backend-adapters-apple-and-cuda.md),
  [ENG-04b](ENG-04b-qwen35-hybrid-graph-and-sliced-lm-head.md), and
  [ENG-04c](ENG-04c-debug-tap-layer-by-layer-parity-verification.md), which
  build the GGUF loader, backend adapters, Qwen3.5 forward graphs, and
  layer-by-layer `DebugTap` switchover parity references
- [ENG-05b](ENG-05b-unpolar-rust-engine-cutover-and-uvocab.md), which cuts over
  `github.com/bajor/unpolar` onto this MAJOR `DecisionKit` release
- [ENG-06](ENG-06-r2-release-holds-no-llama-cpp.md), whose REL-01 fixture
  keeps R2 from shipping before this card
- [Perf matrix record schema](../../specs/perf-matrix-record.schema.json) and
  [Section 34.6](../../34-inference-optimization.md#346-gate-g1-patch-llamacpp-or-write-an-engine),
  Gate G1, decided for this engine
- [PERF-R2-02](PERF-R2-02-engine-configuration-performance-matrix.md),
  which measures every engine configuration of the device pool (PERF-13)
- [FV-03](FV-03-uvocab-kani-fuzz-dti-tla-tcb01-and-engine-skill.md) and
  [ADR-0080](../../adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md),
  which deliver Static Arena `verify_plan`, `FORM-01`, `FORM-02`, and blocking
  `TCB-01`
- [CLASS-R2-01](CLASS-R2-01-formal-engine-classification-parity-skill-and-gate.md)
  and [ADR-0096](../../adr/0096-r2-r3-formal-engine-classification-parity-verification.md),
  which deliver blocking `CLASS-01` and `verify-engine-classification` proving
  same-model EN+PL classification parity before `llama.cpp` is removed
- MODEL-05, CLASS-01, PERF-08, TOK-01, REL-01, REL-02, BUILD-01, PERF-13, FORM-01,
  FORM-02, and TCB-01 in the [gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Verify the pre-frozen references before anything is removed ([ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md), [ADR-0096](../../adr/0096-r2-r3-formal-engine-classification-parity-verification.md)):
   confirm [CLASS-R2-01](CLASS-R2-01-formal-engine-classification-parity-skill-and-gate.md)'s
   `POL-01`-protected `perf/parity-ref-b12110-{floor-mobile,floor-mac,linux-x86_64}.jsonl`
   (pinned by `frozen_reference_sha256` in `formal/engine-classification-parity.yaml`,
   kept outside `contract/` so reference refreshes do not force a `MODEL-08`
   MAJOR bump) in `github.com/bajor/unpolar-inference` contain BOTH calibrated
   probabilities AND **pre-temperature option logits** (plus last-position
   top-16 logits / cosine similarity, exact post-NFC `token_ids`, and
   per-language ground-truth baseline metrics) of `llama.cpp b12110` across:
   `DEC-01` golden vectors, `n_ubatch`/`n_batch` chunk boundaries
   (`63/64/65/511/512/513` tokens), multi-question (`1/3/9`) + EN↔PL
   `LangSwitchReprefill` `seq_copy` vs full-decode,
   `bench/fixtures/picot-golden-pl-en.jsonl`, and
   `bench/fixtures/class-probes-pl-en.jsonl`, alongside
   [ENG-04c](ENG-04c-debug-tap-layer-by-layer-parity-verification.md)'s
   `perf/debug-tap-ref-b12110-{floor-mobile,floor-mac}.jsonl` layer-by-layer
   tensor references (including `CLASS-R2-01`'s probe snapshots), preventing
   softmax saturation from hiding logit bugs.
   At the same time, freeze `basal/prompt.py` golden renderings (expected
   prompt string, exact post-NFC `token_ids`, `state_end`, and option
   `code_ids`, keyed by `(decision_contract, canonical_vocab_sha256,
   render_config_sha256)` as defined in
   [`uvocab-v1-format.md` §3.1](../../specs/uvocab-v1-format.md#31-render_config_sha256-framing-dec-01--tool-01-golden-fixture-key)
   so every distinct bundled vocab+render-config tuple — e.g., macOS
   `basal-omni-pico` and late-R1 `071d`/`071g` vocab-trimmed `pico-t` — and
   any fine-tuned, fused, or quantized derivative sharing that vocab and render
   config matches automatically; synthetic Apache-2.0 fixtures only — never
   basal-1.5/Bielik token IDs) into `contract/basal-format2/` so R2+ `DEC-01`
   verifies `unpolar-core`'s `BasalFormat2` adapter with zero live `basal`
   Python dependency
   ([ADR-0090](../../adr/0090-decouple-from-basal-from-r2-onward.md)).
2. Qualify `ios-decision` on `floor-mobile` and `macos-decision` on
   `floor-mac` with `ENG-04b`'s graphs via two-process `decisions check-parity`
   against `perf/parity-ref-b12110-{floor-mobile,floor-mac}.jsonl`:
   - binding **centered option-logit parity**
     `|(z_i - mean(z))_rust - (z_i - mean(z))_ref| <= 1e-2` (reporting
     same-device/same-kernel and cross-backend parity separately, plus top-16
     last-position logit cosine similarity), `MODEL-05` calibrated prob diff
     `<= 0.01`, `071b` corpus Flip Rate `<= 0.5%` (target `0%`) and `Delta ECE
     <= 0.005`;
   - `CLASS-01` (`cargo xtask verify-classification --mode full-models` via
     `verify-engine-classification` on both `floor-mac` and `floor-mobile`),
     proving end-to-end functional sanity, exact post-NFC `.uvocab` v1
     tokenization, per-model (`basal-omni-pico`, `pico-t`) and per-language
     (`overall`, `en`, `pl`) `0` flips outside the `0.01` threshold band
     (`<= 0.5%` raw same-device), ground-truth non-inferiority (`0` additional
     outside-band errors, `Delta Accuracy >= -0.01`, `Delta F1 >= -0.01`,
     `Delta Brier <= +0.005`, `Delta ECE <= 0.005`), 1/3/9-question `seq_copy`
     parity, and sequential order-invariance against frozen `b12110` references;
   - `PERF-01`, `PERF-08` (including `MTL0` GPU-execution proof and
     `wired_memory_delta_mib` on Mac), `PERF-11`, `TOK-02`, `BUILD-01`,
     `MOD-01` (`cargo xtask check-modularity`), `FORM-01`, `FORM-02`
     (including `ASan`/`UBSan`/`TSan`), blocking `TCB-01`
     (`measured_residual_mib <= total_tcb_mib`, `0 B` Rust heap alloc in
     `strict-alloc-audit`, backend-aware `malloc_statistics_t.size_in_use` and
     `ledger_phys_footprint` bounded-delta `delta(10->200) <= max_jitter_kib
     && delta(100->200) <= max_jitter_kib` check on one fixed worst-case
     prompt);
   - **mandatory re-run of `078p` real-load Safari tab pressure (`12–15` tabs,
     `< 115 MiB`, `0` Jetsam kills, bounded `ru_majflt`)**, verifying
     `allocator_slack_mib` in `formal/hardware-tcb.yaml` is tightened to the
     real measured value + at most `2.00 MiB` margin on both `ios-decision` and
     `macos-decision` ([ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md));
   - **`PERF-13` milestone anchor (`perf-matrix-record.schema.json`):**
     `PERF-R2-02` already recorded initial pre-cutover Rust baselines under
     `perf/perf-matrix-baselines/` and calibrated
     `macos-decision.allocator_slack_mib` in `formal/hardware-tcb.yaml`;
     `ENG-05` runs `PERF-13` over every active R2 configuration after
     `llama.cpp` removal (recording M1 to M3 against B0) and sets the
     post-removal milestone `dual_baseline.cumulative_anchor` on the Rust
     engine ([`perf-matrix-record.schema.json`](../../specs/perf-matrix-record.schema.json)).
     This card builds the Rust core's `PERF-08` settings check that section
     20.3 states from `ENG-05`
     ([section 34.2](../../34-inference-optimization.md#342-metrics)).
3. After the owner approves the qualification record, one change removes
   llama.cpp's model layer, `BasalRuntime`, their XCFrameworks
   (`LlamaRuntime`, `LlamaReference`) and any choice of engine:
   - Ship **both** `UnpolarEngine.xcframework` (wrapped by canonical Swift
     module `UnpolarEngine`) **and** Metal-free `UnpolarReference.xcframework`
     (`macos-cpu-ref` for `decisions-reference`) under the `REL-02` artifact
     tag scheme `unpolar-engine-<sha>-<flags-hash>[-rN]`.
   - Preserve `PrivacyInfo.xcprivacy` (declaring `C617.1` file timestamps and
     `35F9.1` system boot time) inside **every slice** of
     `UnpolarEngine.xcframework` and in `DecisionKit` package resources when
     removing `LlamaRuntime`.
   - Upgrade `contract/release.schema.json` to v2 (`runtime: "unpolar-rust"`,
     `uvocab_path`, `uvocab_sha256`, `tokenizer_canonical_sha256`), publish
     pre-compiled, SHA-256-verified `.uvocab` v1 files directly in
     `unpolar-inference` model release archives (so `unpolar`'s `fetch-artifact`
     never hits a chicken-and-egg `decisions` build), update
     `REQUIRED_APPROVED_INPUTS` in `tools/lib/policy_and_release.py`
     (`llama-cpp` -> `ggml`), and bump `contract/VERSION` MAJOR (`MODEL-08`,
     `REL-02`) because removing `BasalRuntime` and upgrading `release.schema.json`
     are breaking contract changes consumed by
     [ENG-05b](ENG-05b-unpolar-rust-engine-cutover-and-uvocab.md) in
     `github.com/bajor/unpolar`, turning on the `MODEL-05`, `PERF-08`, and
     `TOK-01` mechanisms that section 20.3 states from `ENG-05`. `ENG-06`'s
     seeded `REL-01` fixture passes for this `DecisionKit` release; the live R2
     closure passes `REL-01` once `ENG-05b` pins it in `unpolar`. `DecisionKit`
     is then the Swift 6 facade (`UnpolarEngine` + `~Copyable` + `actor` +
     non-actor `CancelFlag`) over the Rust core alone.
4. `BUILD-01` enforces `forbidden_links: [LlamaRuntime, libllama]`,
   `forbidden_symbols: [llama_model_, llama_init_, llama_decode, llama_vocab_]`
   (canonical unprefixed C names normalized across Mach-O leading `_`, never
   colliding with Rust `LlamaBpe`), and `toolchain.forbidden_release_features:
   [debug-tap, dev-telemetry]` (zero Rust `debug_tap`, `dev_telemetry`, or
   `MachClockTelemetry`/`ClockTelemetry` symbols and zero Rust undefined
   references to `ggml_backend_sched_set_eval_callback` in shipped release
   binaries, guaranteeing zero user-facing telemetry) on both
   `UnpolarEngine.xcframework` and `UnpolarReference.xcframework`.
5. Update `github.com/bajor/unpolar-performance` (`src/postep.html`) with the
   combined R1->R2 performance trend chart and the `ENG-05` engine-switch
   marker once the post-removal `PERF-13` record lands.

## Verification and acceptance

- Both profiles pass `decisions check-parity` and `CLASS-01` (`cargo xtask
  verify-classification --mode full-models`) against frozen
  `perf/parity-ref-b12110-{floor-mobile,floor-mac}.jsonl` (centered
  option-logit `|(z_i - mean(z))_rust - (z_i - mean(z))_ref| <= 1e-2`
  same-device/same-kernel with cross-backend delta and top-16 cosine similarity
  reported), `DEC-01` against the newly frozen `contract/basal-format2/`
  expected renderings (keyed by `(decision_contract, canonical_vocab_sha256,
  render_config_sha256)` per
  [`uvocab-v1-format.md` §3.1](../../specs/uvocab-v1-format.md#31-render_config_sha256-framing-dec-01--tool-01-golden-fixture-key),
  `ADR-0090`), `MODEL-05`
  (`<= 0.01` calibrated probabilities), `071b` corpus
  `Flip Rate <= 0.5%` and `Delta ECE <= 0.005`, `PERF-01`, `PERF-08`, `PERF-11`,
  `MOD-01` (`cargo xtask check-modularity`), `078p` real-load Safari tab
  pressure, and `TCB-01` before the removal, and every measured configuration of
  the matrix has its post-removal `PERF-13` record establishing
  `dual_baseline.cumulative_anchor`.
- After the removal, `UnpolarEngine.xcframework` and
  `UnpolarReference.xcframework` publish under
  `unpolar-engine-<sha>-<flags-hash>[-rN]` with `PrivacyInfo.xcprivacy`
  (`C617.1`, `35F9.1`) intact, `BUILD-01` finds no `LlamaRuntime`/`libllama`
  link and no `llama_model_`/`llama_init_`/`llama_decode`/`llama_vocab_` symbol
  in any R2 artifact, `ENG-06`'s seeded `REL-01` fixture passes for this
  `DecisionKit` release, `unpolar-performance/src/postep.html` displays the
  R1->R2 trend with the `ENG-05` switch marker, and no source file names
  `BasalRuntime`.
- A seeded build that links llama.cpp's model layer fails BUILD-01, and a
  seeded R2 closure holding `LlamaRuntime` fails REL-01.
- If either profile fails qualification, nothing is removed and the card
  is blocked; R2 is not released, and the R1 runtime stays until both pass.
