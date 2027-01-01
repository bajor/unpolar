---
type: Issue
id: "ENG-CLI-01"
trail: ENG
repository: github.com/bajor/unpolar-inference
depends_on: ["ENG-02", "ENG-02a", "FV-02", "ENG-04"]
owner_gate: false
status: Deferred
release: R2
---
# ENG-CLI-01. Dev CLI (`unpolar-dev`): toolchain `doctor`, synthetic `gen-fixture`, zero-weight `inspect-gguf`, and Static Arena `plan-arena`

**[design choice, 2026-12-31 UTC]** Adds a strictly dev-only Rust binary crate
`crates/unpolar-dev-cli` (`unpolar-dev`) in `github.com/bajor/unpolar-inference`
to accelerate daily R2 engine development and agent debugging on both
`linux-opt-host` (`x86_64-unknown-linux-gnu`) and `floor-mac`
(`aarch64-apple-darwin`) without waiting on SwiftPM/XCFramework rebuilds or
physical device locks. Every subcommand calls the real workspace crates
directly (zero duplicated parsing or validation logic), supports `--json`
alongside `<= 80`-column terminal tables, and is strictly excluded from
production crates and shipped XCFrameworks (`MOD-01`, `BUILD-01`).

## Read first

- [ADR-0074](../../adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md),
  [ADR-0080](../../adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md),
  [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md), and
  [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)
- [Declarative build config example](../../specs/engine-build-config.example.yaml) (`modularity_policy.dev_only_binaries`)
- [Qwen3.5 GGUF contract](../../specs/qwen35-gguf-contract.yaml) and
  [Hardware TCB example](../../specs/hardware-tcb.example.yaml)
- [ENG-02](ENG-02-rust-core-and-declarative-build-configurator.md),
  [ENG-02a](ENG-02a-rust-type-level-design-and-typestates.md),
  [FV-02](FV-02-static-arena-verify-plan-zero-alloc-and-ffi-kani.md), and
  [ENG-04](ENG-04-pluggable-backend-adapters-apple-and-cuda.md) (which delivers
  the strict GGUF v3 header + tensor-index validation API in `unpolar-admission`)
- Draft skill [`verify-engine-dev`](../../../agents/unpolar-inference/.agents/skills/verify-engine-dev/SKILL.md)
  and [Section 21, Skills](../../21-skills.md) (`create-verification-skill`)

## Deliver

1. **Dev-only binary crate scaffold (`crates/unpolar-dev-cli`, binary `unpolar-dev`):**
   - Register `unpolar-dev-cli` under `modularity_policy.dev_only_binaries` in
     `engine-build-config.yaml` and enforce via `cargo xtask check-modularity`
     (`MOD-01`) that **zero** production crate (`unpolar-core`,
     `unpolar-admission`, `unpolar-arena`, `unpolar-tokenizer`,
     `unpolar-ggml-spi`, `backend-ggml-*`, `unpolar-ggml-runtime`,
     `unpolar-ffi`) depends on `unpolar-dev-cli` or external `tokenizers` in
     `[dependencies]`, `[dev-dependencies]`, or `[build-dependencies]`
     (preserving standalone dev-only `fuzz/` and `unpolar-dev-cli`
     `feature_hf_oracle`), and via `BUILD-01` (`cargo xtask verify-artifact`
     across `ios-decision`, `macos-decision`, and `macos-cpu-ref`) that zero
     `unpolar_dev_cli` / `tokenizers` packages or symbols enter
     `UnpolarEngine.xcframework` or `UnpolarReference.xcframework`.
   - Keep `crates/unpolar-dev-cli` lean (depending solely on `[unpolar-core,
     unpolar-admission, unpolar-arena]` in `ENG-CLI-01` with zero `ggml-sys` /
     CMake compile cost; `ENG-CLI-02` adds `feature_tokenizer`/`feature_hf_oracle`
     and `ENG-CLI-03` adds `feature_runtime`/`feature_metal`/`feature_debug_tap`/
     `feature_dev_telemetry` as machine-readable edges in
     `engine-build-config.yaml`; minimal CLI argument parsing, zero
     `tokio`/`rayon`, honoring workspace lints and `LIC-01` `cargo-deny`), with
     consistent global `--json` output and deterministic non-zero exit codes on
     validation/contract failure.
   - Pin the non-TCB CPU reference/dev `ProfileCap` entries in
     `engine-build-config.yaml` per
     [`engine-build-config.example.yaml`](../../specs/engine-build-config.example.yaml):
     add `profiles.macos-cpu-ref.dev_profile_cap` (`artifact_cap_mib: 1024`,
     `plan_total_cap_mib: 2048`, `allow_system_prefix_slot: false`) and the
     dev-only `profiles.linux-cpu-dev` entry (with the same `dev_profile_cap`,
     `dev_only_screening: true`, never shipped as a release artifact), so
     `inspect-gguf` and `plan-arena` on `macos-cpu-ref` / `linux-cpu-dev`
     consume an explicit profile cap from `ENG-CLI-01` onward rather than
     borrowing `macos-decision` Metal limits.
   - Share the reusable `TrackingSystemAlloc` + `HotPathGuard` (`HotPathHook`
     implementation) type in `crates/unpolar-arena` behind opt-in feature
     `tracking-alloc` (keeping `unpolar-arena` default `#![no_std]` untouched;
     `unpolar-ffi`, `bench`, and `unpolar-dev-cli` each register
     `#[global_allocator]` only in their own top-level boundary per
     `toolchain.global_tracking_alloc_rule`). Wire the opt-in
     `strict-alloc-audit` feature on `unpolar-dev-cli` together with a shared
     `CliHotPathHook` helper so hot-path subcommands (`tokenize` around
     `encode_into` in `ENG-CLI-02`, and `eval` via `EngineSession::with_session`
     in `ENG-CLI-03`) actively enter `HotPathGuard`, check the per-call
     `HOT_PATH_VIOLATIONS_TLS` delta `== 0`, and fail closed if
     `--strict-alloc-audit` is passed without active tracking.
