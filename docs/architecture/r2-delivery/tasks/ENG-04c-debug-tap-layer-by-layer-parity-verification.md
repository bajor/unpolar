---
type: Issue
id: "ENG-04c"
trail: ENG
repository: github.com/bajor/unpolar-inference
depends_on: ["ENG-04b"]
owner_gate: false
status: Deferred
release: R2
---
# ENG-04c. Layer-by-layer `DebugTap` tensor parity verification before R2 engine switchover

**[user requirement, 2026-12-26 UTC, [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)]**
Runs layer-by-layer `DebugTap` tensor parity verification (`#[cfg(feature =
"debug-tap")]` via upstream `ggml_backend_sched_set_eval_callback`) comparing
the Rust Qwen3.5 runtime of [ENG-04b](ENG-04b-qwen35-hybrid-graph-and-sliced-lm-head.md)
against the pinned `llama.cpp b12110` reference across every hybrid layer (all
18 Gated DeltaNet layers, all 6 GQA Attention layers, `token_embd`,
`output_norm`, and sliced vs full `lm_head`) in two disjoint processes before
[ENG-05](ENG-05-replace-llama-cpp-with-the-rust-engine.md) removes `llama.cpp`.

## Read first

- [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)
- [Qwen3.5 GGUF contract](../../specs/qwen35-gguf-contract.yaml) (`debug_tap` section)
- [Declarative build config example](../../specs/engine-build-config.example.yaml) (`forbidden_release_features: [debug-tap, dev-telemetry]`)
- [ENG-04b](ENG-04b-qwen35-hybrid-graph-and-sliced-lm-head.md) and [ENG-05](ENG-05-replace-llama-cpp-with-the-rust-engine.md)

## Deliver

1. Wire the two-process `decisions debug-tap-compare` harness in
   `github.com/bajor/unpolar-inference` (preserving strict Mach-O target
   disjointness between `LlamaRuntime` / `llama.cpp b12110` and `UnpolarEngine`
   / `UnpolarReference`):
   - **Reference process (`llama.cpp b12110`):** runs with an `eval_callback`
     dumper emitting per-layer tensor summaries (`max_abs_diff` baseline stats,
     L2 norm, and raw F32 slices/checksums for key tap points) on identical
     post-NFC `token_ids`.
   - **Candidate process (Rust `unpolar-ggml-runtime` built with `--features
     debug-tap`, explicitly excluded from `strict-alloc-audit`):** captures the
     exact same tap points aligned via the canonical `tap_point_mapping` table
     in [`qwen35-gguf-contract.yaml`](../../specs/qwen35-gguf-contract.yaml)
     (`inp_embd` <-> `token_embd`, `attn_norm-{i}` <-> `blk.{i}.attn_norm`,
     `linear_attn_out-{i}` <-> `blk.{i}.gdn_out`, `attn_output-{i}` <->
     `blk.{i}.gqa_out`, `ffn_out-{i}` <-> `blk.{i}.ffn_out`, `l_out-{i}` <->
     `blk.{i}.l_out`, `result_norm` <-> `output_norm`, `result_output` <->
     `lm_head_full` / `lm_head_sliced`).
2. Execute `decisions debug-tap-compare` on both R2 default models (`pico-t`
   under `macos-cpu-ref` / `ios-decision` CPU path and `basal-omni-pico` under
   `macos-cpu-ref` and `macos-decision` Metal) across representative `DEC-01`
   EN and PL prompts, `n_ubatch` chunk boundaries (`63/64/65`), multi-question
   `seq0 -> seq1` GDN copy, and EN↔PL `LangSwitchReprefill`:
   - Enforce the quantitative thresholds in
     [`qwen35-gguf-contract.yaml`](../../specs/qwen35-gguf-contract.yaml)
     (`same_device_same_kernel`: `norm_and_embed_max_abs_diff <= 1e-3`,
     `layer_out_l2_rel_err <= 5e-3`, `layer_out_min_cosine_sim >= 0.9999`,
     `centered_option_logit_max_abs_diff <= 1e-2`; `cross_backend_metal_vs_cpu`
     reported separately with `layer_out_min_cosine_sim >= 0.999` and
     `centered_option_logit_max_abs_diff <= 1e-2`), reporting per-layer metrics
     in a structured JSON report and flagging the **exact first diverging layer
     and operator** whenever any threshold is exceeded.
   - Export compact, `POL-01`-protected layer-summary reference snapshots
     (`perf/debug-tap-ref-b12110-{floor-mobile,floor-mac}.jsonl`, kept outside
     `contract/` and listed under `POL-01` in `docs/20-enforcement.md` /
     `POL-R2-01` so reference updates never trigger a `MODEL-08` MAJOR bump)
     strictly conforming to `debug_tap.snapshot_record_schema` in
     [`qwen35-gguf-contract.yaml`](../../specs/qwen35-gguf-contract.yaml)
     (`capture_partition_fields = (model_sha256, profile, backend,
     device_model, kernel_tag)`, `capture_key`, `alignment_key`,
     profile-/backend-independent `replay_input_fields` carrying
     `prompt_language`, `prefix_reuse_strategy`, `initial_cache_state`,
     `session_id`, `prompt_order_index`, post-NFC `input_token_ids`,
     `state_end`, `question_token_spans`, `option_code_ids`, `n_ubatch`,
     `n_batch`, plus `shape`, `slice_spec`, aligned raw `values_f32`,
     `l2_norm`, `min`, `max`, `nan_inf_count`), so standalone post-`ENG-05`
     `debug-tap-diff` (`ENG-CLI-03`) and `O12` graph optimizations replay
     identical inputs, prefix-cache state, and EN↔PL session transitions and
     compute exact pairwise `max_abs_diff`, `l2_rel_err`, and `cosine_sim`
     after `llama.cpp` is removed.
3. Verify `BUILD-01` release isolation: confirm that `cargo xtask check-config`
   and `cargo xtask verify-artifact` reject any release profile
   (`ios-decision`, `macos-decision`, `macos-cpu-ref`) that enables
   `debug-tap` (checking both Cargo feature flags and `nm` on Rust object files
   for zero Rust `debug_tap` symbols and zero undefined Rust references to
   `ggml_backend_sched_set_eval_callback` — distinct from the stock definition
   inside `libggml`), guaranteeing zero instrumentation overhead in shipped
   XCFrameworks.

## Verification and acceptance

- `decisions debug-tap-compare` completes across all `block_count` layers (18
  GDN + 6 GQA) plus `token_embd`, `output_norm`, and `lm_head` on both `pico-t`
  and `basal-omni-pico` (same-device/same-kernel and cross-backend reported
  separately) passing every quantitative threshold in
  `qwen35-gguf-contract.yaml` (`debug_tap.thresholds`).
- A seeded single-layer defect (e.g. wrong RoPE mode on GQA layer `3` or
  missing `ssm_a` sign on GDN layer `0`) is pinpointed by `decisions
  debug-tap-compare` to that exact layer index and tap point.
- A seeded release build enabling `--features debug-tap` fails `BUILD-01`
  (`cargo xtask check-config` / `verify-artifact`), while standard release
  builds contain zero Rust `debug_tap` symbols and zero Rust references to
  `ggml_backend_sched_set_eval_callback` (`0 B` overhead).
- Compact `perf/debug-tap-ref-b12110-{floor-mobile,floor-mac}.jsonl` fixtures
  are committed under `POL-01` and ready for `ENG-05` switchover verification.
