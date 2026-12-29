---
id: "069"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: ["066a", "066l", "069p"]
status: Done
completed_at: 2026-12-27
completed_commit: "6d671aa96ad6ba42b4b77bd393e12a58321e7d81"
completed_ref: "https://entire.com/gh/bajor/-/trails/245/changes/unpolar-inference/31"
---
# 069. Pin the llama.cpp build and the runtime envelope

**[design choice]** Most of the handler footprint is decided by the build, so the build is part of the envelope and of the artifact identity.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Release scope](../../25-roadmap.md#254-releases-after-bootstrap) and [ADR-0034](../../adr/0034-inference-ships-in-r1.md)
- [The llama.cpp build is part of the envelope](../../30-inference-placement.md#the-llamacpp-build-is-part-of-the-envelope)
- [PERF-08 in the gate catalog](../../20-enforcement.md#203-gate-catalog)
- [M-2026-11-24](../../measurements/2026-11-24-decision-runtime-spike/index.md)

## Deliver

1. Build the pinned llama.cpp release from source, with Accelerate BLAS on,
   as the **two** static XCFrameworks with distinct Clang module names of
   [the build table](../../30-inference-placement.md#the-llamacpp-build-is-part-of-the-envelope):
   `LlamaRuntime.xcframework` (`module LlamaRuntime`, bundling 3 slices:
   `ios-arm64` and `ios-arm64-simulator` with `GGML_METAL=OFF` set explicitly,
   plus `macos-arm64` with `GGML_METAL=ON` and `GGML_METAL_EMBED_LIBRARY=ON`)
   and `LlamaReference.xcframework` (`module LlamaReference`, 1 slice:
   `macos-arm64` CPU reference with `GGML_METAL=OFF` that only `decisions-reference`
   and `bench/` link, avoiding Clang module redefinition in SwiftPM,
   [ADR-0037](../../adr/0037-inference-repository.md) decision 2). Link
   `LlamaRuntime.xcframework` into `BasalRuntime` with conditional
   `linkerSettings` (`.linkedFramework("Accelerate")`, `.linkedLibrary("c++")`,
   and `.linkedFramework("Metal", .when(platforms: [.macOS]))`),
   include `PrivacyInfo.xcprivacy` (`C617.1`, `35F9.1`) in `DecisionKit`, and
   record every binary's digest, across all **4 slices**, in
   `contract/profiles.yaml` beside the tag. Never commit compiled XCFrameworks
   to git (`HYG-01`); whenever the pinned `llama.cpp` revision or build flags
   change, zip both XCFrameworks (`LlamaRuntime.xcframework.zip` and
   `LlamaReference.xcframework.zip`), compute their SHA-256 checksums, publish
   them to `github.com/bajor/unpolar-inference` under a dedicated
   build tag `llamacpp-<upstream-tag>-<flags-hash>` via `gh release create`
   (never `--draft`, because unauthenticated SwiftPM `.binaryTarget(url:)` on
   hosted `macos-26` returns `404` for drafts; if a PR retry changes the
   archive for the same `<flags-hash>`, always increment a monotonic `-r2` /
   `-r3` tag suffix and update `checksum:` rather than moving or deleting an
   existing tag),
   and commit the immutable `.binaryTarget(url:, checksum:)` entries in
   `Package.swift` before merging to `main` (supporting
   `UNPOLAR_LOCAL_XCFRAMEWORK=1` strictly for local CLI `swift build` /
   `swift test` iteration before release upload — `xcodebuild` always resolves
   the committed `.binaryTarget` URL/checksum,
   [ADR-0067](../../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md)).
   If `069p`'s sandboxed macOS XPC / `.appex` probe showed `MTLResidencySet` wired
   memory exceeds the `272.29 MiB` steady ledger budget, `newLibraryWithSource:`
   fails/exceeds `< 500 ms` warm restart inside the sandbox, or
   `TASK_POWER_INFO_V2` reads `0` inside `.appex` requiring the
   `MTLCommandBuffer.GPUStartTime`/`GPUEndTime` fallback, bake the
   deterministic build-time `ggml-metal-device.m` residency-set opt-out
   patch/flag, Plan B precompiled Metal bytecode (`newLibraryWithData:` C
   byte array, zero `.metallib` file), and/or a bench-only `ggml-metal` C
   getter exposing `MTLCommandBuffer.GPUStartTime`/`GPUEndTime` into the
   `macos-arm64` slice here before freezing and publishing the XCFramework.
2. Build the typed `RuntimeSettings` per profile only from the envelope:
   `load_mode`, `use_extra_bufts`, `kv_unified`, `flash_attn_type: disabled`,
   `lazy_mode: "off"`, `n_ctx`, `n_batch`, `n_ubatch`,
   `n_seq_max`, `n_outputs_max`, `n_rs_seq`, threads, a
   `llama_model_params.progress_callback` monotonic-deadline cancellation hook
   (so `072a`'s ~3 s synchronous iOS `Warmup` can abort cleanly before
   `completeRequest`), and one sequence per
   `llama_decode`, and on the Mac the `gpu_offload` block: strict `[metal, NULL]`
   (or `devices = NULL` with `n_gpu_layers` -1 and `cb_eval` placement
   verification only if `069p` proves Qwen3.5 requires CPU op fallback), `n_gpu_layers` -1,
   `split_mode` none, `main_gpu` 0, `offload_kqv` and `op_offload` on. Route
   host-side `ios-decision` `decisions check` and `TOK-01` (`llama_tokenize`)
   checks on headless `macos-26` through Metal-free `decisions-reference`
   (`LlamaReference.xcframework`, `GGML_METAL=OFF`) so CI never initializes Metal.
   Before task `078` qualifies the measured values in
   `contract/profiles.yaml`, support a `pre-qualification` /
   `ExperimentalEnvelopeOverride` mode strictly scoped to `decisions serve`
   (`067`) and `bench/` (`O01`/`O05`/`O10`/`O11`, flagged `experiment: true`
   on `perf/*` branches) — never exposed in production `DecisionKit`.
   Also reuse/expose `069p`'s read-only `fetch-model` helper for digest-pinned stock
   `pico` (`Remek/basal-omni-pico` `f5984597` + `Remek/basal-omni-pico-GGUF`
   `f13a8cd5`) so `067` and `068` run without waiting on `071`.
3. Report the registered backends at start-up so a build can be checked, not
   only a setting.
4. Add the no-Metal linkage check for the iOS slices and bundles (`nm`,
   `otool -L`, no `.metallib`) with its negative control on the Mac slice, and
   the `cb_eval` placement probe (plus bench-only `MTLCommandBuffer.GPUStartTime`/`GPUEndTime`
   C getter if selected by `069p`) that `bench/` installs for the GPU-execution
   check of section 30.4.

## Verification and evidence

PERF-08 rejects Metal linkage or a registered GPU backend on iOS, a Mac `RuntimeSettings` that leaves a layer or the KV cache off the Metal device, a `load_mode` other than mmap, `use_extra_bufts` on, `n_rs_seq` other than 0, `n_outputs_max` below `n_seq_max`, more than one sequence per decode, and any shape outside the envelope. A binary whose digest differs from the envelope fails. GPU execution on the Mac is proved in the handler by task 078, not here.

## Stop conditions

Do not use a prebuilt XCFramework for an extension target: **[measured]** on iOS its Metal backend charges `70.6–72.5 MiB` of the `124 MiB` cap and no run-time setting removes it, and on the Mac it runs only part of the graph on Metal and has no digest of this repository's flags. Do not let the Mac fall back to the CPU reference when the Metal device is missing: fail the load.

## Acceptance

DecisionKit links the Metal-free runtime on iPhone and iPad and the Metal runtime on the Mac, both of the pinned release, the contract names the digest of every slice and of the CPU reference, and PERF-08 fails every setting and build outside it.
