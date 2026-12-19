---
type: Issue
id: "PERF-R2-02"
trail: R2
repository: github.com/bajor/unpolar-inference
depends_on: ["ENG-04", "PERF-R2-01"]
owner_gate: false
status: Deferred
tier: Free
release: R2
---
# PERF-R2-02. Engine configuration matrix, device pool and the `engine-perf-matrix` skill (PERF-13)

**[user requirement, 2026-12-18 UTC]** The engine is modular so it can be
built natively for other platforms and device classes, and no configuration
may get slower after a change. This card makes the list of supported
configurations executable on the device pool and blocks a change that
regresses any `required` one of them
([ADR-0076](../../adr/0076-r2-engine-platforms-and-per-configuration-performance-matrix.md)).

## Read first

- [ADR-0076](../../adr/0076-r2-engine-platforms-and-per-configuration-performance-matrix.md)
  and [ADR-0074](../../adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md)
- [`engine-perf-matrix.example.yaml`](../../specs/engine-perf-matrix.example.yaml)
  and [`engine-build-config.example.yaml`](../../specs/engine-build-config.example.yaml)
- [Section 29.5.1](../../29-device-performance.md#2951-r2-engine-configurations-and-the-device-pool)
  and [section 29.8](../../29-device-performance.md#298-validation-protocol-and-pass-or-fail)
- Gate PERF-13 in [section 20.3](../../20-enforcement.md#203-gate-catalog)
- [ENG-04](ENG-04-pluggable-backend-adapters-apple-and-cuda.md) and
  [PERF-R2-01](PERF-R2-01-blocking-regression-gate.md)
- Skill draft [`engine-perf-matrix`](../../../agents/unpolar-inference/.agents/skills/engine-perf-matrix/SKILL.md)

## Deliver

1. `engine-perf-matrix.yaml` in the inference repository, from the example:
   the device pool, the `max_regression_pct` per metric and one entry per
   configuration (profile, backend, tokenizer engine, model, device,
   `run`). `cargo xtask check-config` rejects an entry whose profile,
   backend or tokenizer is not in `engine-build-config.yaml`, two entries
   with the same identity, and a `required` entry whose device is not an
   owned device of the pool. Absolute caps are read from
   `contract/profiles.yaml` under the same profile name. Before this card
   is Done, the owner sets each `max_regression_pct` from a measured noise
   band (repeated runs of an unchanged build on each `required`
   configuration, recorded under `docs/measurements/`); while one is null,
   PERF-13 fails every `required` configuration as `no-tolerance`. The
   matrix and the approved baselines become protected paths (section 20.8).
2. `cargo xtask perf-matrix run`: builds every profile (BUILD-01), runs each
   configuration with a device in the pool on that device through `bench/`
   under the section 29.8 protocol (fresh process, kernel peak, 3
   completions), and writes one HIST-01 entry per configuration with its
   identity, the measured commit, the UTC time and, on a GPU, the GPU type.
3. `cargo xtask perf-matrix compare`: compares each configuration only with
   its own baseline (the last passing `main` record of the same entry,
   measured device and GPU type)
   and exits non-zero under the failure rules of gate PERF-13. It prints one
   row per configuration: identity, measured device, each metric, baseline,
   delta and verdict (`pass`, `regressed`, `over-budget`, `missing`,
   `no-baseline`, `no-tolerance`, `reported` for an `optional` row,
   `not measured`).
4. Copy the skill draft into `.agents/skills/engine-perf-matrix/` with
   `create-verification-skill`, point it at these commands and qualify it
   on the floor devices.
5. The device-lab workflow runs `run` and `compare` on `main`, `perf/*`,
   `bump/*`, nightly and release; the reports of PERF-12 in
   `github.com/bajor/unpolar-performance` show one row per configuration
   and list `build-only` configurations as not measured.
6. CUDA configurations on RunPod run through a runner in this repository
   that runs only `cargo xtask perf-matrix` (ADR-0050 decision 3 as amended
   by ADR-0076) under ADR-0050 decisions 4 and 6 (image pinned by digest, no
   user data or write credential, a run manifest with GPU type and an
   owner-approved GPU-hour budget); their rows are `optional`.
7. Native tests (`@task-PERF-R2-02`) on recorded fixtures: a seeded
   slowdown past `max_regression_pct` in one `required` configuration fails
   while every other configuration passes; a missing `required` run, a
   `required` configuration without an approved baseline and a null
   tolerance each fail; a configuration compared with another
   configuration's baseline fails; a `floor-iphone` run satisfies the
   `floor-mobile` row and an extra `floor-ipad` run then fills
   `floor-mobile-second` with its own baseline; a regression in an `optional` row is reported and
   does not fail; a `build-only` configuration is reported as not measured
   and does not pass; a run on a new GPU type starts a new baseline.

## Stop conditions

Do not start before ENG-04 builds every profile and PERF-R2-01 merges. Never
raise a budget, a `max_regression_pct` or a tolerance to make a
configuration pass, never overwrite a baseline with a failing run, and never
start a RunPod pod without an owner-approved GPU-hour budget
([ADR-0050](../../adr/0050-runpod-training-and-device-tests.md)). A
baseline for a new configuration needs the owner's approval (POL-01).

## Acceptance

Every configuration of the matrix with a device in the pool is measured by
one command and compared with its own baseline; the seeded tests of item 7
pass; the skill is qualified; ENG-05 can rely on PERF-13 for every
configuration.
