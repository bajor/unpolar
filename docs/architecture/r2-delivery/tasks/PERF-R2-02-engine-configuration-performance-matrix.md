---
type: Issue
id: "PERF-R2-02"
trail: R2
repository: github.com/bajor/unpolar-inference
depends_on: ["ENG-04b", "PERF-R2-01"]
owner_gate: false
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
- [`engine-perf-matrix.example.yaml`](../../specs/engine-perf-matrix.example.yaml)
  and [`engine-build-config.example.yaml`](../../specs/engine-build-config.example.yaml)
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
   `state_prefill_p95_ms`, `model_load_ms`, `engine_peak_mib`),
   `dual_baseline` with an explicit `POL-01`-protected milestone
   `cumulative_anchor` tag/SHA and per-metric cumulative limits,
   `tail_and_fault_caps`, and one entry per configuration with
   `activation_release`. `cargo xtask check-config` rejects an entry whose
   profile, backend or tokenizer is not in `engine-build-config.yaml`, an entry
   with an explicit empty `languages: []`, two entries with the same identity,
   and a `required` entry whose device is not an owned device of the pool.
   Before this card is Done, the owner sets each `max_regression_pct` using the
   formula `max(3.0, ceil(300.0 * IQR / median))` in percentage points over
   `>= 5` unchanged runs
   across reboots on each `required` `(configuration × language)` row (recorded
   under `docs/measurements/`), plus calibrated `tail_and_fault_caps`
   (`max_ru_majflt_delta`, `max_cold_to_warm_ratio`,
   `worst_case_3x313_pl_p99_ms_max`); while one is null, `PERF-13` fails every
   `required` row as `no-tolerance`. The matrix, milestone `cumulative_anchor`,
   and approved baselines become protected paths (section 20.8).
2. `cargo xtask perf-matrix run`: builds every **active** profile
   (`activation_release <= current_release`, skipping R4 `windows-cuda` and
   `linux-cuda` in R2, `BUILD-01`), runs each active configuration with a
   device in the pool **for every declared language (`en`, `pl`, ...)** on that
   device through `bench/` under `benchmark_protocol` (`warmup >= 3`,
   `measured >= 20`, 3 fresh processes aggregated by `median` for latency and
   `max` for memory/`ru_majflt`, inter-row cooldown + 1-item canary-throughput
   thermal-readiness gate within `±5%` of cold-nominal reference, wireless
   `devicectl` `systemCrashLogs` `.ips` fallback and on-device completion
   timestamp check, [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)),
   and writes one `HIST-01` entry per `(configuration × language)` row with its
   identity, language, `state_prefill_p95_ms`, `item_latency_p95_ms`,
   `item_latency_p99_ms`, `worst_case_3x313_pl_ms`, `TelemetrySink`
   `PhaseTimingsUs` (`tokenize_us`, `graph_bind_us`, `prefill_compute_us`,
   `state_copy_us`, `question_compute_us`, `readout_us`, `sync_us`),
   `cold_to_warm_ratio`, `ru_majflt`, `wired_memory_delta_mib` and
   `metal_gpu_execution_verified` (macOS Metal),
   `post_tokens_at_storage_char_limit`, `prompt_fit_headroom_tokens`,
   `post_token_allowance_headroom_tokens`, `model_load_ms`, `engine_peak_mib`,
   `certified_arena_mib`, `measured_residual_mib`, `tcb_headroom_mib`,
   `native_alloc_slope_kib_per_iter`, `native_alloc_jitter_kib`,
   `model05_max_abs_prob_diff`, `model05_max_abs_option_logit_diff`, measured
   commit, UTC time, and GPU type.
3. `cargo xtask perf-matrix compare`: compares each `(configuration × language)`
   row only with its own baseline (the last passing `main` record of the same
   entry, language, measured device and GPU type), **and** enforces the
   **dual-baseline slow-creep guard** ([ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md),
   fixed by [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)):
   (a) checks cumulative delta against the explicit `POL-01`-protected
   milestone `cumulative_anchor` tag/SHA (initialized at `ENG-05`, never
   auto-advancing on `REL-02` MINOR merges; returns `skipped_pre_anchor` when
   empty prior to `ENG-05` and hard-fails if empty from `ENG-05` onward) with
   per-metric drift limits (`+5%` latency, `+1.0 MiB` iOS / `+10.0 MiB` macOS
   RAM, `+25.0 ms` warm load), and
   (b) reports the reference delta against frozen R1 `B0` in every PR report
   and in `unpolar-performance`. Exits non-zero under the failure rules of gate
   `PERF-13` (including `prompt_fit_headroom_tokens < 0`,
   `post_token_allowance_headroom_tokens < 0`, `engine_peak_mib` over cap,
   `tcb_headroom_mib < 0` or `native_alloc_stability` breach under blocking
   gate `TCB-01`, cumulative drift breach, tail/fault cap breach, or
   `item_latency_p95_ms > workload_limits.item_latency_p95_max_ms`). Prints one
   row per `(configuration × language)` with unified verdict enum: `pass`,
   `regressed`, `cumulative-drift`, `over-budget`, `tcb-exceeded`, `missing`,
   `no-baseline`, `no-tolerance`, `reported` (for `optional`), `not measured`.
4. Copy the skill draft into `.agents/skills/engine-perf-matrix/` with
   `create-verification-skill`, point it at these commands and qualify it on
   the floor devices. Keep local `pre-push` fast (`check-config` + `BUILD-01` +
   `FORM-02`); run the full physical `perf-matrix run`/`compare` on `main`,
   `perf/*`, `bump/*`, nightly, release, and pre-`ENG-05` (`Stage: B
   (main/perf/*/bump/*) N R I`) so fanless MacBook Air M4 thermal cooldown does
   not stall routine feature pushes.
5. The device-lab workflow runs `run` and `compare` on `main`, `perf/*`,
   `bump/*`, nightly and release; the reports of `PERF-12` in
   `github.com/bajor/unpolar-performance` show one row per
   `(configuration × language)` and list `build-only` configurations as not
   measured.
6. CUDA configurations on RunPod (`linux-cuda`, `windows-cuda`) activate in
   **R4** card [ENG-R4-01](ENG-R4-01-windows-and-linux-cuda-full-builds.md)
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
   and does not block; a `build-only` or R4-deferred configuration is reported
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