2. **`unpolar-dev doctor` (local R2 engine environment readiness check):**
   - Checks pinned `rust-toolchain.toml` MSRV/components (`miri`, `rust-src`),
     installed target triples (`x86_64-unknown-linux-gnu` on Linux;
     `aarch64-apple-ios`, `aarch64-apple-ios-sim`, `aarch64-apple-darwin` on
     macOS), helper tools (`cbindgen`, `cargo-deny`, `cargo-machete`,
     `sccache`, `kani`, `cargo-fuzz`, `java` + pinned `tla2tools.jar` SHA-256),
     and `ggml` upstream pin/patch SHA-256 status.
   - Emits per-tool `ok | warn | missing` status and exact install remediation
     commands in both human table and `--json` formats.
3. **`unpolar-dev gen-fixture` (deterministic synthetic GGUF v3 fixture generator, `HYG-01`):**
   - Generates tiny, contract-compliant synthetic GGUF v3 Qwen3.5 hybrid models
     (`--kind qwen35-tiny-gguf`, configurable `--seed`, `--layers`,
     `--full-attention-interval`, `--vocab-size`, `--quant q8_0|q5_k_m|q4_k_m`
     [default `q8_0`, matching `file_quant_recipes` in
     [`qwen35-gguf-contract.yaml`](../../specs/qwen35-gguf-contract.yaml):
     `Q8_0` admitted on `ios-decision`/`macos-decision`/`macos-cpu-ref`, while
     `Q5_K_M` and `Q4_K_M` are admitted on `ios-decision`/`macos-cpu-ref` only
     and rejected on `macos-decision`; norms/biases/SSM decay stay `F32`],
     `--tied-lm-head true|false`) using the exact constants of `unpolar-core`
     and `unpolar-admission` — keeping real model weights out of git (`HYG-01`).
     (`.uvocab` v1 fixture generation and `.uvocab` mutations are added in
     [ENG-CLI-02](ENG-CLI-02-dev-cli-uvocab-tokenizer-tracer-and-prompt-fit.md)
     once `unpolar-tokenizer` lands.)
   - Supports deterministic GGUF `--mutation <preset>` flags for seeded-negative
     tests, `Miri`/`ASan`/`TSan`, `cargo-fuzz` seed corpora, and `CLASS-01
     --mode ci-synthetic`: `none`, `moe-experts` (`ADR-0082`), `bad-rope-dims`,
     `missing-tensor`, `non-divisible-block`, `bad-ssm-a-dtype`,
     `bad-attention-interval`, and `truncated-header`.
