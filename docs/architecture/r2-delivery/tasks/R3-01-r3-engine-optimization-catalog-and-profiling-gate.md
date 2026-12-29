---
type: Issue
id: "R3-01"
trail: R3-CORE
release: R3
repository: github.com/bajor/unpolar-architecture
depends_on: ["REL-R2-01", "R3-00b"]
owner_gate: true
execution_host: "floor-mac"
required_devices: ["floor-mac", "floor-mobile", "linux-opt-host"]
status: Deferred
---
# R3-01. R3 Apple-first engine optimization catalog freeze, post-R2 profiling, future cross-platform compatibility rules, and `OPT-01` prioritization gate

**[user requirement, 2026-12-27 UTC; swapped to R3 Apple-first by [ADR-0095](../../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md); HARD R3 PRE-IMPLEMENTATION DESIGN & CATALOG GATE; [ADR-0091](../../adr/0091-r4-engine-optimization-from-open-source-catalog-and-release-shift.md)]**
No R3 implementation card (`R3-02`..`R3-08`) may start until this catalog audit,
post-R2 Apple profiling baseline, future cross-platform compatibility contract,
and prioritized optimization plan are completed and explicitly approved by the
product owner.

## Read first

- [ADR-0091](../../adr/0091-r4-engine-optimization-from-open-source-catalog-and-release-shift.md),
  [ADR-0094](../../adr/0094-r2-autonomous-perf-hillclimbing-guardrails-and-r4-linux-multitrack-factory.md),
  and [ADR-0095](../../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md)
- [Task R3-00a](R3-00a-r3-linux-multitrack-supervisor-and-host-provisioning.md)
  and [Task R3-00b](R3-00b-r3-osie-pre-triage-and-parallel-analysis-completion.md)
- [`opt-trial-guard.example.yaml`](../../specs/opt-trial-guard.example.yaml)
  and [`device-reachability.example.yaml`](../../specs/device-reachability.example.yaml)
