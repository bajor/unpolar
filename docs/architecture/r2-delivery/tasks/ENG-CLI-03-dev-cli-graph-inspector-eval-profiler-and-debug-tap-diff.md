---
type: Issue
id: "ENG-CLI-03"
trail: ENG
repository: github.com/bajor/unpolar-inference
depends_on: ["ENG-CLI-02", "ENG-04b", "ENG-04c"]
owner_gate: false
status: Deferred
release: R2
---
# ENG-CLI-03. Dev CLI (`unpolar-dev`): `ggml` graph & placement inspector (`inspect-graph`), pure-Rust `eval`, 7-phase `profile`, and standalone `debug-tap-diff`

**[design choice, 2026-12-31 UTC]** Completes the dev-only `unpolar-dev` inner
development loop (`crates/unpolar-dev-cli`) once [ENG-04b](ENG-04b-qwen35-hybrid-graph-and-sliced-lm-head.md)
delivers the real Qwen3.5 hybrid forward graphs, `GraphProvider`, `DebugTap`,
and `TelemetrySink`, and [ENG-04c](ENG-04c-debug-tap-layer-by-layer-parity-verification.md)
freezes `perf/debug-tap-ref-b12110-{floor-mobile,floor-mac}.jsonl`. Gives
engineers and optimization agents a 2-to-10-second pure-Rust CLI working
identically on `linux-opt-host` and `floor-mac` (zero Swift/XCFramework
rebuilds) to inspect `ggml_backend_sched` backend placement, run ad-hoc
inference with active allocation auditing and parity checks, profile the 7
`PhaseTimingsUs` sub-phases, and diff layer-by-layer `DebugTap` tensors against
frozen `ENG-04c` snapshots even after [ENG-05](ENG-05-replace-llama-cpp-with-the-rust-engine.md)
removes `llama.cpp`.

## Read first

- [ADR-0075](../../adr/0075-r2-rust-engine.md),
  [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md),
  [ADR-0094](../../adr/0094-r2-autonomous-perf-hillclimbing-guardrails-and-r4-linux-multitrack-factory.md), and
  [ADR-0096](../../adr/0096-r2-r3-formal-engine-classification-parity-verification.md)
- [Qwen3.5 GGUF contract](../../specs/qwen35-gguf-contract.yaml) (`debug_tap` and graph caps)
- [Declarative build config example](../../specs/engine-build-config.example.yaml) (`forbidden_release_features: [debug-tap, dev-telemetry, strict-alloc-audit]`)
- [ENG-04b](ENG-04b-qwen35-hybrid-graph-and-sliced-lm-head.md),
  [ENG-04c](ENG-04c-debug-tap-layer-by-layer-parity-verification.md), and
  [ENG-CLI-02](ENG-CLI-02-dev-cli-uvocab-tokenizer-tracer-and-prompt-fit.md)
- Draft skills [`verify-engine-dev`](../../../agents/unpolar-inference/.agents/skills/verify-engine-dev/SKILL.md)
  (`maintain-verification-skill`),
  [`verify-engine-formal`](../../../agents/unpolar-inference/.agents/skills/verify-engine-formal/SKILL.md), and
  [`verify-engine-classification`](../../../agents/unpolar-inference/.agents/skills/verify-engine-classification/SKILL.md)
  (`create-formal-verification-skill` / `maintain-formal-verification-skill`)

## Deliver

