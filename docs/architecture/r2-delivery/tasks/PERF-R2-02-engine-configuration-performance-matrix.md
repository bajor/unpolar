---
type: Issue
id: "PERF-R2-02"
trail: R2
repository: github.com/bajor/unpolar-inference
depends_on: ["ENG-04b", "PERF-R2-01"]
owner_gate: true
status: Deferred
release: R2
---
# PERF-R2-02. Engine configuration matrix, device pool and the `engine-perf-matrix` skill (PERF-13)

**[user requirement, 2026-12-18 UTC; extended 2026-12-19 UTC; hardened by ADR-0085]**
The engine is modular so it can be built natively for other platforms and
device classes, and no configuration or supported language may get slower or
break its config limits after a change. This card makes the list of supported
configurations executable on the device pool **per language (`en`, `pl`, ...),
tokenizer, and profile/config limits** (such as `ios-decision` `n_ctx`,
`storage_char_limit`, `min_post_token_allowance`, memory and latency caps) and
blocks a change that regresses or breaks any active `required`
`(configuration × language)` row
([ADR-0076](../../adr/0076-r2-engine-platforms-and-per-configuration-performance-matrix.md),
[ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)).

## Read first

- [ADR-0076](../../adr/0076-r2-engine-platforms-and-per-configuration-performance-matrix.md),
  [ADR-0074](../../adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md), and
  [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)
- [`engine-perf-matrix.example.yaml`](../../specs/engine-perf-matrix.example.yaml),
  [`engine-build-config.example.yaml`](../../specs/engine-build-config.example.yaml), and
  [`perf-matrix-record.schema.json`](../../specs/perf-matrix-record.schema.json)
