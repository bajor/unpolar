---
type: Issue
id: "R4-05"
trail: R4-PLAT
release: R4
repository: github.com/bajor/unpolar-inference
depends_on: ["R4-02", "R4-06"]
owner_gate: false
execution_host: "any_with_bridge"
required_devices: ["linux-opt-host", "floor-windows", "floor-linux", "floor-android", "floor-mac", "floor-mobile"]
status: Deferred
---
# R4-05. Windows 11 & Linux Vulkan backend optimizations (`coopmat`, pipeline cache) and Android `arm64` CPU optimization pass

**[user requirement, 2026-12-27 UTC; moved to R4 multi-platform optimization pass by [ADR-0095](../../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md); Deferred to R4; [ADR-0091](../../adr/0091-r4-engine-optimization-from-open-source-catalog-and-release-shift.md), [ADR-0094](../../adr/0094-r2-autonomous-perf-hillclimbing-guardrails-and-r4-linux-multitrack-factory.md)]**
Optimize the newly introduced R4 targets — `backend-ggml-vulkan` on
`Windows 11 x64` and `Linux x86_64` (covering both no-dGPU iGPU laptops and
optional dGPUs) AND `android-decision` `arm64` CPU (when admitted by `R4-01`) —
using the Vulkan and Android-specific techniques deferred from `R3-01`'s
completed `github.com/bajor/open-source-inference-engines` catalog, screened on
`linux-opt-host` (`RTX 2060` Vulkan 1.3 `coopmat1` under `vulkan-lock`),
promoted via `promote/r4-<YYYY-MM-DD> -> main` after physical `DEV-REACH-01` +
`PERF-13` verification across `floor-windows`, `floor-linux`, `floor-android`
(if admitted), and zero-regression Apple guard (`floor-mac`, `floor-mobile`),
with full 3-repo documentation.

**Host split & non-blocking Android deferral rule:** Vulkan trial screening runs
on `linux-opt-host` (`RTX 2060` under `vulkan-lock` onto `opt/linux-frontier`),
while authoritative promotion (`promote/r4-<YYYY-MM-DD> -> main`) runs across
`floor-windows`, `floor-linux`, admitted `floor-android`, and Apple
`floor-mac` + `floor-mobile` (`execution_host: "any_with_bridge"` via
`DEV-REACH-01`). If the owner explicitly deferred Android in `R4-01`, `R4-01`
removes `"R4-06"` from `R4-05`'s `depends_on` AND removes `"floor-android"`
from `R4-05`'s `required_devices` (with `DEV-REACH-01` additionally honoring
`optional_if_r4_01_deferred: true`), so `R4-05` executes the Windows 11 & Linux
Vulkan optimization pass cleanly without delay.

## Read first

- [Task R4-01](R4-01-r4-cross-platform-browser-limits-and-hardware-floor-study.md),
  [Task R4-02](R4-02-r4-windows-linux-native-engine-builds.md), and
  [Task R4-06](R4-06-r4-android-arm64-engine-profile.md)
- [Section 38](../../38-r4-engine-optimization.md) and
  [Section 37](../../37-cross-platform-and-browser-limits.md)
- [`opt-trial-guard.example.yaml`](../../specs/opt-trial-guard.example.yaml)
  and [`device-reachability.example.yaml`](../../specs/device-reachability.example.yaml)