1. **`unpolar-dev inspect-graph --model <gguf> --profile <...>` (zero-execution compute-graph & `ggml_backend_sched` placement audit) + verified `plan-arena` mode:**
   - Expose a narrow `pub` dry-run inspection entry point on
     `crates/unpolar-ggml-runtime` (e.g., `inspect_dry_run_graphs`) wrapping
     internal `GraphProvider` in `no_alloc = true` dry-run mode with two
     distinct, non-interchangeable typed inputs:
     - **`mode: "admitted"`** (when `--manifest <manifest.json> --uvocab
       <model.uvocab> --verify-digests` is supplied): derives topology from a
       real `AdmittedModel`.
     - **`mode: "structural_dry_run"`** (when only `--model <gguf>` +
       `--profile` is supplied, e.g., for synthetic fixtures): accepts a
       separately typed `StructuralGraphProbeSpec` that can NEVER be converted
       into `AdmittedModel` or `VerifiedPlan`.
   - Emits (`--json` + `<= 80`-column table) for configurable `--prompt-tokens`,
     `--question-tokens`, `--options <2..5>`, `--backend cpu|accelerate|metal`,
     and `--prefix-strategy dual-slot|system-prefix-3slot`: exact `n_nodes` vs
     `graph_size_cap` (`64 * block_count`), `n_leafs`, per-op histogram
     (`MUL_MAT`, `SSM_CONV`, `GATED_DELTA_NET`, `ROPE`, `RMS_NORM`, `GET_ROWS`,
     etc.), exact `ggml_backend_sched` backend placement per op/layer (`MTL0`
     vs `BLAS` vs `CPU`) explicitly flagging any unexpected scalar `CPU`
     fallback, and exact dry-run `ggml_backend_sched_reserve_size` +
     `K * graph_context_meta_bytes`.
   - Wire `plan-arena --live-graph-reserve --manifest <manifest.json> --uvocab
     <model.uvocab> --verify-digests` (under `--features runtime` for
     CPU/Accelerate profiles and `--features runtime,metal` for
     `macos-decision` Metal so live Metal scratch reservation is measured) so
     `plan-arena` pairs real `AdmittedModel` with live measured Domain B
     `sched_reserve_size` and invokes `verify_profile_policy` / `verify_plan`:
     - emits **`mode: "verified_plan"`** (`PlanAdmission { VerifiedPlan,
       warnings }` or `PlanReject`) ONLY when running on a host matching a
       calibrated profile in `formal/hardware-tcb.yaml` with zero `null` TCB
       entries (`ios-decision` calibrated in `ENG-01`/`ENG-04b`;
       `macos-decision` calibrated in `PERF-R2-02`);
     - emits **`mode: "provisional_tcb_diagnostic"`** if any target-profile TCB
       entry is still `null` (e.g., `macos-decision` prior to `PERF-R2-02`
       closing), and **`mode: "host_diagnostic"`** on non-TCB profiles
       (`macos-cpu-ref` and dev-only `linux-cpu-dev`, which have no entry in
       `formal/hardware-tcb.yaml` — never treating Metal calibration as CPU
       evidence and never claiming Apple `verified_plan` certification).
   - Supports `--diff <before.json> <after.json>` so `O12a`–`O12d` and R3
     graph-fusion trials immediately inspect exact op-count, backend-dispatch,
     and compute-scratch deltas.