- [Section 38: R3 Apple-First Engine Optimization Program](../../38-r4-engine-optimization.md)
- [Section 34: Inference optimization program](../../34-inference-optimization.md)
- [Gate catalog (`OPT-01`, `OPT-GUARD-01`, `DEV-REACH-01`, `CLASS-01`, `PERF-13`, `MODEL-05`, `TCB-01`, `MOD-01`, `BUILD-01`, `LIC-01`)](../../20-enforcement.md#203-gate-catalog)
- [`github.com/bajor/open-source-inference-engines`](https://github.com/bajor/open-source-inference-engines) (`analyses/unpolar.toml`, `analyses/README.md`)

## Deliver

1. **Frozen snapshot & strict `unpolar`-chance filtering of `github.com/bajor/open-source-inference-engines`:**
   - Pin the completed `main` commit SHA of `open-source-inference-engines`
     produced by `R3-00b` (after pre-triage and `N = 4` parallel analysis
     completion of all relevant remaining engines beyond `8f4d729`'s `19`
     engines / `179` techniques).
   - Classify every entry in `analyses/unpolar.toml` into:
     (a) already adopted or superseded in R1–R2 (`O01`–`O15`, `ENG-*`),
     (b) out of scope (excluded `Hexagon` NPU / `OpenCL`-Adreno / `WebGPU` /
     `WASM` backends and excluded OS/browser targets; R5 Core ML ANE; R6
     CUDA/HIP/SYCL),
     (c) **deferred to R4 `R4-05`** (Windows/Linux Vulkan `coopmat` / pipeline
     cache and Android `arm64`-specific CPU tuning — preserved as tagged R4
     candidates so zero analysis work is lost),
     (d) rejected at triage as low-chance / non-applicable for `unpolar`'s
     batch-1 `qwen35` 24-layer short-prefill decision workload (with explicit
     rationale so dead ends are not retried), or
     (e) **active R3 Apple-first + portable CPU trial candidate**
     (`OPT-R3-<nnn>`) with a realistic chance of beating noise on
     `unpolar-inference` (`iOS/iPadOS` ARM64 CPU + `macOS` Metal/CPU), mapped
     to exactly one implementation workstream (`R3-02`..`R3-06`), tagged with
     its **disjoint crate/file ownership set** (so `next-ticket-r3` dispatches
     up to `N = 3` conflict-free parallel worktrees on `linux-opt-host`), and
     verified for license compatibility (`LIC-01`).
2. **Post-R2 Apple profiling baseline (M1–M6 & `PhaseTimingsUs`) + `linux-opt-host` screening baseline:**
   - Run `DEV-REACH-01` preflight and consolidate the frozen post-R2 `PERF-13`
     profile (`M1`–`M6`, dev-only `--features dev-telemetry` `PhaseTimingsUs`
     7-phase breakdown, `ru_majflt`, `cold_to_warm_ratio`, explicitly capturing
     what R2 `O12a`–`O12d` already adopted or rejected so R3 never duplicates
     R2 trials) on owned Apple floor devices (`floor-mobile` `iPad Air M3`,
     `floor-mac` `Mac16,12`, plus optional `floor-iphone` if paired) **plus**
     the initial `opt/linux-frontier` CPU screening baseline on
     `linux-opt-host` (Ryzen 5 2600X under `bench-lock`) so R3 candidates are
     ranked by real measured Apple bottlenecks, not assumptions.
3. **Linux-vs-Mac host split & architectural cross-platform hygiene (`DEV-REACH-01`, `MOD-01`, `BUILD-01`, `OPT-01`, ADR-0095):**
   - Lock the R3 host assignment enforced by `DEV-REACH-01` (`wrong_execution_host`
     fail-closed): Linux development & screening tickets (`R3-02`..`R3-05`) run
     on `linux-opt-host` (`execution_host: linux-opt-host`, producing
     `opt/linux-frontier`), while Apple Metal (`R3-06`) and authoritative
     physical verification/promotion (`R3-07b`, `R3-08`) run on `floor-mac`
     (`execution_host: floor-mac`, verifying `floor-mobile` `iPad Air M3`
     reachability from the Mac).
   - **Zero Windows or Android variants are built or tested in R3:** preserve
     future cross-platform compatibility architecturally via `x86_64-unknown-linux-gnu`
     compile/test/`MODEL-05` checks (already running on `linux-opt-host`),
     `MOD-01` (zero Apple-only `Metal`/`Accelerate`/`Foundation`/Darwin leakage
     into `unpolar-core`, `unpolar-admission`, `unpolar-arena`,
     `unpolar-tokenizer`, `unpolar-ggml-runtime`, or `unpolar-ffi` ABI), and
     parameterized `Alignment::Page16K` / `Page4K` (zero hardcoded `4096` or
     `16384` constants in shared code). Windows and Android builds, variants,
     and optimizations stay strictly in R4 (`R4-01`..`R4-08`).
4. **Prioritized candidate matrix & patch/kernel governance decision:**
   - Rank active candidates for `R3-02`..`R3-06` strictly along the **4-Pillar
     North Star** of [section 38.1.1](../../38-r4-engine-optimization.md#3811-r3-north-star-ranked-4-pillar-priority-order-and-open-source-inference-engines-filter-playbook)
     (**Pillar 1 `R3-02`** CPU `Q8_0` GEMM / `25.6 MiB` BLAS scratch ->
     **Pillar 2 `R3-03`** 18-layer Gated DeltaNet CPU prefill -> **Pillar 3
     `R3-06`** macOS Metal -> **Pillar 4 `R3-04`/`R3-05`** zero-drift RAM +
     P-core thermal/energy) by expected Amdahl speedup
     (`Σ share × (1 − 1 / speedup)`), iOS `124 MiB` / `< 115 MiB` `078p`
     memory headroom impact (`M2`/`TCB-01`), and numerical drift risk
     (`MODEL-05 <= 0.01`, `CLASS-01` same-model EN+PL parity via
     `verify-engine-classification`), explicitly dropping autoregressive
     decode-only, MoE, and sub-4-bit CPU-hostile techniques.
   - Record an explicit owner decision (and ADR amendment if needed) on whether
     R3 stays within `BUILD-01`'s `max_active_patches: 5` cap on `ggml` or
     raises the cap / admits MIT/Apache-2.0 kernel implementations inside
     `crates/backend-ggml-*` while preserving `MOD-01` and `POL-01`.
   - Finalize the R3 candidate table in
     [section 38](../../38-r4-engine-optimization.md) and confirm the `OPT-01`
     verification checklist for `R3-02`..`R3-08`.

## Verification and acceptance

- Every active R3 candidate traces to a pinned `open-source-inference-engines`
  commit SHA and technique heading with verified license compatibility.
- Post-R2 Apple baseline profiles (`floor-mobile`, `floor-mac`) and initial
  `linux-opt-host` screening baseline exist and passed `DEV-REACH-01`.
- Owner explicitly approves the prioritized R3 matrix, future cross-platform
  compatibility checklist, and patch/kernel policy.
- `verify_architecture.py all` and `verify_performance_sync.py all` pass.

## Stop conditions

Do not start before `REL-R2-01` and `R3-00b` are `Done`. Do not start
`R3-02`..`R3-08` without explicit owner approval of `R3-01`. Zero R4
multi-platform Chrome/Firefox/Android companion packaging, R5 BYOM/ANE/imported
sites, training, collection, or paid-feature scope may enter R3.
