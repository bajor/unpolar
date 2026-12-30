---
id: "078"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: ["071b"]
status: Done
completed_at: 2026-12-29
completed_commit: "61c4e37ed8b656e6b4f5a9532fdc108533eb35fb"
completed_ref: "https://entire.com/gh/bajor/-/trails/311/changes/unpolar-inference/41"
completed_commits:
  - "e9786daabe6891a3dbb7044189eb25917a556823"
  - "61c4e37ed8b656e6b4f5a9532fdc108533eb35fb"
  - "a1d4b42178d736e3536a8084be1030970ee3f229"
completed_refs:
  - "https://entire.com/gh/bajor/-/trails/310/changes/unpolar-inference/40"
  - "https://entire.com/gh/bajor/-/trails/311/changes/unpolar-inference/41"
  - "https://github.com/bajor/unpolar-inference/releases/tag/bundled-manifests-r1-c6-r1"
---
# 078. Run the qualifying tier of the decision-runtime spike

**[design choice]** The engine numbers that reach the contract come from the production runtime in a real extension handler process on the required devices, and from nothing else.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Release scope](../../25-roadmap.md#254-releases-after-bootstrap), [ADR-0034](../../adr/0034-inference-ships-in-r1.md) and [ADR-0037](../../adr/0037-inference-repository.md)
- [The decision-runtime spike](../../30-inference-placement.md#3010-the-decision-runtime-spike)
- [Physical-device protocol](../../research/pico-mobile-protocol.md) (baseline procedure, superseded where ADRs 0064–0067 define `floor-mobile` + `floor-mac`, 3/9 questions, and `1,200`/`2,400` bounds)
- [Validation protocol](../../29-device-performance.md#298-validation-protocol-and-pass-or-fail)
- [M-2026-11-24](../../measurements/2026-11-24-decision-runtime-spike/index.md) and [M-2026-12-09](../../measurements/2026-12-09-review-measurements/index.md), the feasibility tier (Metal `n_gpu_layers = -1` measured 2.49x–3.12x faster than CPU+BLAS on floor Mac, and iPad `33.4` handler passed at `107.89 MiB` peak)

## Deliver

1. Fix all **four** harness defects of section 30.10 in `bench/` (missing
   fixture file, short row, 64-row cap, and resetting/freeing `g_fixture_count`
   between in-process invocations discovered in `M-2026-12-09`), then run the
   protocol through `BasalRuntime` inside the harness's Safari extension
   handler on the required floor devices (`floor-mobile` — floor iPad or floor
   iPhone, [ADR-0065](../../adr/0065-single-mobile-floor-device.md) — plus the
   floor Mac), with a fresh process per case and three consecutive completions
   per shape. On the floor Mac run every case on the Metal build and on the CPU
   reference build, with the GPU-execution, peak and wired-memory, latency and
   agreement checks of [section 30.4](../../30-inference-placement.md#the-metal-build-in-the-safari-handler),
   and explicitly verify inside the **sandboxed macOS persistent XPC service**
   invoked from `.appex` (`com.apple.security.app-sandbox = true`,
   [ADR-0072](../../adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md))
   that `MTLCreateSystemDefaultDevice()`
   `+ newLibraryWithSource:` succeeds, `.appex` recycling avoids cold reloads,
   and warm shader-cache restarts stay `< 500 ms` inside the shipped XCFramework
   (applying `069p`'s Plan B `newLibraryWithData:`, `MTLResidencySet` opt-out,
   and/or `MTLCommandBuffer.GPUStartTime`/`GPUEndTime` `PERF-08` fallback as
   baked in `069`). Verify the production Swift
   `SafariWebExtensionHandler` (iOS) / persistent XPC service (macOS) kernel peak
   footprint (`ledger_phys_footprint_peak` in **binary MiB**, reporting
   `cap_headroom_mib = cap_mib - peak_mib` and `jetsam_headroom_mib = kernel_limit_mib - peak_mib`),
   major page faults (`ru_majflt` / `task_events_info.pageins`), prefill `p50`/`p95`,
   and per-question latency after `llama_memory_seq_cp` across 3 fresh PIDs per
   shape (card [078p](078p-ios-real-load-jetsam-mmap-qualification.md) extends
   this suite with the mandatory admitted >= 8 GB mobile floor real-load gate (ADR-0085) `< 115 MiB`). Export `.appex`
   telemetry via `.xcresult` attachments or
   containing-app `Documents/export/` + `devicectl ... --domain-type
   appDataContainer` (never `appGroupDataContainer`).
2. Record the footprint by step (including bare engine delta
   `engine_load_increment_bytes` = `handler_peak - idle_handler_baseline`, which
   maps to manifest `ledger_load_increment` and which
   product task `072a` uses alongside the measured post-unload Swift handler
   footprint to finalize `perf/memory-ledger.yaml`'s
   `incremental_load_reservation_bytes`), the kernel peak, per-item latency
   with 0, 1 and 3 questions on `floor-mobile` and 0, 1, 3 and 9 questions on
   `floor-mac` ([ADR-0066](../../adr/0066-three-ios-nine-macos-questions.md))
   for **both** typical ~60–80-token filter fixtures (`PERF-10` 5,000 ms
   sustained check) and worst-case max-length Polish 5-answer questions (~313
   tokens/question) at `1,200` chars (recording headroom or overrun before `079`),
   state reuse, the tokenizer rows and every failure (plus `section 33.13` Mac
   1,000 MiB memory-pressure simulation / wired-memory headroom check via
   `memory_pressure` or equivalent sustained floor-Mac probe), and write the
   dated measurement record.
3. In a separate reviewed change, write the values the spike sets into
   `contract/profiles.yaml` (`BUDGET-03` allows `bench/`-only `experiment: true`
   overrides via `ExperimentalEnvelopeOverride` strictly on `perf/*`
   exploration branches, never on `main`, `bump/*`, or releases) with their
   citations: `n_ctx`, `n_batch`,
   `n_ubatch`, threads, `n_seq_max`, `n_outputs_max`, `state_reuse`, the
   engine peak, `engine_load_increment_bytes`, and the chosen iOS
   `model`, and record the per-item cost by number of filters for task 079. Then
   generate and publish the finalized `pico-t-derivation-record.json` (with
   `parent_tuple_sha256` equal to the qualified Mac `tuple_sha256`, breaking
   the pre-qualification `071` cycle per
   [section 32.4](../../32-secure-training-model-delivery.md#324-signed-release-and-trust))
   and the finalized single-platform R1 bundled manifests (using
   `secure-delivery.schema.json` `#/$defs/release` with `release_kind: "bundled-default"`,
   per-platform `blobs[]` including GGUF and `provenance_path`, `audience: "public"`,
   `trained_filters: []`, optional `key_id` and no R2 `release.sig` before
   `MODEL-06`, binding `input_contract_sha256`, `runtime_envelope_sha256`,
   plus `derivation_recipe_sha256` solely for `ios-decision` where
   `derivation != "none"`, `min_app_version`, `min_os_versions`
   (`["ios", "ipados"]` for `ios-decision`; `["macos"]` for `macos-decision`),
   `engine_load_increment_bytes` / `ledger_load_increment`, and all pinned
   basal metadata files from `Remek/basal-omni-pico` `f5984597` and
   `Remek/basal-omni-pico-GGUF` `f13a8cd5`) for iOS `pico-t` (`ios-decision`)
   and macOS stock `pico` (`macos-decision`) to
   `github.com/bajor/unpolar-inference` under the immutable release tag
   `bundled-manifests-r1-c<ver>-r1` (incrementing `-r2` on republish) with
   disjoint asset names `ios-decision.release.json`,
   `ios-decision.provenance.json`, `macos-decision.release.json`,
   `macos-decision.provenance.json`, and `pico-t-derivation-record.json`.

## Verification and evidence

BUDGET-03 fails any value that does not cite an existing record. The feasibility tier of M-2026-11-24 is the expected shape of the result, not a substitute for it: an app process qualifies nothing, and a harness counts only when it runs the engine in a real extension handler process.

## Stop conditions

A locked device, a missing kernel record, a watchdog timeout, a kill or a cap breach stops that configuration. On the Mac, a missing GPU-execution signal, a Metal p95 that is not lower than the CPU reference's or an agreement miss stops the Mac release for the owner's choice (section 30.4); do not switch the shipped build. Do not retry a configuration until it passes, and do not raise a cap.

## Acceptance

Each required device has a passing configuration recorded through the production runtime in an extension handler process, or it stays unavailable, and every written contract value cites it.