2. **`unpolar-dev eval --model <gguf> --uvocab <uvocab> --manifest <manifest.json> --profile <...> --backend <...>` (fast pure-Rust single-item & JSONL inference runner):**
   - Requires a matched bundle (`--model <gguf> --uvocab <uvocab> --manifest
     <manifest.json> --profile <...> --backend <...>`, verifying digests and
     provenance into `AdmittedModel` -> `VerifiedPlan` before allocating the
     runtime arena per `ENG-02a`, and failing closed on mismatched or
     incomplete bundles; on `linux-opt-host`, pass the declared dev-only
     profile `--profile linux-cpu-dev --backend cpu` from
     [`engine-build-config.example.yaml`](../../specs/engine-build-config.example.yaml);
     for both non-TCB reference/dev CPU profiles (`macos-cpu-ref` and
     `linux-cpu-dev`), `ProfileCap` comes explicitly from their declared
     `profiles.<profile>.dev_profile_cap` — `artifact_cap_mib: 1024`,
     `plan_total_cap_mib: 2048`, `allow_system_prefix_slot: false` — never
     borrowing `macos-decision` Metal limits or skipping `verify_plan`). On
     profiles that have no calibrated entry in `formal/hardware-tcb.yaml` (`macos-cpu-ref` and `linux-cpu-dev`) or still
     carry a `null` TCB entry (`macos-decision` prior to `PERF-R2-02`),
     constructs the dev-only plan witness through an explicitly tagged
     diagnostic `CalibratedTcb` (`tcb_mode: "dev_reference_uncalibrated"`,
     never reusing `macos-decision` Metal TCB as CPU evidence and never valid
     for release admission). Executes 1 post + 1–9
     questions (from CLI flags or `--fixture <file.jsonl>`) directly through
     `unpolar-core`, `unpolar-tokenizer`, and `unpolar-ggml-runtime` on Linux
     or macOS (`--features runtime` for CPU/Accelerate, adding `,metal` for
     macOS Metal and `,strict-alloc-audit` when running `--strict-alloc-audit`;
     flags `--backend cpu|accelerate|metal`, `--lang en|pl`, `--temp <T>`,
     `--full-logits`, `--dump-ref <out.jsonl>` [writes local reference JSONL
     for commit-to-commit or pre-`CLASS-R2-01` Linux self-comparison],
     `--strict-alloc-audit` [passes `CliHotPathHook` backed by `unpolar-arena`'s
     `HotPathGuard` into `EngineSession::with_session(&mut executor, &hook,
     ...)`, asserts per-call `HOT_PATH_VIOLATIONS_TLS` delta `== 0`, and fails
     closed if compiled without active `TrackingSystemAlloc`],
     `--test-cancel-after-chunk <k>` [executes a dedicated cancel-and-recovery
     pass asserting `UNPOLAR_STATUS_CANCELLED` -> `Dirty -> reset_or_cancel ->
     Idle` followed by a clean uninterrupted retry of the same item, mutually
     exclusive with `--compare-ref` so a cancelled run is never mixed with
     reference parity]).
   - Also extends `unpolar-dev prompt-fit` (`ENG-CLI-02`) with
     `--contract basal-format-2` once `ENG-04b` lands `unpolar-core`'s
     canonical `BasalFormat2` renderer, reporting exact rendered `state_end`,
     `\u{200B}` neutralization, and single-token option `code_ids` matching
     `DEC-01` golden vectors.
   - Prints `state_end`, option `code_ids`, raw option logits, centered option
     logits, calibrated `OptionProbs`, `FilterGate.covers` decisions at
     `0.5`/`0.7`/`0.85`, optional top-16 logits, `HOT_PATH_VIOLATIONS_TLS`,
     and `vbuffer_realloc_count`.
   - Optional `--compare-ref <perf/parity-ref-b12110-*.jsonl>` (with optional
     `--ref-profile <...>` and `--ref-backend <...>`, defaulting to candidate
     `--profile`/`--backend` when omitted) matches reference rows strictly via
     `reference_anchor.parity_record_key_schema` in
     [`engine-classification-parity.example.yaml`](../../specs/engine-classification-parity.example.yaml):
     filtering by `partition_fields` (`model_sha256, ref_profile, ref_backend`
     using canonical reference profile IDs — e.g., `--ref-profile
     linux-cpu-screen --ref-backend cpu` against
     `perf/parity-ref-b12110-linux-x86_64.jsonl` once `CLASS-R2-01` closes, and
     `macos-decision`/`macos-cpu-ref` on `floor-mac`) **AND** exact
     `item_execution_key` (`corpus_id, item_id, filter_id, lang, prompt_sha256,
     n_batch, n_ubatch, seq_copy_count, session_step_index`), requiring
     **exactly one** matching reference record per evaluated execution AND
     exact equality on `require_exact_pre_logit_fields` (`token_ids`,
     `state_end`, `option_code_ids`) before scoring logits (failing closed on
     missing, ambiguous, or execution-input/token mismatch so Run B never
     compares logits across different prompts, chunk sizes, `seq_copy` counts,
     or session states). Reports per-item `max_abs_centered_logit_diff`,
     `max_abs_prob_diff`, `top16_cosine_sim`, and any `FilterGate.covers` flip
     for instant local parity debugging during `ENG-04b`/`ENG-04c`/`O12`/R3
     iteration. Note host availability: Apple
     references (`perf/parity-ref-b12110-{floor-mac,floor-mobile}.jsonl`) are
     available from `ENG-04b`/`ENG-04c` on `floor-mac`, whereas
     `perf/parity-ref-b12110-linux-x86_64.jsonl` is frozen by
     [CLASS-R2-01](CLASS-R2-01-formal-engine-classification-parity-skill-and-gate.md)
     — on `linux-opt-host` before `CLASS-R2-01` closes, report Linux
     reference comparison as `pending (awaiting CLASS-R2-01)` and qualify
     `--compare-ref` on `floor-mac` plus synthetic fixtures.