4. **`unpolar-dev inspect-gguf <model.gguf>` (zero-weight GGUF v3 structural & profile-recipe inspector):**
   - **Default mode (structural header + tensor-index inspection only, `0`
     weight allocation, `< 50 ms` on Mac or Linux):** parses GGUF v3 header and
     tensor index via `ENG-04`'s `unpolar-admission` parser, prints architecture
     metadata (`block_count`, `full_attention_interval`, derived GDN vs GQA
     layer split, `rope.dimension_sections`, `FileQuantRecipe`, per-tensor
     `QuantFormat` histogram, `checked_tensor_bytes`, tied vs untied `lm_head`,
     dense-only `ADR-0082` check, artifact size), and reports
     `structural_verdict` naming the offending metadata key or tensor layout
     violation (explicitly distinguished from full `AdmittedModel`, because
     header/index inspection alone does not verify file/vocab SHA-256 digests,
     provenance, or runtime envelope).
   - **Profile-recipe mode (`--profile <ios-decision|macos-decision|macos-cpu-ref|linux-cpu-dev>`):**
     runs structural inspection PLUS profile `file_quant_recipes` and
     artifact-cap eligibility checks (reading `contract/profiles.yaml` for
     `ios-decision`/`macos-decision` and `engine-build-config.yaml`
     `dev_profile_cap` for `macos-cpu-ref`/`linux-cpu-dev`; admitting `Q8_0`
     on all four profiles, admitting `Q5_K_M`/`Q4_K_M` on
     `ios-decision`/`macos-cpu-ref`/`linux-cpu-dev`, and rejecting
     `Q5_K_M`/`Q4_K_M` on `macos-decision`), reporting
     `profile_structural_verdict` (still explicitly distinct from full
     `AdmittedModel`; full `AdmittedModel` bundle verification with
     `--manifest <manifest.json> --uvocab <model.uvocab> --verify-digests` is
     added and qualified in [ENG-CLI-02](ENG-CLI-02-dev-cli-uvocab-tokenizer-tracer-and-prompt-fit.md)
     once `.uvocab` v1 generation lands).
