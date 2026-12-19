---
type: ADR
status: Proposed
amends: "0074 (records why the engine is modular: native builds for other platforms and many device classes; decision 6's per-configuration tracking becomes the performance matrix, gate PERF-13 and card PERF-R2-02), 0050 decision 3 (a runner in the inference repository may run its CUDA engine configurations on a pod, reported only, never deciding)"
---
# ADR-0076: The R2 engine is modular so it can be built natively for other platforms, and every configuration is guarded against regressions on the device pool

## Context

**[user requirement, 2026-12-18 UTC]** The owner stated why the R2 engine
is modular: the engine may later run on platforms other than Apple's, such
as Windows and Android, on many devices with different specifications, and
each platform should get a native build tuned to it. The owner also asked
for performance tests on the pool of devices the project has, with a list
of the supported device configurations, and for a verification skill that,
after a change, tests every configuration of every platform and checks that
no configuration got slower.

Facts:

1. [ADR-0074](0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md)
   builds each target from a profile of
   [`engine-build-config.example.yaml`](../specs/engine-build-config.example.yaml)
   (`ios-decision`, `macos-decision`, `macos-cpu-ref`, `windows-cuda`,
   `linux-cuda`), and records its reasons as multi-model BYOM, the
   tokenizer and kernel scope. It does not record platform portability as
   the reason **[verified in this repository]**.
2. ADR-0074 decision 6 and card
   [PERF-R2-01](../r2-delivery/tasks/PERF-R2-01-blocking-regression-gate.md)
   item 5 ask that each `(profile × backend × tokenizer)` configuration be
   tracked against its own baseline, but no gate enforces it, no card owns
   the list of configurations, and no skill runs them
   **[verified in this repository]**.