3. **`unpolar-dev profile --model <gguf> --uvocab <uvocab> --manifest <manifest.json>` (local 7-phase `PhaseTimingsUs` waterfall & diff):**
   - Enabled strictly under opt-in dev feature `--features runtime,dev-telemetry`
     on `unpolar-dev-cli` (never compiled into shipped XCFrameworks; `BUILD-01`
     continues rejecting `dev-telemetry` on every release profile) and requires
     the same matched bundle admission as `eval`.
   - Runs configurable `--warmup` (default `3`) and `--iters` (default `10`)
     iterations over a single prompt or JSONL slice, printing an `<= 80`-column
     ASCII waterfall + `--json` report covering all 7 `PhaseTimingsUs` phases
     (`tokenize_us`, `graph_bind_us`, `prefill_compute_us`, `state_copy_us`,
     `question_compute_us`, `readout_us`, `sync_us` with `p50`/`p95`/`p99` and
     `% of total`), `model_load_cold_ms`, `model_load_warm_ms`,
     `cold_to_warm_ratio`, post-warmup `ru_majflt`, `vbuffer_realloc_count`,
     and `hot_path_violations_tls`: reported explicitly as `null`
     (`tracking_status: "inactive"`) unless compiled with `--features
     runtime,dev-telemetry,strict-alloc-audit` and invoked with
     `--strict-alloc-audit` (which fails closed if tracking is inactive).
   - Supports `--compare <baseline.json>` printing per-phase `delta_us` and
     `delta_pct` so optimization changes can be triaged locally in seconds
     before running `cargo xtask opt-trial` or `cargo xtask perf-matrix`.
