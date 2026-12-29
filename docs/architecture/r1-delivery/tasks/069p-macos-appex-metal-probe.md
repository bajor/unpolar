---
id: "069p"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: ["017a", "066k", "066i"]
owner_gate: false
owner_approved_at: 2026-12-27
status: Done
completed_at: 2026-12-27
completed_commit: 019cafc606ea044a5c401f35b7902e89f03e7d44
completed_ref: https://entire.com/gh/bajor/-/trails/241/changes/unpolar-inference/30
---
# 069p. Sandboxed macOS XPC / `.appex` Metal residency-set and GPU-signal probe

**[design choice; owner approved 2026-12-27 UTC]** Measure `MTLResidencySet` wired-memory behavior,
`TASK_POWER_INFO_V2` GPU utilization reporting, `NSXPCConnection` App Sandbox
wiring, and `newLibraryWithSource:` shader compilation inside a real sandboxed
macOS XPC service invoked by `.appex` on `floor-mac` (`Mac16,12`) before
building `069` and qualifying `078` / `072m`, eliminating the macOS
`[assumption]` walls in
[section 30.4](../../30-inference-placement.md#the-metal-build-in-the-safari-handler)
and [ADR-0072](../../adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md).

## Read first

- [Agent protocol](../agent-protocol.md)
- [Task 017a](017a-device-lab-readiness.md) (floor-mac signing and Safari readiness)
- [Task 066k](066k-inference-contract-verification-skill.md) and
  [Task 066i](066i-inference-performance-sync-skill.md) (extending `066c` with pre-push anti-drift gates)
- [The llama.cpp build is part of the envelope](../../30-inference-placement.md#the-llamacpp-build-is-part-of-the-envelope)
- [The Metal build in the Safari handler](../../30-inference-placement.md#the-metal-build-in-the-safari-handler)

## Deliver

1. Build a minimal sandboxed macOS Safari extension + persistent XPC service probe (`com.apple.security.app-sandbox = true`)
   signed with the owner's `Mac Development` provisioning profile and manually
   enabled in Safari on `floor-mac` (`Mac16,12`, prerequisite matching `017a` /
   `M-2026-11-26-section-33-not-run`), linking `llama.cpp b12110` (`GGML_METAL=ON`,
   `GGML_METAL_EMBED_LIBRARY=ON`) against digest-pinned stock `pico` (`774.23 MiB`)
   on `floor-mac`, including a minimal `fetch-model` helper for digest-pinned stock `pico`
   (`Remek/basal-omni-pico` `f5984597` + `Remek/basal-omni-pico-GGUF`
   `f13a8cd5`, reused by `069`) and an isolated probe build toggle
   (`ggml-metal-device.m` residency-set opt-out in the probe harness only) so
   `069` knows whether to bake that opt-out and/or Plan B precompiled shaders
   (`newLibraryWithData:`) into the shipped `macos-arm64` XCFramework.
   Compare `model_params.devices = [metal, NULL]` (explicit Metal device) vs.
   `devices = NULL` with `n_gpu_layers = -1` on Qwen3.5 Gated DeltaNet /
   embedding graphs so `069` knows whether strict `[metal]` succeeds without
   CPU fallback.
2. Measure and record in a dated measurement report under
   `github.com/bajor/unpolar-inference` (`docs/measurements/`):
   - **`host_statistics64` wired pages delta** before load, after first decode,
     and 200 s after last decode comparing default `MTLResidencySet` vs.
     disabled residency-set pinning (choosing whether `069` applies the
     deterministic `ggml-metal-device.m` residency-set opt-out patch/flag if
     wired delta exceeds the `272.29 MiB` steady ledger budget).
   - **Per-process GPU execution signal (`PERF-08`)** comparing
     `task_info(TASK_POWER_INFO_V2)` (`gpu_energy.task_gpu_utilisation`) during
     decode vs. idle, and falling back deterministically to
     `MTLCommandBuffer.GPUStartTime` / `GPUEndTime` (> 0 per decode, 0 while
     idle) if `TASK_POWER_INFO_V2` reads `0` inside the sandboxed `.appex`.
   - **Shader compilation (`newLibraryWithSource:`)** inside the sandboxed
     `.appex` and warm restart latency (`< 500 ms`), determining whether `069`
     needs Plan B precompiled Metal bytecode (`newLibraryWithData:`) baked into
     the `macos-arm64` XCFramework.

## Inline behavioral tests (`@task-069p`, `@REQ-EFFICIENCY`, `@device`)

- **B1 (Sandboxed `.appex` wired-memory & shader probe):** On `floor-mac`, the
  sandboxed `.appex` probe records `host_statistics64` wired-page deltas (default
  vs. opt-out when needed) and `newLibraryWithSource:` cold/warm timings (`@device`).
- **B2 (Deterministic `PERF-08` GPU signal selection):** The probe verifies
  whether `TASK_POWER_INFO_V2` rises during Metal decode vs. idle and explicitly
  selects `MTLCommandBuffer.GPUStartTime`/`GPUEndTime` as the deterministic
  `PERF-08` signal if `TASK_POWER_INFO_V2` is zero (`@device`).
- **A1 (Decision handoff artifact):** A machine-readable probe report with
  exact SHA, hardware model, OS build, wired-memory verdict, and GPU-signal
  verdict is committed in `github.com/bajor/unpolar-inference` for `069` and `078`.

## Seeded deviations

- Record an unsandboxed CLI run instead of a sandboxed macOS `.appex`: **B1**
  fails.
- Report `PERF-08` passing when both `TASK_POWER_INFO_V2` and
  `MTLCommandBuffer` GPU timings read zero: **B2** fails.

## Stop conditions

Never raise the `730 MiB` Mac XPC service cap or bypass `PERF-08`. If local `floor-mac`
is offline, stop and record the blocker.

## Acceptance

`069` and `078` have an observed sandboxed macOS `.appex` verdict deciding
`MTLResidencySet` opt-out, `PERF-08` GPU-signal choice, and shader-compile
behavior on `floor-mac`.