3. The project's device pool is the floor iPad (iPad Air M3, required), the
   floor iPhone (iPhone Air, optional) and the floor Mac (MacBook Air M4
   16 GB, required) of [section 29.5](../29-device-performance.md#295-device-coverage),
   plus rented RunPod GPU pods ([ADR-0050](0050-runpod-training-and-device-tests.md)).
   The pool holds no Windows machine, no Android device and no owned
   NVIDIA GPU **[verified in this repository]**.
4. The standard GitHub-hosted runners that build the CUDA profiles
   (`windows-latest`, `ubuntu-latest`) have no GPU, so they measure nothing
   about CUDA performance **[assumption: GPU runners are a separate class
   the project does not use]**.

## Decision

1. **Why the engine is modular [user requirement].** The engine is built
   so it can run on platforms beyond Apple's (Windows, Android, Linux) and
   on many device classes with different CPUs, GPUs and memory. Each
   platform and device class gets a native build from its own profile:
   its target triple, backend adapters, CPU features or GPU architectures,
   tokenizer engines and memory envelope. The `#![no_std]` core
   (`unpolar-core`, `unpolar-admission`) holds no platform code, so a new
   platform adds a profile, at most a backend adapter over an existing
   kernel library ([ADR-0075](0075-r2-before-the-talk-and-one-rust-engine.md)
   decision 3), and its devices in the pool; it never changes the core.
2. **Portability is a constraint of R2, not R2 scope [design choice].** R2
   ships the Apple app only (iOS, iPadOS, macOS). No Windows or Android
   product, profile or device purchase is part of R2. How one profile
   covers several device classes of one platform (one native build per
   class, or ggml's runtime choice among CPU variants) is decided when that
   platform is added, from measurements on its devices
   **[assumption: ggml's runtime CPU variant selection fits; unmeasured]**.
3. **The configuration matrix and the device pool [user requirement].**
   [`engine-perf-matrix.example.yaml`](../specs/engine-perf-matrix.example.yaml)
   lists the device pool and every supported engine configuration: one
   profile, backend, tokenizer engine, model and device. It is the one
   home of that list and of the regression tolerances; [section 29.5](../29-device-performance.md#295-device-coverage)
   stays the home of each device's identity, and the inference
   repository's `contract/profiles.yaml` the home of each profile's
   absolute engine caps ([section 29.3](../29-device-performance.md#293-budgets-and-hard-caps)).
   Each configuration is `required` (a run must exist and a regression
   fails; owned devices only), `optional` (recorded and reported, never
   blocking) or `build-only` (no device in the pool, so only `BUILD-01`
   applies). The mobile floor configuration runs on `floor-mobile`, either
   the floor iPad or the floor iPhone
   ([ADR-0065](0065-single-mobile-floor-device.md)); an extra run on the
   other one is the separate `optional` entry `floor-mobile-second`. Example: `windows-cuda` is `build-only` until a
   Windows machine with an NVIDIA GPU joins the pool.
4. **No configuration may regress: gate PERF-13 [user requirement].** Every
   engine change in `github.com/bajor/unpolar-inference` (the paths gate
   PERF-13 lists in [section 20.3](../20-enforcement.md#203-gate-catalog))
   runs every configuration of the matrix whose device is in the pool, and
   compares each with its own baseline only: the last passing `main` record
   of the same matrix entry, measured device and, on a GPU, GPU type. The
   matrix and the approved baselines are protected paths of the inference
   repository ([section 20.8](../20-enforcement.md#208-the-inference-repository)). A `required` configuration fails the change when it
   breaks its absolute cap, exceeds its `max_regression_pct` in latency,
   model load or engine peak, exceeds the MODEL-05 tolerance, has no run,
   has no approved baseline, or has a null tolerance. A slower
   configuration is never averaged away by faster ones. An `optional`
   configuration's regression is reported with its delta; a `build-only`
   or unrun configuration is reported as "not measured", never as passing.
5. **The `engine-perf-matrix` skill [user requirement].** The inference
   repository holds a local skill, `engine-perf-matrix`, that runs gate
   PERF-13 before pushing an engine change: it decides scope, builds every
   profile, runs every configuration on its device, compares each with its
   baseline and reports one row per configuration. Its draft is
   [`agents/unpolar-inference/.agents/skills/engine-perf-matrix/SKILL.md`](../../agents/unpolar-inference/.agents/skills/engine-perf-matrix/SKILL.md);
   card [PERF-R2-02](../r2-delivery/tasks/PERF-R2-02-engine-configuration-performance-matrix.md)
   qualifies it, together with the matrix and the `cargo xtask perf-matrix`
   commands. The device-lab workflow runs the same commands on `main`,
   `perf/*`, `bump/*`, nightly and release.
6. **Rented GPUs [design choice, amending ADR-0050 decision 3].**
   [ADR-0050](0050-runpod-training-and-device-tests.md) decision 3 puts the
   only pod runner in the training repository and lets it run only
   `local-training` and the study's evaluation. This ADR adds a second
   runner in the inference repository that runs only `cargo xtask
   perf-matrix` for CUDA configurations, under ADR-0050's other rules: an
   image pinned by digest, no user data and no write credential (decision
   4), and a run manifest that declares the GPU type and a GPU-hour budget
   the owner approved (decision 6). Following decision 5, a pod's result
   never decides: CUDA configurations on pods are `optional`. Their
   baseline is keyed by GPU type, so a run on another GPU type starts a new
   baseline instead of being compared. The agent never starts a pod without
   an approved budget.

Rejected:

- **One performance number per platform.** It hides a slower configuration
  behind a faster one on the same platform (for example, a tokenizer change
  that slows `ios-decision` while `macos-decision` gets faster).
- **Measuring only the floor devices.** The CUDA profiles would ship
  unmeasured with no record saying so.
- **A pod as a required device.** ADR-0050 decision 5: a release never
  depends on a third party's machine.
- **Simulating missing platforms on hosted runners.** A run without the
  target's hardware measures nothing about it.
- **Adding Windows or Android products to R2.** It enlarges R2 before the
  talk ([ADR-0075](0075-r2-before-the-talk-and-one-rust-engine.md)); the
  owner asked for the engine to be ready for them, not to ship them.

## Consequences

- [Section 20.3](../20-enforcement.md#203-gate-catalog) adds gate PERF-13
  (R2 only), which holds the list of engine paths; [section 29.5.1](../29-device-performance.md#2951-r2-engine-configurations-and-the-device-pool)
  states the matrix rules; [section 21.5](../21-skills.md#215-application-specific-skills-monorepo-only)
  lists the skill.
- The [R2 backlog](../r2-delivery/README.md) adds card PERF-R2-02 after
  ENG-04 and PERF-R2-01; ENG-05 waits for it, so llama.cpp is replaced only
  with every configuration measured. ENG-04 and ANE-01 add their
  configurations to the matrix. PERF-R2-01 keeps the product's PERF-09 and
  `perf-check`; its Deliver item 5, which carried ADR-0074 decision 6, moves
  to PERF-R2-02.
- `github.com/bajor/unpolar-performance` reports one row per configuration
  (PERF-12, HIST-01), and shows `build-only` configurations as not measured.
- **Risk [assumption].** A platform without an owned device in the pool has
  no blocking measurement; adding the platform as a product requires its devices
  in the pool first ([section 18](../18-risks-and-unknowns.md)).
- **Risk [assumption].** Running every configuration on every engine change
  costs device-lab time; the cost is unmeasured until PERF-R2-02 runs.

## Verification

`verify-unpolar-architecture` on this repository; PERF-R2-02's acceptance:
a seeded slowdown in one configuration fails PERF-13 while every other
configuration passes, a missing required run fails, and a `build-only`
configuration is reported as not measured.