4. **`unpolar-dev debug-tap-diff --model <gguf> --uvocab <uvocab> --manifest <manifest.json> --profile <...> --backend <...>` (standalone post-cutover layer-by-layer parity inspector):**
   - Enabled strictly under opt-in dev feature `--features runtime,debug-tap` on
     `unpolar-dev-cli` (forbidden on release profiles by `BUILD-01`) and
     requires the same matched bundle admission as `eval` (on `linux-opt-host`,
     pass declared dev-only profile `--profile linux-cpu-dev --backend cpu`
     with `tcb_mode: "dev_reference_uncalibrated"` so full bundle admission
     passes against an `x86_64-unknown-linux-gnu` CPU profile). Strictly
     conforms to the shared `debug_tap.snapshot_record_schema` in
     [`qwen35-gguf-contract.yaml`](../../specs/qwen35-gguf-contract.yaml)
     (`capture_partition_fields`, `capture_key`, `alignment_key`,
     profile-/backend-independent `replay_input_fields` including
     `prompt_language`, `session_id`, and `prompt_order_index`, `shape`,
     `slice_spec`, aligned raw `values_f32`):
     - **`--dump-tap <out.jsonl> --fixture <item.jsonl>`:** tokenizes and runs
       the explicit fixture in session order, writing `capture_partition_fields`,
       `replay_input_fields`, and aligned tap slices for commit-to-commit
       diffing on Linux or macOS;
     - **`--ref <tap-ref.jsonl>` (with optional `--ref-profile <...>`,
       `--ref-backend <...>`, `--ref-device-model <...>`, and
       `--ref-kernel-tag <...>`; `--ref-profile`/`--ref-backend` default to
       candidate values when omitted):** filters reference rows against
       `capture_partition_fields = (model_sha256, profile, backend,
       device_model, kernel_tag)` and MUST resolve to **exactly one** complete
       partition — failing closed both when `0` partitions match and when
       `> 1` partitions match (printing the ambiguous `(device_model,
       kernel_tag)` candidates so the caller pins `--ref-device-model` /
       `--ref-kernel-tag`), replays the profile-/backend-independent
       `replay_input_fields` in recorded `(session_id, prompt_order_index)`
       order with exact `prompt_language`, `prefix_reuse_strategy`, and
       `initial_cache_state` (preserving EN↔PL `LangSwitchReprefill` and
       prefix-slot transitions), aligns candidate and reference taps on
       `alignment_key`, compares ONLY execution `replay_input_fields` (never
       `capture_partition_fields`) for replay equality, selects thresholds
       strictly from host + kernel provenance:
       - `same_device_same_kernel` ONLY when candidate and reference match on
         `(device_model, backend, kernel_tag)`;
       - `same_backend_kernel_change_diagnostic` when candidate and reference
         match on `(device_model, backend)` with a changed `kernel_tag` (e.g.,
         same-host CPU/Metal kernel optimization before/after diffing on Linux
         or Mac — reporting full per-layer `max_abs_diff`, `l2_rel_err`, and
         `cosine_sim` without claiming `same_device_same_kernel` parity);
       - `cross_backend_metal_vs_cpu` when `device_model == ref.device_model`
         comparing Metal against CPU on `floor-mac`;
       - `unsupported_cross_host_diagnostic` for cross-host pairs such as
         `floor-mac` CPU vs a `floor-mobile` iPad snapshot (never applying
         `same_device_same_kernel` thresholds).
       Fails closed on any `alignment_key`, `replay_input_fields`, `shape`, or
       `slice_spec` mismatch — remaining usable indefinitely after `ENG-05`
       removes `llama.cpp`.
   - **Host-comparable reference rule:** `ENG-04c` freezes Apple references
     (`perf/debug-tap-ref-b12110-{floor-mobile,floor-mac}.jsonl`); on
     `floor-mac`, compare directly against `perf/debug-tap-ref-b12110-floor-mac.jsonl`
     (`same_device_same_kernel` when `(device_model, backend, kernel_tag)`
     match, or `cross_backend_metal_vs_cpu` on `floor-mac`), while
     `floor-mobile` snapshots require `floor-mobile` provenance for
     `same_device_same_kernel`. On `linux-opt-host`, `debug-tap-diff` supports
     self-consistency / commit-to-commit diffing against a locally dumped
     `--dump-tap` baseline (reporting cross-ISA parity against Apple `b12110`
     snapshots as `pending` unless a compatible Linux `b12110` `DebugTap`
     snapshot exists; never computing fake cosine similarity from a
     checksum/norm alone).
   - Prints a compact per-layer parity table (`token_embd`, layers
     `0..block_count-1` tagged `GDN`/`GQA`, `output_norm`,
     `lm_head_sliced`/`lm_head_full`), `--layers <start..end>` zoom filter, and
     a `FIRST DIVERGING TAP` banner pinpointing the exact first diverging layer
     and operator.
5. **Finalize `.agents/skills/verify-engine-dev/SKILL.md` (`maintain-verification-skill`) and wire formal-skill handoff:**
   - Use vendored `maintain-verification-skill` to update and re-qualify
     `.agents/skills/verify-engine-dev/` with live verified procedures and
     seeded-break checks for `inspect-graph`, `eval --strict-alloc-audit`,
     `profile --compare`, and `debug-tap-diff`.
   - Document the explicit substantive-to-formal handoff so coding agents use
     `verify-engine-dev` for fast local triage and — once
     [FV-03](FV-03-uvocab-kani-fuzz-dti-tla-tcb01-and-engine-skill.md) and
     [CLASS-R2-01](CLASS-R2-01-formal-engine-classification-parity-skill-and-gate.md)
     have landed — run the formal verification skills generated via
     `create-formal-verification-skill` (`verify-engine-formal` and
     `verify-engine-classification`) before merge/cutover (reporting either
     skill honestly as pending if `ENG-CLI-03` itself runs before `FV-03` or
     `CLASS-R2-01` closes, while both gates remain mandatory before `ENG-05`),
     refreshing formal skills via `maintain-formal-verification-skill` whenever
     covered engine files change.