- [R2 handoff](../HANDOFF.md)
- [Section 29.5.1](../../29-device-performance.md#2951-r2-engine-configurations-and-the-device-pool)
  and [section 29.8](../../29-device-performance.md#298-validation-protocol-and-pass-or-fail)
- Gate PERF-13 in [section 20.3](../../20-enforcement.md#203-gate-catalog)
- [ENG-04](ENG-04-pluggable-backend-adapters-apple-and-cuda.md),
  [ENG-04b](ENG-04b-qwen35-hybrid-graph-and-sliced-lm-head.md), and
  [PERF-R2-01](PERF-R2-01-blocking-regression-gate.md)
- Skill draft [`engine-perf-matrix`](../../../agents/unpolar-inference/.agents/skills/engine-perf-matrix/SKILL.md)

## Deliver

1. `engine-perf-matrix.yaml` in the inference repository, from the example:
   the device pool, `default_languages: [en, pl]`, `workload_limits`
   (`storage_char_limit: 1200`, `item_latency_p95_max_ms: 5000`, standalone
   mirror of product `perf/budgets.yaml` so `unpolar-inference` keeps zero
   consumer dependency, section 20.8), `benchmark_protocol`, the
   `max_regression_pct` per metric (`item_latency_p95_ms`,
   `state_prefill_p95_ms`, `model_load_warm_ms`, `model_load_cold_ms`,
   `engine_peak_mib`),
   `dual_baseline` with an explicit `POL-01`-protected milestone
   `cumulative_anchor` tag/SHA and per-metric cumulative limits,
   `tail_and_fault_caps`, `baselines_dir: perf/perf-matrix-baselines`,
   `tcb_manifest: formal/hardware-tcb.yaml`, and one entry per configuration with
   `activation_release` using the canonical backend IDs from
   `engine-build-config.yaml` (matching `backend-ggml-cpu` with optional
   `backend_options: { blas: apple-accelerate }`, `backend-ggml-metal`, and
   R6 `backend-ggml-cuda`; `PO-03`, `SG-01`). `cargo xtask check-config`
   rejects an entry whose profile, backend (`backend_options` included), or
   tokenizer is not in `engine-build-config.yaml`, an entry with an explicit
   empty `languages: []`, two entries with the same identity, and a `required`
   entry whose device is not an owned device of the pool.
   **Bootstrap and owner calibration (`PO-02`, `DC-11`, `DC-16`):** before this
   card is Done, the owner records and approves under `POL-01` the initial
   pre-cutover per-row Rust baselines under `perf/perf-matrix-baselines/` (kept
   outside `contract/` so baseline updates do not force a `MODEL-08` MAJOR
   bump) on `ENG-04b`, calibrates each `max_regression_pct` using
   `max(3.0, ceil(300.0 * IQR / median))` in percentage points over `>= 5`
   unchanged runs across reboots on each `required` `(configuration × language)`
   row (recorded under `docs/measurements/`), calibrates `tail_and_fault_caps`
   (`max_ru_majflt_delta`, `max_cold_to_warm_ratio`,
   `worst_case_3x313_pl_p99_ms_max`, `wired_memory_delta_mib_max`), and
   calibrates `macos-decision.allocator_slack_mib` in `formal/hardware-tcb.yaml`
   ahead of [FV-03](FV-03-uvocab-kani-fuzz-dti-tla-tcb01-and-engine-skill.md)'s
   blocking `TCB-01`. `dual_baseline.cumulative_anchor` stays empty
   (`skipped_pre_anchor`) until [ENG-05](ENG-05-replace-llama-cpp-with-the-rust-engine.md)
   sets the post-removal milestone anchor. While any required
   `max_regression_pct` is null, `PERF-13` fails every `required` row as
   `no-tolerance`. The matrix, milestone `cumulative_anchor`, and approved
   baselines under `perf/perf-matrix-baselines/**` become protected paths
   (section 20.8).
2. `cargo xtask perf-matrix run`: builds every **active** profile
   (`activation_release <= current_release`, skipping R6 `windows-cuda` and
   `linux-cuda` in R2, `BUILD-01`, `MOD-01`; enabling `--features dev-telemetry`
   strictly for the local `bench/` measurement binary while verifying that
   shipped release XCFrameworks never enable `dev-telemetry`), runs each active
   configuration with a
   device in the pool **for every declared language (`en`, `pl`, ...)** on that
   device through `bench/` under `benchmark_protocol` (`warmup >= 3`,
   `measured >= 20`, 3 fresh processes aggregated by `median` for latency,
   median per-item for `phase_timings_us`, and `max` for memory / post-warmup
   `ru_majflt` delta, inter-row cooldown + 1-item canary-throughput
   thermal-readiness gate within `±5%` of cold-nominal reference, wireless
   `devicectl` `systemCrashLogs` `.ips` fallback and on-device completion
   timestamp check, [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)),
   and writes one `record_stage: "raw"` entry (scored to `record_stage: "scored"`
   and persisted under `docs/measurements/history/` by `compare`) conforming to
   [`perf-matrix-record.schema.json`](../../specs/perf-matrix-record.schema.json)
   (`PO-09`) per `(configuration × language)` row with its
   identity, `device_model`, language, `state_prefill_p95_ms`,
   `item_latency_p95_ms`, `item_latency_p99_ms`, `worst_case_3x313_pl_p95_ms`,
   `worst_case_3x313_pl_p99_ms`, `TelemetrySink` `phase_timings_us`
   (`tokenize_us` populated by harness, `graph_bind_us`, `prefill_compute_us`,
   `state_copy_us`, `question_compute_us`, `readout_us`, `sync_us`),
   `cold_to_warm_ratio`, post-warmup `ru_majflt`, `mtl_current_allocated_mib`,
   `wired_memory_delta_mib`, and `backend_options.metal_gpu_execution_verified`
   (macOS Metal), `post_tokens_at_storage_char_limit`,
   `prompt_fit_headroom_tokens`, `post_token_allowance_headroom_tokens`,
   `model_load_cold_ms`, `model_load_warm_ms`, `engine_peak_mib`,
   `certified_arena_mib`, `measured_residual_mib`, `tcb_headroom_mib` (non-null
   on `ios-decision`/`macos-decision`, nullable on `macos-cpu-ref`),
   `native_alloc_stability.malloc_zones_delta_{10,100}_to_200_kib`,
   `native_alloc_stability.phys_footprint_delta_{10,100}_to_200_kib`,
   `native_alloc_stability.jitter_kib`, `model05_max_abs_prob_diff`,
   `model05_max_abs_centered_option_logit_diff`, measured commit, UTC time,
   and GPU type.
3. `cargo xtask perf-matrix compare`: compares each `(configuration × language)`
   row only with its own baseline under `perf/perf-matrix-baselines/` (the last
   passing `main` record of the same entry, language, measured device and GPU
   type), emits `record_stage: "scored"` records, **and** enforces the
   **dual-baseline slow-creep guard** ([ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md),
   fixed by [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)):
   (a) checks cumulative delta against the explicit `POL-01`-protected
   milestone `cumulative_anchor` tag/SHA (initialized at `ENG-05`, never
   auto-advancing on `REL-02` MINOR merges; returns `skipped_pre_anchor` when
   empty prior to `ENG-05` and hard-fails with `missing-anchor` if empty from
   `ENG-05` onward) with per-metric drift limits (`+5%` latency, `+1.0 MiB` iOS
   / `+10.0 MiB` macOS RAM, `+25.0 ms` warm load), and
   (b) reports the reference delta against frozen R1 `B0` in every PR report
   and in `unpolar-performance`. Exits non-zero under the failure rules of gate
   `PERF-13` (including `prompt_fit_headroom_tokens < 0`,
   `post_token_allowance_headroom_tokens < 0`, `engine_peak_mib` over cap,
   `tcb_headroom_mib < 0` or `native_alloc_stability` breach under blocking
   gate `TCB-01`, cumulative drift breach, `tail-cap-exceeded`, `parity-failed`,
   or `item_latency_p95_ms > workload_limits.item_latency_p95_max_ms`). Prints
   one row per `(configuration × language)` with unified verdict enum: `pass`,
   `regressed`, `cumulative-drift`, `over-budget`, `tcb-exceeded`,
   `tail-cap-exceeded`, `parity-failed`, `missing`, `missing-anchor`,
   `no-baseline`, `no-tolerance`, `reported` (for `optional`), `not measured`.
4. Copy the skill draft into `.agents/skills/engine-perf-matrix/` with
   `create-verification-skill`, point it at these commands and qualify it on
   the floor devices. Keep local `pre-push` fast (`check-config` +
   `check-modularity` + `BUILD-01`;
   do **not** run full `FORM-02` in local `pre-push` — `FORM-02` runs in PR
   Stage `B` and via `verify-engine-formal` on covered files, `FV-A09`); run
   the full physical `perf-matrix run`/`compare` on `main`, `perf/*`,
   `bump/*`, nightly, release, and pre-`ENG-05` (`Stage: B
   (main/perf/*/bump/*) N R I`) so fanless MacBook Air M4 thermal cooldown does
   not stall routine feature pushes.
5. The split device-lab workflow (`device-lab-perf-floor-mobile`,
   `device-lab-perf-floor-mac`, `device-lab-perf-aggregate` in
   [`inference-ci.example.yml`](../../specs/inference-ci.example.yml)) runs
   `run` and `compare` on `main`, `perf/*`, `bump/*`, nightly and release; the
   `PERF-12` reports in `github.com/bajor/unpolar-performance` (consuming the
   `perf-matrix-record.schema.json` adapter in `scripts/report_{metrics,schema,charts}.py`)
   read scored records from `docs/measurements/history/`, show one row per
   `(configuration × language)`, list `build-only` configurations as not
   measured, and feed the R1->R2 trajectory trend chart on `postep.html`
   (`DC-10`).
6. CUDA configurations on RunPod (`linux-cuda`, `windows-cuda`) activate in
   **R6** card [ENG-R6-01](ENG-R6-01-windows-and-linux-cuda-full-builds.md)
   ([ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md)),
   running through a runner in this repository that runs only
   `cargo xtask perf-matrix` (ADR-0050 decision 3 as amended by ADR-0076) under
   ADR-0050 decisions 4 and 6; their rows are `optional`.
7. Native tests (`@task-PERF-R2-02`) on recorded fixtures: a seeded
   slowdown past `max_regression_pct` or cumulative drift past milestone
   `cumulative_anchor` in one `required` `(configuration × language)` row
   (including a Polish-only prefill slowdown or `ios-decision` `n_ctx` /
   `min_post_token_allowance` breach while English passes) fails while every
   other row passes; a missing `required` run or missing declared language, a
   `required` row without an approved baseline, and a null tolerance each fail;
   a row compared with another configuration's or language's baseline fails; a
   `floor-iphone` run satisfies `floor-mobile` and an extra `floor-ipad` run
   fills `floor-mobile-second`; a regression in an `optional` row is reported
   and does not block; a `build-only` or R6-deferred configuration is reported
   as not measured and does not pass; a run on a new GPU type starts a new
   baseline.

## Stop conditions

Do not start before `ENG-04b` builds and runs both bundled graphs and
`PERF-R2-01` merges. Never raise a budget, a `max_regression_pct`, a
`cumulative_anchor`, or a tolerance to make a configuration pass, never
overwrite a baseline with a failing run, and never start a RunPod pod without
an owner-approved GPU-hour budget
([ADR-0050](../../adr/0050-runpod-training-and-device-tests.md)). A baseline
for a new configuration needs the owner's approval (`POL-01`).

## Acceptance

Every active `(configuration × language)` row of the matrix with a device in
the pool is measured by one command against its config's tokenizer and profile
limits and compared with its own baseline plus milestone `cumulative_anchor`;
the seeded tests of item 7 pass; the skill is qualified; `ENG-05` can rely on
`PERF-13` for every configuration and language.