- [Gate catalog (`OPT-01`, `OPT-GUARD-01`, `DEV-REACH-01`, `CLASS-01`, `PERF-13`, `PLAT-01`, `MODEL-05`, `MOD-01`, `BUILD-01`)](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. **Persistent on-disk Vulkan pipeline cache & fast cold start:**
   - Implement and measure persistent SPIR-V / Vulkan pipeline caching on disk
     plus reduced upload copies (`ExecuTorch T47`, `uzu T59`, `crabml T15`,
     `LiteRT-LM T5`), cutting cold-start first-item latency (`model_load_cold_ms`
     and `cold_to_warm_ratio`) for `unpolar-host` on `floor-windows` and
     `floor-linux`.
2. **Vulkan host submission overhead, push constants & timeline semaphores:**
   - Benchmark lighter Vulkan barriers, push constants, timeline semaphores,
     and watchdog-safe work splitting (`llama.cpp T59`, `uzu T59`, `crabml T15`,
     `MNN T21`), measuring end-to-end `unpolar-host` latency and RSS on iGPU
     laptops without dedicated GPUs.
3. **Vulkan cooperative matrix (`coopmat1`/`coopmat2`) & W8A8/int8 kernels:**
   - Benchmark Vulkan `coopmat1`/`coopmat2` and int8/W8A8 GEMM + FlashAttention
     (`llama.cpp T60`, `MNN T21`) screened on `linux-opt-host` (`RTX 2060`
     under exclusive `vulkan-lock`, `< 4.5 GiB` VRAM cap) with runtime Vulkan
     device capability detection so older no-dGPU iGPUs fall back cleanly to
     standard SPIR-V shaders or `backend-ggml-cpu`.
4. **Android `arm64` CPU optimization pass (when Android is admitted by `R4-01`):**
   - Benchmark OSIE Android `arm64` CPU candidates (big-core affinity, `n_ubatch`
     and `Q8_0`/int8 tile tuning under `16 KiB` pages, cold-start mmap
     read-ahead) on physical `floor-android` under `DEV-REACH-01`, confirming
     `<= 5 s` p95 EN+PL latency, thermal stability, LMK headroom, and
     `MODEL-05 <= 0.01`.
5. **Parallel trial execution (`OPT-GUARD-01` + `DEV-REACH-01`), `promote/r4-<YYYY-MM-DD> -> main` & 3-repo docs:**
   - Execute each `OPT-R4-<nnn>` candidate in an isolated `git worktree`
     (primary crate scope: `crates/backend-ggml-vulkan` / Android CPU profile
     hooks) via `opt-hillclimb` and `cargo xtask opt-trial`, screening on
     `linux-opt-host` (`opt/linux-frontier`) and promoting onto `main` via
     `promote/r4-<YYYY-MM-DD>` strictly after `DEV-REACH-01` and physical
     `PERF-13` verification on `floor-windows`, `floor-linux`, `floor-android`
     (when admitted), AND zero-regression Apple verification (`floor-mac`,
     `floor-mobile` + `078p`), archiving dated rejection records and updating
     all three repositories (`unpolar-inference`, `unpolar-architecture`,
     `unpolar-performance`).

## Verification and acceptance

- Every adopted Vulkan and Android optimization passes `DEV-REACH-01`,
  `OPT-01`, `OPT-GUARD-01`, `CLASS-01` (`cross_backend` parity with `0` flips
  outside the `0.01` threshold band on declared R1 models against frozen
  `b12110` references), `PERF-13` across all `R4-01`-admitted Windows,
  Linux, Android, and Apple floor devices (zero Apple regressions), `MODEL-05`
  (`<= 0.01` drift), `MOD-01`, `BUILD-01`, and `PLAT-01`.
- Rejected candidates retain dated measurement records.

## Stop conditions

Do not start before `R4-02` and (unless Android is owner-deferred in `R4-01`)
`R4-06` are `Done`. If `R4-01`/`R4-02` shipped strictly `backend-ggml-cpu`
without `backend-ggml-vulkan` on Windows and/or Linux, do not silently
introduce a new GPU backend here: either record an explicit owner-approved
decision in `R4-01` authorizing Vulkan backend activation as part of `R4-05`
or close the unaffected Vulkan rows as `not-applicable (CPU-only in R4)` with
a dated decision record. Do not add Android Vulkan, Hexagon, OpenCL, WebGPU,
SYCL, or CUDA backends in R4 (Android stays `arm64` CPU-only in R4 per
[ADR-0093](../../adr/0093-r3-add-firefox-desktop-and-android-companion.md);
CUDA stays in R6 `ENG-R6-01`).