## Verification and acceptance

- On both `linux-opt-host` (CPU) and `floor-mac` (CPU+Accelerate and Metal),
  `unpolar-dev inspect-graph` runs in `mode: "structural_dry_run"` on synthetic
  tiny Qwen3.5 GGUF fixtures from `ENG-CLI-01` and in `mode: "admitted"` on
  matched bundles, reports exact node counts vs `graph_size_cap`, backend
  placement (`MTL0`/`BLAS`/`CPU`), and non-zero `sched_reserve_bytes`,
  `plan-arena --live-graph-reserve --manifest ... --uvocab ... --verify-digests`
  emits `mode: "verified_plan"` for calibrated Apple profiles (and
  `provisional_tcb_diagnostic` / `host_diagnostic` when target TCB entries are
  `null` or on Linux), and `--diff` detects a seeded added graph node.
- `eval`, `profile`, and `debug-tap-diff` reject incomplete or digest-mismatched
  bundles before allocating the runtime arena. In two separate `unpolar-dev
  eval` runs built with `--features runtime,strict-alloc-audit`: (1) `--fixture
  <item.jsonl> --strict-alloc-audit --test-cancel-after-chunk 1` verifies
  `UNPOLAR_STATUS_CANCELLED` -> `Dirty -> reset_or_cancel -> Idle` followed by
  a clean uninterrupted retry with `HOT_PATH_VIOLATIONS_TLS == 0` and
  `vbuffer_realloc_count == 0`, and (2) an uninterrupted `--fixture
  <item.jsonl> --strict-alloc-audit --compare-ref ...` run passes centered-logit
  parity (on `floor-mac` against frozen Apple refs; on `linux-opt-host` against
  a `--dump-ref` local baseline before `CLASS-R2-01` and frozen
  `perf/parity-ref-b12110-linux-x86_64.jsonl` once `CLASS-R2-01` lands) and
  flags a seeded `+0.05` logit bias; compiling without `strict-alloc-audit` or
  seeding a 1-byte allocation inside `CliHotPathHook` fails closed.
- `unpolar-dev profile` (built with `--features runtime,dev-telemetry`)
  populates all 7 `PhaseTimingsUs` sub-phases, reports
  `hot_path_violations_tls: null` (`tracking_status: "inactive"`) unless built
  with `,strict-alloc-audit` + `--strict-alloc-audit`, and `--compare` prints
  exact per-phase deltas; `unpolar-dev debug-tap-diff` (built with `--features
  runtime,debug-tap`) pinpoints a seeded single-layer defect to the exact layer
  index and tap point in thresholded `same_device_same_kernel` mode (both on
  `floor-mac` against frozen Apple `ENG-04c` aligned raw-slice snapshots and on
  `linux-opt-host` against a same-`kernel_tag` `--dump-tap` baseline), while
  changed-`kernel_tag` diffs emit `verdict: "diagnostic_no_threshold"`
  (`same_backend_kernel_change_diagnostic`) without claiming thresholded
  parity.
- `cargo xtask check-modularity` (`MOD-01`) and `BUILD-01` confirm neither
  `unpolar-dev-cli` nor `debug-tap`/`dev-telemetry` ever enter shipped
  XCFrameworks, and `.agents/skills/verify-engine-dev/` refreshed via
  `maintain-verification-skill` passes its full clean + seeded-break
  qualification run across all `ENG-CLI-01`..`ENG-CLI-03` stages.

## Stop conditions

Do not start before `ENG-CLI-02`, `ENG-04b`, and `ENG-04c` are `Done`. Never allow
`unpolar-dev profile` or `unpolar-dev eval` to substitute for authoritative
`PERF-13`, `TCB-01`, `CLASS-01`, or `OPT-GUARD-01` physical-device gates; it is
strictly an inner-loop developer debugging and triage tool.