5. **`unpolar-dev plan-arena <model.gguf> --profile <ios-decision|macos-decision|macos-cpu-ref|linux-cpu-dev>` (instant Static Arena & TCB what-if estimator):**
   - Preserves the `ENG-02a` witness invariant (`verify_profile_policy` /
     `VerifiedPlan` requires BOTH a real `AdmittedModel` AND measured Domain B
     `ggml_backend_sched_reserve_size` per `FV-02`): in `ENG-CLI-01` (pure base
     with zero `ggml`/runtime dependency), `plan-arena` runs strictly in
     **`mode: "unverified_estimate"`**, invoking
     `unpolar_core::plan_validator::verify_arena_layout` and the shared pure
     integer `Bytes(u64)` sizing/cap/TCB arithmetic against
     `contract/profiles.yaml` and `formal/hardware-tcb.yaml` without
     fabricating an `AdmittedModel` or `VerifiedPlan`. (`mode: "verified_plan"`
     paired with live `sched_reserve_size` and full `AdmittedModel` verification
     is added in [ENG-CLI-03](ENG-CLI-03-dev-cli-graph-inspector-eval-profiler-and-debug-tap-diff.md).)
   - Supports what-if flags matching R2/R3 optimization levers:
     `--kv-dtype f32|f16|q8_0`, `--prefix-strategy dual-slot|system-prefix-3slot`,
     `--graph-slots <K>`, `--n-ctx <N>`, `--n-ubatch <U>`,
     `--compute-scratch-bytes <B>` (optional dry-run override before `ENG-04b`
     wires live `sched_reserve_size`), and `--diff <plan-a.json> <plan-b.json>`.
   - Prints Domain A Steady State (1-slot KV, N-slot GDN, option logits,
     `slab_align` vs `tensor_align` padding bytes), Domain B Compute Scratch
     (`sched_reserve` + `K * graph_context_meta`), TCB axioms sum (for
     `ios-decision`/`macos-decision` from `formal/hardware-tcb.yaml`; reported
     explicitly as `tcb_axioms_bytes: null` with `tcb_mode:
     "dev_reference_uncalibrated"` on non-TCB profiles `macos-cpu-ref` and
     `linux-cpu-dev`, which check against `dev_profile_cap` without borrowing
     Metal TCB), product reserve/overhead, a distinct **`EstimateVerdict`** (`EstimatedFit` |
     `EstimatedOverProfileCap` | `EstimatedOverRealLoadGate` at `>= 115.00 MiB`
     | `EstimatedSystemPrefixSlotNotAllowed` on `ios-decision` |
     `EstimatedNearRealLoadGate` — explicitly reserving `PlanAdmission` /
     `VerifiedPlan` for `ENG-CLI-03`'s live, fully admitted path), and an
     `<= 80`-column stacked ASCII budget bar plus `--json` output.
6. **Generate and qualify `.agents/skills/verify-engine-dev/SKILL.md` (`create-verification-skill`):**
   - Use vendored `create-verification-skill` (from the draft at
     [`agents/unpolar-inference/.agents/skills/verify-engine-dev/SKILL.md`](../../../agents/unpolar-inference/.agents/skills/verify-engine-dev/SKILL.md))
     to create and qualify `.agents/skills/verify-engine-dev/` in
     `github.com/bajor/unpolar-inference` covering `doctor`, `gen-fixture`,
     `inspect-gguf`, `plan-arena`, and `MOD-01`/`BUILD-01` isolation, with
     recorded `--json` proof under `/tmp/verify-engine-dev-proof/` and
     seeded-break confirmation so coding agents follow one verified procedure
     instead of ad-hoc flags (marking `ENG-CLI-02`/`ENG-CLI-03` subcommands
     as pending until those cards land).

## Verification and acceptance

- `cargo xtask check-modularity` (`MOD-01`) passes and rejects a seeded
  production crate depending on `unpolar-dev-cli` (normal, dev, or build dep)
  or external `tokenizers`; `BUILD-01` (`cargo xtask verify-artifact` across
  `ios-decision`, `macos-decision`, and `macos-cpu-ref`) confirms zero
  `unpolar_dev_cli` / `tokenizers` packages or symbols in
  `UnpolarEngine.xcframework` and `UnpolarReference.xcframework` (and fails
  closed on a seeded dev-crate leak).
- On both `linux-opt-host` (`x86_64-unknown-linux-gnu`) and `floor-mac`,
  `unpolar-dev gen-fixture --kind qwen35-tiny-gguf --quant q8_0` produces
  deterministic byte-identical synthetic GGUF v3 fixtures for the same `--seed`,
  `unpolar-dev inspect-gguf` passes structural checks on valid `q8_0` fixtures,
  `inspect-gguf --profile macos-decision` rejects BOTH `q4_k_m` and `q5_k_m`
  (while admitting them on `--profile ios-decision` and `--profile
  macos-cpu-ref`), rejects each seeded GGUF `--mutation` preset (`moe-experts`,
  `bad-rope-dims`, `missing-tensor`, `non-divisible-block`, `bad-ssm-a-dtype`,
  `bad-attention-interval`, `truncated-header`) with the expected error code,
  and `unpolar-dev plan-arena` reports `mode: "unverified_estimate"` layout
  and budget verdicts (including rejecting `--prefix-strategy
  system-prefix-3slot` on `ios-decision` and reporting exact headroom vs
  `115.00 MiB` / `124.00 MiB` / `730.00 MiB`).
- Unit tests in `crates/unpolar-arena` (`--features tracking-alloc`) verify the
  shared `TrackingSystemAlloc` / `HotPathGuard` type; end-to-end CLI
  `--strict-alloc-audit` verification runs on `tokenize` in `ENG-CLI-02` and
  `eval` in `ENG-CLI-03`.
- `unpolar-dev doctor --json` reports clean structured environment status with
  zero hardcoded machine paths or credentials, `cargo deny check` (`LIC-01`)
  passes, and `.agents/skills/verify-engine-dev/SKILL.md` generated via
  `create-verification-skill` passes its clean + seeded-break qualification run.

## Stop conditions

Do not start before `ENG-02`, `ENG-02a`, `FV-02`, and `ENG-04` are `Done`. Never duplicate
GGUF/arena validation math inside `unpolar-dev-cli` (always call
`unpolar-core` / `unpolar-admission` / `unpolar-arena`), never bypass
`AdmittedModel` to construct a `VerifiedPlan`, never link
`unpolar-dev-cli` into shipped artifacts, and never commit real model weights
(`HYG-01`).
