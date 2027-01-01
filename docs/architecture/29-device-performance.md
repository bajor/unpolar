---
type: Architecture View
status: Proposed
---
# 29. Performance engineering: budgets, caps, gates and devices

**[design choice, user requirement]** Performance is a correctness property
([ADR-0024](adr/0024-performance-as-correctness.md)). unpolar must not
noticeably drain the battery or slow browsing (REQ-EFFICIENCY) and is offered only
on the Apple silicon devices the App Store settings admit (REQ-DEVICE-FLOOR,
[ADR-0026](adr/0026-app-store-device-restriction.md)).
A change that exceeds a budget is wrong in the same way as a change that fails
a test. This section owns the budgets, caps, validation protocol and runtime
governor; gate IDs are defined once in [section 20](20-enforcement.md). Which
backend and settings each profile uses is in [section 30](30-inference-placement.md).

Tags: **[measured]** from a recorded measurement, **[computed]** from measured
values with the formula shown, **[design choice]** a recommendation, and
**[assumption]** anything unmeasured. Active budgets, caps, and ledgers use
binary **MiB** (`1 MiB = 1,048,576 bytes`) per
[ADR-0072](adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md);
decimal `MB = 1,000,000 bytes` appears only in historical pre-ADR-0072 records.

## 29.1 Principles

1. **Hard caps, not targets.** Each platform profile has one maximum model
   artifact size and one maximum peak handler footprint. Exceeding either fails
   the build, and the app refuses to load such a model.
2. **Every charged byte is declared.** The memory ledger (29.4) lists each
   allocation that counts against the handler's limit; its sum must fit the cap.
3. **Map weights, never copy them.** Model weights stay file-mapped read-only.
   A runtime setting that copies weights into process memory is forbidden
   (29.4, PERF-08).
4. **Cheapest check first.** Static checks run in pre-commit in seconds,
   deterministic work counts and runtime settings in pre-push, timing on
   GitHub Actions hosts, and physical-device measurements last.
5. **Count work, not only time.** Native messages, classified items, tokens and
   model invocations per fixture are deterministic and catch most algorithmic
   regressions without timing noise.
6. **Degrade, never block.** A slow or memory-constrained device classifies
   less and fails open; it is not excluded.
7. **Budgets are protected.** Raising a cap, a budget or the runtime envelope
   needs a new measurement and a maintainer unblock (POL-01).
8. **Filters set the work; nothing is cut for speed.** Each item costs its
   state prefill once plus each asked question of its page's domain's active
   filter (up to **3** on iOS/iPadOS and up to **9** on macOS,
   [ADR-0066](adr/0066-three-ios-nine-macos-questions.md))
   ([section 30.5](30-inference-placement.md#305-filters-at-inference)). The
   item text is not shortened and the filter is never skipped to save time
   (REQ-RUNTIME-PROMPTS); one filter per domain
   ([ADR-0045](adr/0045-one-filter-per-domain.md)) and the measured
   per-item latency budget bound the work, and no latency number is set
   without a measurement ([section 30.10](30-inference-placement.md#3010-the-decision-runtime-spike)).

## 29.2 Measured facts

Sources: [M-2026-11-10](measurements/2026-11-10-extension-memory-probe/index.md)
(no ML runtime), [M-2026-11-11](measurements/2026-11-11-extension-model-load/index.md)
(model loads), both audited against their raw evidence, and
[M-2026-11-24](measurements/2026-11-24-decision-runtime-spike/index.md)
(format-2 decisions). Devices: iPhone Air
(iOS 27.2), iPad Air 11-inch M3 (iPadOS 26.6.2), MacBook Air M4 16 GiB
(macOS 26.5.2).

**[design choice]** M-2026-11-24 ran in an app process through a feasibility
harness, not in the extension handler through `BasalRuntime`, and it has no
floor-iPhone row. Its rows below are therefore evidence for choosing a model
and an envelope, and none of them sets a value in `perf/budgets.yaml`
(BUDGET-03) or qualifies a profile
([section 30.10](30-inference-placement.md#3010-the-decision-runtime-spike)).

| Fact | Value | Tag |
|---|---|---|
| Mobile per-process limit of the handler | 188,743,680 bytes (180 MiB) on iPhone Air and iPad Air M3, read as idle `phys_footprint` plus `limit_bytes_remaining`; kernel `memorystatus` records show `per-process-limit` kills at 184,322 to 187,938 KB | **[measured]** |
| Same limit on both mobile devices | Identical on a 12 GB iPhone and an 8 GB iPad, so it did not scale with device RAM on these two | **[measured]** |
| Mac limit | The kernel ledger reports 1,048,576,000 bytes (1,000 MiB), but a ramp to 2,152 MB was not killed; the terminating ceiling is unknown | **[measured]** reading; enforcement unknown |
| Available memory inside the extension | `os_proc_available_memory()` returned `limit_bytes_remaining` (186,104,232 bytes on iPhone), not 0; unavailable in the macOS SDK header | **[measured]** |
| Read-only mapped weights | Mapping the 812 MB pico file and touching every page charged 0.39 to 0.48 MB; with it mapped, anonymous memory still reached 184.5 MB (iPhone) and 185.6 MB (iPad) | **[measured]** |
| Copied weights | A heap copy or written private mapping charges the full file size (33.6 MB for 32 MiB, 134.3 MB for 128 MiB); the 812 MB copy could not complete on mobile | **[measured]** |
| Accelerator buffers | A Metal no-copy buffer over a mapping charged 14 to 40 MB during first use and 1.1 to 2.0 MB after 60 s | **[measured]** |
| Neural Engine memory | iPhone (iOS 27.2) recorded 43.0 MB as `neural_nofootprint` for the full-size encoder, not in `phys_footprint`; the first Neural Engine load of the target encoder still raised the process peak to 100.4 to 101.6 MB. No basal model uses the Neural Engine, so this row is history | **[measured]** |
| llama.cpp buffers for pico | Compute buffer 497.03 MiB at `n_ubatch` 512 and 124.01 MiB at 128, KV cache 24 MiB at `n_ctx` 2,048, recurrent state 19.27 MiB per sequence, output 0.95 MiB. The footprint after load (137 to 176 MB on the iPad) did not follow the compute reservation | **[measured]** |
| What the footprint after load actually is | Two charges that llama.cpp does not log as buffers: the **Metal backend 74 to 76 MB** and the **vocabulary about 0.28 KB per kept token**, which is 72 MB for pico's 248,320 tokens and 14.7 MB for `pico-t`'s 40,000. Loading only pico's vocabulary with the pinned prebuilt XCFramework costs 150.4 MB, above the whole iOS cap, before a weight is mapped or a context exists. This replaces the earlier unexplained residue of 87 to 125 MB | **[measured]** [M-2026-11-24](measurements/2026-11-24-decision-runtime-spike/index.md) |
| How the Metal charge is avoided | Only by building llama.cpp without it. `GGML_METAL=OFF` and the run-time `GGML_METAL_DEVICES=0` both avoid it; a `llama_model_params.devices` list holding only the CPU device does not, and an app extension cannot set environment variables. `n_gpu_layers` 0 does not exclude the GPU backend: the prebuilt framework still assigns part of the graph to Metal and logs a 30.1 MiB `MTL0` buffer | **[measured]** M-2026-11-24 |
| The compute reservation is controlled by `n_outputs_max` | It defaults to `n_batch`, which sizes the reservation for a whole micro-batch of full-vocabulary logits (503.0 MiB at `n_ubatch` 512). Set to `n_seq_max` it falls to 60.0 MiB with no change to the measured peak and no change to any probability. Set below `n_seq_max` it aborts the process with SIGABRT during context creation | **[measured]** M-2026-11-24 |
| Sampling error | Last 5 ms sample before an iPhone kill: 158.0 MB; kernel footprint at the kill: 187,938 KB. Sampled maxima understate peaks by up to about 30 MB | **[measured]** |

**[verified]** iOS 27 restricts background Neural Engine access "similar to GPU
usage restrictions", and MetricKit `MemoryExceptionDiagnostic` reports app
extensions terminated for exceeding their memory limit (iOS and iPadOS 27)
([iOS 27 release notes](https://developer.apple.com/documentation/ios-ipados-release-notes/ios-ipados-27-release-notes),
[MemoryExceptionDiagnostic](https://developer.apple.com/documentation/metrickit/memoryexceptiondiagnostic)).
Clean file-backed pages are not part of `phys_footprint`
([xnu task.c](https://github.com/apple-oss-distributions/xnu/blob/main/osfmk/kern/task.c)),
which the mapping measurements confirm.

## 29.3 Budgets and hard caps

These are the only definitions. Two files hold the values, because two
repositories own them ([ADR-0037](adr/0037-inference-repository.md)
decision 6). The product's `perf/budgets.yaml` holds the peak handler
footprint caps, which cover the product's own allocations as well as the
engine's ([example](specs/budgets.example.yaml)). The inference repository's
`contract/profiles.yaml` holds the model artifact caps, the runtime envelope,
the engine's ledger entries and its measured engine peak
([example](specs/decision-profiles.example.yaml)). Every gate reads the file
that owns its value; the product reads the inference file at the tag it pins.
Inference budgets and model checks are due before R1 ships inference
([ADR-0034](adr/0034-inference-ships-in-r1.md),
[ADR-0055](adr/0055-inference-only.md),
[scope](20-enforcement.md#203-gate-catalog)). R1–R6 have no collection budgets, and no release has an on-device redactor
([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md);
R7 opt-in local pair storage bounds are sized in `R7-01`,
[ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)), and no standalone tokenizer runs beside the engine
([ADR-0064](adr/0064-architecture-review-hardening.md) decision 7). Historical `M-2026-11-27` mapped-vocabulary rows remain archived.

| Profile | Limit basis | Peak footprint cap | Model artifact cap | Measured candidate |
|---|---|---:|---:|---|
| iOS and iPadOS (`ios-decision`, `.appex`) | 180.00 MiB (188,743,680 B), enforced | **124 MiB** (`< 115 MiB` real-load gate `078p`) | **572 MiB** | `pico-t`, 575,619,136 bytes (`548.95 MiB`), peak `112.82 MiB` on the floor iPad and `113.37–113.42 MiB` on the floor iPhone in app processes (`[M-2026-11-24]`, `[M-2026-11-27]`); **passed `33.4` inside the real `SafariWebExtensionHandler` on the required mobile floor (`iPad Air M3`, [ADR-0065](adr/0065-single-mobile-floor-device.md))** at **`107.89 MiB`** peak (`cap_headroom_mib = 124.00 - 107.89 = 16.11 MiB`; `jetsam_headroom_mib = 180.00 - 107.89 = 72.11 MiB`, [M-2026-12-09](measurements/2026-12-09-review-measurements/index.md), [ADR-0072](adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)). `n_ubatch` 128 on iPhone (`121.77 MiB`) is dropped for R1 ([ADR-0064](adr/0064-architecture-review-hardening.md)) |
| macOS (`macos-decision`, persistent XPC service) | 1,000.00 MiB (1,048,576,000 B), reported, enforcement unknown | **730 MiB** (enforced on XPC service) | **858 MiB** | pico `774.23 MiB` (811,843,104 B); Metal `n_gpu_layers = -1`, `n_ubatch = 128` feasibility peak **`224.9 MiB`** (`cap_headroom_mib = 730.0 - 224.9 = 505.1 MiB`, [M-2026-12-09](measurements/2026-12-09-review-measurements/index.md)) |

**[computed, standardized on binary MiB by [ADR-0072](adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)]**
All memory metrics, caps, ledgers, and test assertions use binary **MiB**
(`1 MiB = 1,048,576 bytes`) from kernel `phys_footprint` /
`ledger_phys_footprint_peak`, with explicit headroom formulas:
`cap_headroom_mib = cap_mib - peak_mib` and
`jetsam_headroom_mib = kernel_limit_mib - peak_mib` (never subtracting a MiB
peak from a decimal MB cap, and never reporting `jetsam_headroom_mib` without
naming `kernel_limit_mib`).

- iOS: `124 MiB` (`130,023,424 B`, exact binary MiB equivalent of prior `130 MB`
  = `123.98 MiB`, `68.9%` of the measured `180.00 MiB` Jetsam limit). The
  ~31% margin protects sampling lag and untested admitted devices (29.5);
  real-load R1 qualification (`078p`) enforces `< 115 MiB` (`cap_headroom_mib > 9.00 MiB`,
  `jetsam_headroom_mib > 65.00 MiB`).
- macOS: `730 MiB` (`765,460,480 B`, enforced directly on the persistent macOS
  XPC service `app.unpolar.macos.inference-xpc`, [ADR-0072](adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)).
  **[assumption]** macOS may enforce its reported `1,000.00 MiB` limit under
  memory pressure; the 2 GiB ramp ran without pressure. The measured Metal
  `u128` peak (`224.9 MiB`) fits with `505.1 MiB` to spare. Those peaks come
  from feasibility runs; the persistent XPC service peak at the storage window
  and page filter is qualified in the decision-runtime spike
  ([section 30.10](30-inference-placement.md#3010-the-decision-runtime-spike)).

**Artifact caps.** Mapped weights barely count against `phys_footprint`: mapping
the `774.23 MiB` pico file and touching every page charged `0.37 to 0.46 MiB`
**[measured]**. The peak cap therefore protects memory; the artifact caps
bound import and storage size and page-cache pressure. **[design choice, 2026-11-20; MiB standardized by ADR-0072]** The iOS
cap is **`572 MiB`** (`599,785,472 B`, binary equivalent of prior `600 MB`),
holding `pico-t` at Q8_0: `575,619,136` bytes (`548.95 MiB`, `23.05 MiB`
headroom) for 40,000 kept tokens **[measured, M-2026-11-24]**; the earlier
32 MB cap belonged to the Core ML encoder. The spike (`071b` / `078`) may lower
it if a smaller quantization (`Q5_K_M`/`Q4_K_M`) or distilled student is chosen;
mapping ran on the floor iPhone across 14 engine cases with a peak of
`113.4 MiB` and `3.2 GiB` reported headroom
([M-2026-11-27](measurements/2026-11-27-floor-iphone/index.md)) **[measured]**;
real-load page-cache eviction (`ru_majflt`) under Safari tab pressure is
qualified by card `078p` (`ADR-0072`). The macOS cap is **`858 MiB`**
(`899,678,208 B`, binary equivalent of prior `900 MB`), holding stock pico at
`774.23 MiB` (`83.77 MiB` headroom).

**[measured, M-2026-11-24]** The artifact cap also bounds the vocabulary trim
from above. A 100,000-token trim, which would cut the Polish token inflation
from 1.40 to 1.16 times and reduce how far the derived model's answers move
([section 8.10](08-ml-architecture.md#810-one-training-derived-ios-model)), is
`643,051,712` bytes (`613.26 MiB`), over the `572 MiB` cap, and peaked at
`131.9 MiB`, over the `124 MiB` peak cap. The two caps together fix the cut-off
at roughly 40,000 to 60,000 kept tokens.

**[measured, M-2026-11-24 & M-2026-12-09]** `cap_headroom_mib` and
`jetsam_headroom_mib` are distinct quantities and are never added. On the
required mobile floor (`iPad Air M3`), `33.4` peaked at `107.89 MiB`, giving
`cap_headroom_mib = 124.00 - 107.89 = 16.11 MiB` (`14.11 MiB` with `2.0 MiB`
result cache) and `jetsam_headroom_mib = 180.00 - 107.89 = 72.11 MiB`. The
recurrent state for two sequences is `38.54 MiB` of that total and is fixed by
the model's architecture.

Each cap is checked by: MODEL-01 (declared artifact size, pre-commit), MODEL-02
(actual bytes in the built product, GitHub Actions), MODEL-03 (the app's
`ArtifactValidation` rejects an oversized tuple before activation), PERF-01
(kernel peak footprint on device), PERF-03 (ledger) and the runtime governor
(29.9).

## 29.4 Memory ledger and weight mapping

Two ledgers together declare every allocation that counts against the
handler's limit, per profile. The inference repository's `contract/profiles.yaml`
lists the engine's entries: weights, vocabulary, caches, buffers and runtime
residue ([example](specs/decision-profiles.example.yaml)). The product's
`perf/memory-ledger.yaml` lists its own entries and one `decision-engine` entry
per profile, whose `max_bytes` is the engine peak of the contract it pins
([example](specs/memory-ledger.example.yaml)). Both use these fields:

| Field | Meaning |
|---|---|
| `id`, `owner` / `owner_module` | Ledger entry and the module that owns the allocation (`owner` in engine `decision-profiles.example.yaml`, `owner_module` in product `memory-ledger.example.yaml`) |
| `kind` | `model`, `runtime`, `tokenizer`, `cache`, `buffer`, `code` |
| `charge` | `steady` (held while the model is loaded) or `transient` (only during one operation, such as a first load) |
| `load` | The model load that allocates the entry (`pico`, `pico-t`); absent for allocations that exist without a loaded model |
| `max_bytes` | Upper bound on the footprint charge; for mapped weights, the measured load increment, not the file size |
| `mapped_file_bytes` | Size of a read-only mapped file; recorded, never summed |
| `source` | `measured` with the measurement ID, or `estimate` |

**Rule (PERF-03).** In the inference repository, the sum of the engine's
`steady` entries plus its largest `transient` entry must not exceed the engine
peak the contract declares. In the product, the sum of its own `steady`
entries, the pinned engine peak and its own largest `transient` entry must not
exceed the profile's peak handler footprint cap. The engine peak the contract
declares is a bound: from task 078a, PERF-11 measures `main`, `perf/*`,
`bump/*`, nightly and release `device-lab` runs of the inference repository on
the floor devices and fails one whose peak exceeds it, so every release with the
same contract keeps this repository's PERF-03 sum, and PERF-01 still measures
the handler on each pin bump ([ADR-0052](adr/0052-engine-releases-flow-into-the-app.md)). Until the qualifying tier
measures an engine peak, the product charges the sum of that profile's engine
ledger in its place, and a release build fails on the `null` peak. A `null`
entry is reported as
unmeasured and blocks release like a `null` budget (29.8); the known entries
must fit the cap at every stage. A Swift type in an extension
target that holds a cache must use the shared bounded cache type and have a
ledger entry. Estimates are replaced by measurements before release.

**Weight mapping (PERF-08).** Model weights are loaded only through a
read-only file mapping; the inference repository enforces it in its engine. In
the pinned llama.cpp `b12110` that is
`load_mode = LLAMA_LOAD_MODE_MMAP` and `use_extra_bufts = false`, on both
platforms: the boolean `use_mmap` and `use_mlock` parameters the earlier
envelope named no longer exist, and the default `LLAMA_LOAD_MODE_AUTO` is not
a fixed shape and is not accepted **[verified, the pinned header]**. **[measured]** With
repacking on, llama.cpp replaced 506 MiB of mapped pico weights with a
761.88 MiB repacked copy in process memory, the footprint after load rose
from 177 MB to 977 MB and the peak from 248 MB to 1,009 MB. A weight entry whose `max_bytes`
approaches its `mapped_file_bytes` indicates a copy and fails review.

**R2 Static Arena vs TCB residual split ([ADR-0080](adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md)).**
From R2 (`FV-02`, `FV-03`, `ENG-04`), the inference repository separates its
memory accounting into two explicit parts: (1) deterministic **Static Arena**
bytes (`steady_arena_mib + compute_arena_mib`, computed and checked by pure
`#![no_std]` `verify_plan` before allocation, with `0 B` Rust heap growth
during `eval_item` enforced by `TrackingSystemAlloc`), and (2) calibrated
external **TCB residuals** (OS handler/XPC baseline, upstream `ggml`/Metal
driver and scratch buffers, clean `mmap` page-table overhead, and pre-hot-path
allocator slack) declared in `POL-01`-protected [`formal/hardware-tcb.yaml`](specs/hardware-tcb.example.yaml).
Blocking gate **`TCB-01`** checks `engine_peak_mib - certified_arena_mib <= total_tcb_mib`
on every `PERF-11` and `PERF-13` floor-device run so OS or upstream `ggml`
memory growth is caught immediately rather than silently eroding headroom.

Ledger totals (example files: M-2026-11-24 measurements for `ios-decision`
and M-2026-11-11 for `macos-decision`, with the Mac's Metal backend from
M-2026-11-24 and the result cache still an estimate; the redactor's 1.0 MB estimate left both product parts on 2026-12-06, [ADR-0055](adr/0055-inference-only.md), and no release has a redactor, [ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)). The `ios-decision` entries that were `null` until the
feasibility run, its runtime residue and its prefill growth, are measured and
named now, so those `engine_ledger` detail rows no longer block a release on a
`null` (`engine_peak_mib` and `decision-engine.max_bytes` remain `null` until
task `078` and still block release until qualified).
The engine part is the inference contract's; the product part is this
repository's **[computed from the example files]**:

| Profile | Engine part (inference contract, MiB) | Product part (MiB) | Total (MiB) | Cap (MiB) |
|---|---|---|---:|---:|
| `ios-decision`, `pico-t` with 2 sequences at `n_ctx` 1,024 and `n_ubatch` 64 | **`107.89 MiB`** real `SafariWebExtensionHandler` peak on the active required mobile floor (`floor-ipad` Air M3, `33.4` PASSED, **[measured, M-2026-12-09]**; includes handler baseline) / **`113.66 MiB`** steady engine ledger anchored to the optional `floor-iphone` app-process peak (recurrent state `38.54`, retained BLAS scratch `25.65`, vocabulary `14.02`, allocator/baseline overhead `12.78`, KV cache `12.00`, compute buffer `9.40`, mapped weights `0.95`, output `0.31` **[measured, M-2026-11-27 & M-2026-12-09, ADR-0064, ADR-0072]**) | `2.0 MiB` result cache **[estimate]** (`handler-baseline` `max_bytes = 0`; already inside the `107.89 MiB` handler peak and `113.66 MiB` app ledger; never double-counted) | **`109.89 MiB`** (`floor-ipad`, `cap_headroom_mib = 14.11`) / **`115.66 MiB`** (`floor-iphone` ledger, `cap_headroom_mib = 8.34`) | **124 MiB** (`< 115 MiB` real-load gate `078p`) |
| `macos-decision`, pico with 2 sequences on the Metal build (`n_ubatch` 128, persistent XPC service) | **`224.9 MiB`** measured Metal peak at `n_ubatch` 128 (`3` filters `s256`, **[measured, M-2026-12-09]**); conservative pre-qualification ledger sum **`308.63 MiB`** (steady `272.29` including Metal backend `72.48`, vocabulary `68.66`, recurrent state `38.54`, KV cache `24.00`, compute/runtime `63.90`, mapped weights `0.95`, Metal resident `1.86`, output `1.89`, plus `36.34` Metal first-use transient) | `2.0 MiB` result cache **[estimate]** (`3.0 MiB` standalone baseline is already inside the XPC service peak, `max_bytes = 0`; never double-counted) | **`226.9 MiB`** (measured `u128` + product) / **`310.63 MiB`** (ledger sum) | **730 MiB** (XPC service) |

## 29.5 Device coverage

**[user requirement, 2026-11-11]** Installs are restricted only at the App
Store, to Apple silicon (REQ-DEVICE-FLOOR,
[ADR-0026](adr/0026-app-store-device-restriction.md)). The app never checks the
device after install and never says a device is not supported. The settings
live once, in `distribution` in `perf/budgets.yaml`
([example](specs/budgets.example.yaml)).

| Platform | Store setting | Who can install |
|---|---|---|
| macOS | arm64-only build; deployment target 26.0 | Every Apple silicon Mac (M1 and later) on macOS 26 or later; no Intel Mac. **[verified, secondary]** The Mac App Store accepts arm64-only apps that require macOS 13 or later since 2026-09-01 ([9to5Mac](https://9to5mac.com/2026/09/01/apple-tells-mac-app-store-developers-they-can-now-drop-intel-support/)) |
| iOS, iPadOS | `UIRequiredDeviceCapabilities`: `iphone-performance-gaming-tier`; deployment target 26.0 | iPhone 15 Pro class and later (**[verified]** [Apple](https://developer.apple.com/documentation/bundleresources/information-property-list/uirequireddevicecapabilities)); M1 and later iPads (**[verified, developer report]** [forum thread 773898](https://developer.apple.com/forums/thread/773898)) |

An update can relax capability keys but never add one, so the settings are
fixed before the first submission, after a TestFlight install on the floor
iPad confirms iPad Air M3 is admitted. Changing them later is a protected
change to `distribution` after a device measurement.

**Tested devices ([ADR-0065](adr/0065-single-mobile-floor-device.md), [ADR-0099](adr/0099-mobile-floor-preference-iphone-air-then-ipad-air-m3.md)).**
Every required PERF row comes from **two** required physical floor devices:
**one** mobile (`ios-decision`) floor device — preferring physical `iPhone Air`
(`iPhone18,4`) first and falling back to physical `iPad Air M3` (`iPad15,3`)
when `iPhone Air` is unavailable, never requiring both simultaneously — plus
the floor Mac:

| Class | Device | Measured identity | Role |
|---|---|---|---|
| Floor iPhone (mobile floor, primary default) | iPhone Air | `iPhone18,4`, iOS 27.2.1 (`24B156`) since 2026-11-26; iOS 27.2 (`24B119`) in M-2026-11-10 and M-2026-11-11 | **Required** (active `floor-mobile` priority 1 default; satisfies `ios-decision` alone, [ADR-0065](adr/0065-single-mobile-floor-device.md), [ADR-0099](adr/0099-mobile-floor-preference-iphone-air-then-ipad-air-m3.md)) |
| Floor iPad (mobile floor, fallback) | iPad Air M3 | `iPad15,3`, iPadOS 27.2.1 (`24B156`); historically iPadOS 26.6.2 (`23G90`) in `M-2026-11`/`M-2026-12` | **Fallback** (automatically used as single `floor-mobile` device when floor iPhone is unavailable; never blocks a gate when floor iPhone runs, [ADR-0065](adr/0065-single-mobile-floor-device.md), [ADR-0099](adr/0099-mobile-floor-preference-iphone-air-then-ipad-air-m3.md)) |
| Floor Mac | MacBook Air M4 16 GB | `Mac16,12` | **Required** (`macos-decision`); measured |

**[owner decision, 2026-12-10, ADR-0065; amended 2026-12-31, ADR-0099]** One physical iOS/iPadOS floor device
(`floor-iphone` `iPhone Air` first, falling back to `floor-ipad` `iPad Air M3`, routed as `floor-mobile`) plus
`floor-mac` is sufficient for all R1/R2 qualification, CI device-lab gates and
release verification. The active physical mobile floor device (`floor-iphone`
iPhone Air or fallback `floor-ipad` iPad Air M3) may be connected **either via
a USB cable or over the local
network** (paired `devicectl` / Xcode wireless debugging) and never requires
USB-only tethering, except that Power Profiler / battery-drain measurements must
run unplugged over the local network so charging never skews readings.
Historical measured identities above are not a current
connection, OS, signing or worker-readiness check; task 017a qualifies local
connection, OS, development signing and OS lockfile readiness, while tasks
017b and 017c qualify self-hosted GitHub Actions `device-lab` and isolated `release-signing`
workers ([ADR-0067](adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md)). No substitute simulator is introduced.

**Admitted but untested** (accepted by the product owner on 2026-11-12).
iPhone 15 Pro and iPhone 16 models, M1 and M2 iPads, iPad mini (A17 Pro)
**[assumption]** and every M1 to M3 Mac, including 8 GB models, can install
and run unpolar. None is measured and the device lab has none.
They run under the same caps, envelope and runtime governor (29.9); when the
model misses its latency budget or memory is short, the governor shrinks the
prefetch window and then pauses (30.4); every failure fails open. **[assumption]** Their handler limit
matches the floor devices': it was the same 180 MiB on the 8 GB iPad and the
12 GB iPhone. To test one, put it in the lab, run `handler-limit-probe` and
`device-perf`, and add it as a required row.

### 29.5.1 R2 engine configurations and the device pool

**[user requirement, 2026-12-18; extended 2026-12-19,
[ADR-0076](adr/0076-r2-engine-platforms-and-per-configuration-performance-matrix.md)]**
From R2 the engine is built per profile, so the unit of measurement is an
engine configuration per language: one profile, backend, tokenizer engine,
model, device and language (`en`, `pl`, extensible to any language a config or
imported model declares), evaluated against that configuration's limits
(`n_ctx`, `storage_char_limit`, `min_post_token_allowance`,
`item_latency_p95_max_ms`, `engine_peak_mib`). The list of configurations,
their languages and the device pool live once, in
[`engine-perf-matrix.example.yaml`](specs/engine-perf-matrix.example.yaml);
the devices' identities stay in the table above.

| `run` | Meaning | Example |
|---|---|---|
| `required` | Owned device; a run must exist for each declared language, and a regression, config-limit breach, missing run or missing baseline fails PERF-13 | `ios-decision` (`en`, `pl`) on `floor-mobile` (floor iPad or floor iPhone, [ADR-0065](adr/0065-single-mobile-floor-device.md)), `macos-decision` and `macos-cpu-ref` (`en`, `pl`) on `floor-mac` |
| `optional` | Recorded and reported per language with its delta, never blocking | `ios-decision` on `floor-mobile-second`, the other mobile floor device; `linux-cuda` on a RunPod pod (R6 `ENG-R6-01`, [ADR-0050](adr/0050-runpod-training-and-device-tests.md) decision 5, [ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md)) |
| `build-only` | No device in the pool: BUILD-01 only, reported as not measured | `windows-cuda` (R6 `ENG-R6-01`, [ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md)); R4 `android-decision` (`R4-06`, [ADR-0093](adr/0093-r3-add-firefox-desktop-and-android-companion.md), [ADR-0095](adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md)) before owned `floor-android` joins the pool or if Android is owner-deferred in `R4-01` |

Each `(configuration × language)` row is compared only with its own baseline,
under its profile's standalone caps and `n_ctx` / `min_post_token_allowance`
in `contract/profiles.yaml` (29.3; product home: `perf/budgets.yaml`), the
matrix's mirrored `workload_limits` (`storage_char_limit`,
`item_latency_p95_max_ms`), and the matrix's `max_regression_pct`
(`item_latency_p95_ms`, `state_prefill_p95_ms`, `model_load_ms`,
`engine_peak_mib`), while also reporting `post_tokens_at_storage_char_limit`,
`certified_arena_mib`, `measured_residual_mib`, and `tcb_headroom_mib` (failing
blocking gate `TCB-01` on `tcb_headroom_mib < 0` per
[ADR-0080](adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md)),
and gating `prompt_fit_headroom_tokens >= 0` and
`post_token_allowance_headroom_tokens >= 0` for decision profiles in
`contract/profiles.yaml` (profiles outside `contract/profiles.yaml`, such as
`macos-cpu-ref`, enforce `max_regression_pct`, `dual_baseline` cumulative
drift, and `MODEL-05`). Thus a
faster configuration or faster language (such as English) never hides a slower
one (such as Polish tokenizer inflation on `ios-decision`; gate PERF-13, card
[PERF-R2-02](r2-delivery/tasks/PERF-R2-02-engine-configuration-performance-matrix.md)).
A new platform or device class joins as `build-only` and becomes measured
when an owned device joins the pool. Example: the owner's `floor-android` phone
added in `R4-01` ([ADR-0093](adr/0093-r3-add-firefox-desktop-and-android-companion.md), [ADR-0095](adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md))
turns `android-decision` (`R4-06`) from `build-only` into `required` once the
owner approves its first baseline.

## 29.6 Enforcement by layer

| Layer | Runs | Performance checks | Time |
|---|---|---|---|
| Harness `Stop` hook and pre-commit | `make check-fast` | MODEL-01 artifact caps; PERF-03 ledger; PERF-04 script bundle size; PERF-05 hot-path lint | Seconds |
| Pre-push | `make check` | PERF-06 deterministic work counts; PERF-08 runtime settings inside the measured envelope | Under a minute |
| GitHub Actions `main`, `nightly`, `release` & `perf/*` | Affected/full closure | PERF-09 baseline/candidate comparison (`floor-mobile` required in R1, `floor-mac` optional for R1 `PERF-09` per [ADR-0073](adr/0073-r1-informational-perf-regressions-and-ipad-only-perf-check.md) and restored as required in R2 `PERF-R2-01`, [ADR-0065](adr/0065-single-mobile-floor-device.md)); never blocking local `pre-push` or docs-only commits ([ADR-0064](adr/0064-architecture-review-hardening.md)) | Measured by workload |
| GitHub Actions PR, `ubuntu-latest` and `macos-26` | Affected modules | MODEL-02 built-product size; MODEL-05 numerical validity of converted models on the host | Minutes |
| GitHub Actions Nightly, `macos-26` | Full closure | Nightly validation (`MUT-01` / `FORM-01`; `PERF-07` retired in R2, superseded by `PERF-13` + blocking `PERF-09`) | Minutes |
| GitHub Actions `device-lab` (`main`, `perf/*`) | Applicable product/perf closure | PERF-09 (`floor-mobile` required in R1; `floor-mac` optional in R1 per [ADR-0073](adr/0073-r1-informational-perf-regressions-and-ipad-only-perf-check.md) and required again in R2 `PERF-R2-01`) and PERF-01 / PERF-10 on the two required floor devices (`floor-mobile` + `floor-mac`, [ADR-0065](adr/0065-single-mobile-floor-device.md)) | Measured by workload |
| Nightly and release | Full matrix | PERF-09; applicable PERF-01, PERF-02, MODEL-05, energy and sustained runs | Hours |

What each gate checks is defined once in the
[gate catalog](20-enforcement.md#203-gate-catalog). Related homes:

- Pipelines that run these layers, and the candidate-against-baseline table
  each perf step posts: [section 24](24-github-actions-automation.md#241-workflows).
- Skills that agents follow: `perf-check` before finishing a performance-closure change,
  `model-artifact-check` for models, `device-perf` and `handler-limit-probe` on
  the device lab ([section 21.5](21-skills.md#215-application-specific-skills-monorepo-only)).

For R1, PERF-09 runs on `main`, nightly, release and explicit `perf/*` branches
on the required mobile floor (`floor-mobile`, with `floor-mac` optional for R1
`PERF-09` per [ADR-0073](adr/0073-r1-informational-perf-regressions-and-ipad-only-perf-check.md)
and restored as required in R2 `PERF-R2-01`,
[ADR-0065](adr/0065-single-mobile-floor-device.md)) and never blocks local
`pre-push` or docs-only commits ([ADR-0064](adr/0064-architecture-review-hardening.md)).

## 29.7 Metrics and benchmarks

| Metric | Tool | Where |
|---|---|---|
| Per-batch latency p50 and p95 | XCTest `XCTClockMetric`, `XCTOSSignpostMetric` | Engine benchmark on device |
| Per-item latency with the active filter's questions a page asks (1 and 3 on `floor-mobile`; 1, 3 and 9 on `floor-mac`, [ADR-0066](adr/0066-three-ios-nine-macos-questions.md)) | Engine benchmark rows recorded in the task P09 history (PERF-10) | Engine benchmark on device |
| First load in a process and load in a new process | `XCTClockMetric`; footprint before and after load | Engine benchmark on device |
| Peak handler footprint | Kernel `ledger_phys_footprint_peak` read at the end of each case in the same process ([xnu task_info.h](https://github.com/apple-oss-distributions/xnu/blob/main/osfmk/mach/task_info.h)); sampled maxima are diagnostics only | Engine benchmark and scroll session |
| Terminations | Kernel `memorystatus` records matched by PID and time; collecting them from an attached device needs root on the device-lab Mac (non-root collection failed in M-2026-11-11); MetricKit `MemoryExceptionDiagnostic` on iOS 27 | Device lab |
| Runtime settings | llama.cpp backend, threads, `n_ctx`, `n_ubatch` and sequences as recorded by the runtime, never only as configured | Engine benchmark on device |
| Numerical validity | Every readout finite; a trimmed or reused-state readout within the MODEL-05 tolerance of its reference | Engine benchmark (MODEL-05) |
| CPU time per 100 items | `XCTCPUMetric` | Engine benchmark on device |
| Energy | Instruments Power Profiler A/B (reads 0 while charging; use wireless debugging) ([Apple](https://developer.apple.com/documentation/xcode/measuring-your-app-s-power-use-with-power-profiler)) | Scroll session and sustained run |
| Thermal state | `ProcessInfo.thermalState` in perf builds | Scroll session and sustained run |
| Safari responsiveness | Fixture page records `requestAnimationFrame` gaps | Scroll session on device |
| Handler relaunches per minute | Perf-build signpost on process start and model load | Scroll session on device |

1. **Engine benchmark (PERF-01):** an XCTest bundle on a physical device runs
   the selected model over a fixed corpus of fixture items in
   `perf/fixtures/`, including the tokenizer, discarding warm-up iterations.
   Each item is asked the active filter's questions at typical 60–80-token
   filter length (gated against `5,000 ms` with `PERF-10`: 1 and 3 on
   `floor-mobile`; 1, 3 and 9 on `floor-mac`,
   [ADR-0066](adr/0066-three-ios-nine-macos-questions.md)), plus diagnostic runs
   at the longest allowed Polish question and answers (3×313 tokens on
   `floor-mobile`), with the state at the storage window and at the median
   length, and the run records the per-item p95 for PERF-10
   ([section 30.5](30-inference-placement.md#305-filters-at-inference)).
2. **Scroll session (PERF-02):** XCUITest drives Safari separately through each
   R1 site's fixture page (`perf/budgets.yaml` `fixture_pages.x` and
   `fixture_pages.instagram`) served on an isolated network, A/B with the
   extension's own pause setting.
   **[verified]** Enabling the extension in Safari is a one-time manual
   device-lab step, documented in the `device-perf` skill: it survives app
   reinstalls, and no automation available here can perform it, on a device,
   in the simulator or on an unlocked Mac
   ([the not-run record](measurements/2026-11-26-section-33-not-run/index.md)).
3. **Sustained run:** 5 minutes (`300 s`) of continuous batches on battery power,
   with throughput per 30 s window, thermal state and battery level, plus a
   platform-appropriate sustained battery/energy run (`sustained_battery_run`):
   **[measured, 2026-11-27]** Five minutes is too short to read a 5-point
   `UIDevice.batteryLevel` delta on iOS/iPadOS (which moves in 5-point steps,
   about 1 step per 10 min on iPhone Air under saturated load, and 1.5–3+ hours
   for two 5-point steps on `iPad Air M3`'s 28.9 Wh battery at 3-question
   arrival rate), while `UIDevice.batteryLevel` does not exist on macOS (which
   reads 1% steps via unprivileged `IOPSCopyPowerSourcesInfo`, without `powermetrics` / `sudo`). Therefore:
   (a) on `floor-ipad`, `make perf-sustained` uses a `300 s` saturated-duty
   thermal/throughput capture plus human `Power Profiler` / `powerlog` energy
   review (or saturated-duty upper-bound drain from `33.8`) rather than
   requiring `>= 2` `UIDevice.batteryLevel` 5% steps within 35 minutes at real
   arrival rate; (b) on `floor-mac`, `make perf-sustained` wraps the `2,100 s`
   battery run in `caffeinate -dimsu` (preventing macOS display sleep on battery)
   and uses unprivileged `IOPSCopyPowerSourcesInfo` (rate counted from first 1%
   step to last, never endpoint delta) plus human `Power Profiler` review (no `sudo` / `powermetrics`); and (c) every wireless
   run verifies continuous on-device completion timestamps in its output log
   rather than trusting the `devicectl` Wi-Fi tunnel exit code alone (which
   exited `0` on a 3-minute drop in `33.8`).
   ([M-2026-11-27](measurements/2026-11-27-33-8-energy/index.md)). The
   unattended `xctrace` capture that 29.8 and 33.8 assume **fails** on a
   network-paired device, so human Power Profiler review is the release
   method until a cabled capture that does not charge the device is found.

Noise control: same OS build, Low Power Mode off, fixed brightness, other apps
closed, thermal state nominal before start, fixed network, nightly reboot;
charging state recorded with every result.

## 29.8 Validation protocol and pass or fail

Lessons from M-2026-11-11 are rules here **[design choice]**:

1. **Fresh process per case.** Each case starts a new runtime process (the
   Safari `.appex` handler on iOS/iPadOS; the persistent macOS XPC service
   `app.unpolar.macos.inference-xpc` on macOS,
   [ADR-0072](adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md));
   PID and kernel start time are recorded so a result is never attributed to
   the wrong process.
2. **Kernel peak in MiB, not samples.** Peak footprint is
   `ledger_phys_footprint_peak` in **binary MiB** (`1 MiB = 1,048,576 B`) at
   the end of the case, reporting `cap_headroom_mib = cap_mib - peak_mib` and
   `jetsam_headroom_mib = kernel_limit_mib - peak_mib`. A case that ends in a
   termination fails, with the matched kernel record attached.
3. **Repeatable or failing.** A configuration passes only after 3 consecutive
   fresh-process completions on each required device. One completed iPad pico
   run that did not repeat is not a pass.
4. **Every output checked.** Every output of every prediction is finite, and
   accelerator outputs match CPU within MODEL-05's tolerance.
5. **Like with like.** Latency is compared only between runs with the same
   artifact digest, runtime version, workload, compute settings and power
   state.
6. **Real inputs.** Release runs use tokenized fixture text and include the
   tokenizer; synthetic token IDs are allowed only in PR-tier runs. Runs use
   complete format-2 prompts rendered by the production `BasalRuntime` from
   fixture filter sets and read from the option codes, never bare text or
   another template.
7. **iOS real-load Jetsam & `mmap` thrashing telemetry (`078p`,
   [ADR-0072](adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)).**
   The iOS feasibility/qualification suite logs per item and per session:
   `phys_footprint` (peak MiB), major page faults (`ru_majflt` via `getrusage`
   and `task_events_info.pageins`), prefill latency (`p50`/`p95` ms), and
   per-question latency (`p50`/`p95` ms) after `llama_memory_seq_cp`. Mandatory
   R1 iOS release gate: **tightest admitted `>= 8 GB` mobile floor (`ADR-0085`)** under realistic Safari memory
   pressure (**12–15 active Safari tabs**), **20 sequential posts x 3–5
   filters**, **0 Jetsam kills**, and **peak `phys_footprint < 115 MiB`**.
8. **Layer-comparison and Metal unified-memory contract.** Each performance
   gate compares strictly within its own execution layer: `PERF-13` compares
   standalone `unpolar-inference` `bench/` runs against `B0-R1-065a` engine
   records, whereas `PERF-09` and `PERF-02` compare end-to-end `unpolar`
   product runs against `065a` app records; `product_overhead_mib` and
   `xpc_ipc_overhead_ms` are reported separately so product/IPC shifts are
   never conflated with engine regressions. On macOS Metal unified memory,
   caps and ledgers gate process `ledger_phys_footprint_peak`
   (`phys_footprint`, which includes dirty anonymous memory and GPU buffers
   attributed to the process), while diagnostic telemetry separately records
   resident `RSS`, GPU buffer allocation
   (`MTLDevice.currentAllocatedSize` / `mtl_current_allocated_mib`), and
   system wired delta (`wired_memory_delta_mib`).

A step fails when the candidate exceeds a hard cap, a budget's absolute `max`, or
the baseline by more than its measured `max_regression_pct`. There is no automatic
retry of a failing check. An executor may record a manual diagnostic confirmation,
but it does not erase the failure; investigate/correct the cause, then rerun the
complete affected gate. A `null` applicable budget blocks release (and R1
publication under 29.8.1). A missing required device row blocks its tier.

| Tier | Trigger | Devices | Checks |
|---|---|---|---|
| PR | Applicable product/perf closure ([section 24.2](24-github-actions-automation.md#242-how-selection-works)) | Required physical mobile floor (`floor-mobile`: `iPhone Air` first, `iPad Air M3` fallback per [ADR-0099](adr/0099-mobile-floor-preference-iphone-air-then-ipad-air-m3.md); `floor-mac` optional for `PERF-09` per [ADR-0073](adr/0073-r1-informational-perf-regressions-and-ipad-only-perf-check.md)) on `main`, nightly, release and perf/engine branches ([ADR-0064](adr/0064-architecture-review-hardening.md)) | PERF-09 (informational deltas in R1); applicable PERF-01 |
| Nightly | Schedule | Required rows (29.5) | PERF-09; applicable PERF-01, PERF-02, MODEL-05 |
| Release | Release pipeline | Required rows | PERF-09; applicable PERF-01, PERF-02, MODEL-05, sustained run, human Power Profiler review |

### 29.8.1 R1 pre-publication regression check

**[user requirement, 2026-11-18; amended 2026-12-09 by ADR-0064, 2026-12-10 by ADR-0065, 2026-12-17 by [ADR-0073](adr/0073-r1-informational-perf-regressions-and-ipad-only-perf-check.md), and 2026-12-31 by [ADR-0099](adr/0099-mobile-floor-preference-iphone-air-then-ipad-air-m3.md)]** Physical `PERF-09` / `perf-check` runs execute on the required physical mobile floor device (`floor-mobile`, single device: `iPhone Air` / `iPhone18,4` first, falling back to `iPad Air M3` / `iPad15,3`; `floor-mac` is optional in R1) on `main`, nightly, release and explicit perf/engine branches rather than blocking local `pre-push` or docs-only commits. In R1, slowdown deltas past `max_regression_pct` are recorded and reported informationally (requiring `cause` attribution) without blocking merges; merge-blocking regression enforcement moves to R2 card [PERF-R2-01](r2-delivery/tasks/PERF-R2-01-blocking-regression-gate.md). Every change gets a scope decision: app-affecting code, resources, dependencies or build/policy inputs require physical `floor-mobile` checks. A docs-only or pre-app foundation change records `not-applicable` with its actual affected-path evidence; missing tools or results for an app-affecting change on `floor-mobile` are blocked, not not applicable.

**[design choice]** Use the existing native Apple measurement tools, performance
JSON/artifacts and `make check-r1-performance`, not a new evidence service:

1. Before editing, pin the fetched `origin/main` baseline and relevant workload,
   budget and tool identities. Before publication compare the final candidate
   against that baseline on the same devices, OS/tool versions and controlled
   power/thermal/network conditions. Record both source and build digests; candidate
   binaries naturally differ from baseline binaries. Refresh after a changed base.
   Nightly/main builds use a pinned earlier accepted main baseline, not themselves.
2. Run shipped R1 workload cases: app launch/idle, extension-inert behavior,
   bridge, scrolling, settings, filter editing and inference cases as delivered
   (R1–R6 have no collection or retained-data UI cases,
   [ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md);
   R7 opt-in local pair UI is bounded in `R7-01`/`R7-03`,
   [ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)).
   Check latency, CPU, kernel peak, message/work counts, file growth, responsiveness,
   energy and thermal behavior where applicable. Do not infer energy from simulator
   timing or claim yet-unshipped cases passed.
3. Apply 29.8's repetition and failure protocol and measured protected absolute and
   `max_regression_pct` budgets. Passing a hard cap does not excuse a regression.
   Task 018 records the first physical app baseline and repeatability/budgets before
   publication; task 026a expands them. A genuinely new workload records an initial
   baseline, not a comparison pass; existing comparable cases still run. Missing
   applicable budgets or inconclusive comparisons block publication. Never replace
   a failing baseline with the candidate or adjust tolerances merely to pass.
4. Inspect the diff for an indirect risk beyond the named benchmark: for example,
   repeated site switching retaining observers, list paging scanning all history,
   or retries causing excess wakeups. Specify a bounded exploratory case and its
   expected result before running it. Record observations and promote a confirmed
   defect to a maintained regression case. This cannot prove absence of every
   unforeseen regression; unexplained slowdown/growth is investigated, not waived.
5. Report scope, baseline/candidate identities, per-device comparisons, exploratory
   evidence and pass/fail/blocked/not-applicable status before publication. CI repeats
   applicable cases on the exact pushed revision. Any later source, dependency,
   base or relevant environment change invalidates affected evidence.

The procedure applies from the first runnable app in task 018, using maintained
native commands. Task 026a extends those commands rather than postpone checks.
Task P09, which absorbed task 026b, creates and qualifies the local
`perf-check` skill in the product repository to guide the same procedure. The skill is not a measurement result or
a replacement for PERF-09's mechanical checks. Full release evidence additionally
obeys the sealed-payload rules in section 22.5.
Per-device CI invocations use `DEVICE_CLASS`; the default command requires all
rows and their aggregate outcome. Release mode takes `PAYLOAD`, consumes the sealed
candidate without rebuilding it, and uses separately identified baseline artifacts.

## 29.9 Runtime governor

Specified for the `content-filtering` and `model-management` effect shells. All
actions fail open: content stays visible and the extension shows why. Load
increments and transients come from the engine ledger of the pinned contract
and from the product ledger.

| Signal | Action |
|---|---|
| Before a model load: first evict the result cache if resident, then refuse unconditionally when `incremental_load_reservation_bytes > cap_bytes`; on first load require both `current_footprint + incremental_load_reservation_bytes <= cap_bytes` (`124 MiB` iOS `.appex`, `730 MiB` macOS XPC service) and available memory (`os_proc_available_memory()` on iOS/iPadOS; on macOS XPC service `DispatchSource.makeMemoryPressureSource` and `task_vm_info.limit_bytes_remaining` when non-zero and not `UINT64_MAX`) `>= 1.3 * incremental_load_reservation_bytes`; on reload after unload in the same PID, `os_proc_available_memory() >= 1.3 * incremental_load_reservation_bytes` admits reload only while `current_footprint <= 20 MiB` (post-unload fragmentation ceiling vs measured `5.70 MiB` in `33.4`, rejecting real leaks above `20 MiB`) | Skip ML for this request; report `ModelUnavailable(memory)` ("Paused: on-device model unavailable (memory). Nothing is dimmed.") |
| Between items: `os_proc_available_memory() < 34 MiB` (iOS/iPadOS), `DispatchSource.makeMemoryPressureSource` `.warning` (iOS/iPadOS `.appex` and macOS XPC service), or footprint above `cap_mib - 4 MiB` | Drop the result cache ([ADR-0064](adr/0064-architecture-review-hardening.md), [ADR-0072](adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)) |
| Between items: `os_proc_available_memory() < 20 MiB` (iOS/iPadOS), footprint at or above `cap_mib`, or a `DispatchSource.makeMemoryPressureSource` `.critical` event (iOS/iPadOS `.appex` and macOS XPC service; neither has `UIApplication`) | Unload the model ([ADR-0064](adr/0064-architecture-review-hardening.md), [ADR-0072](adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)) |
| A new process finds an in-flight OOM/crash marker of a process that died during inference (excluding lock-screen/suspension kills, 30.6) | Step down one level: Level 1 caps off-screen work to `min(3, lookaheadItems, windowItems)` (29.9.1), Level 2 drops all off-screen prefetch (visible only), Level 3 sends one item per native message (skipping any level that is already a no-op under current `DecisionSettings`, [ADR-0097](adr/0097-r1-advanced-inference-settings-and-local-tuning-stats.md)); two such deaths within 60 s pause ML for the page |
| Per-item latency above `max(item_latency_p95_max_ms, decisionSettings.timeoutMs)` (`max(5,000 ms, timeoutMs)`) for `governor.consecutive_slow_items_max` (`3` consecutive items in `perf/budgets.yaml`) | Step down one effective level as above (skipping no-op levels); then pause. Never skip a filter, shorten a question or cut the state (30.5). `PERF-10` still qualifies devices strictly at `5,000 ms` using R1 defaults ([ADR-0097](adr/0097-r1-advanced-inference-settings-and-local-tuning-stats.md)) |
| Thermal state serious or critical; Low Power Mode on | Pause inference (no Low Power Mode opt-in override in R1) |
| Model larger than the profile cap | `ArtifactValidation` rejects it; never loaded (MODEL-03) |

**[verified, M-2026-11-27 and M-2026-12-09; design choice, 2026-12-09]** Raw telemetry
(`iphone-candidate-d-1.jsonl` lines 6 and 13: `112.71 MB` post-decode vs
`112.84 MB` peak, `113.25 MB` at end) and the direct `GGML_BLAS=ON` vs `OFF`
build pair on the floor iPad ([M-2026-12-09](measurements/2026-12-09-review-measurements/index.md):
`113.4` vs `87.8 MiB` peak, `-25.6 MiB` / `-26.8 MB` at `1.99x` Q8_0 slowdown)
prove `ggml-blas` retains its ~26.8 MB work buffer between items until context
destruction (and releases it cleanly on unload: `5.70 MiB` post-free in `33.4`).
With the product's `2.0 MiB` steady `result-cache` entry (29.4; `handler-baseline`
is `0` so idle handler footprint is not double-counted), steady between-items
footprint on iOS can exceed 80% (`99.2 MiB`) or 90% (`111.6 MiB`) under realistic
allocations (e.g., iPhone `107.49 + 2.0 + margin`), so flat cap percentages
would clear the cache and unload the model too aggressively. Thresholds are
anchored instead to available headroom (`os_proc_available_memory()` / `cap_mib - 4 MiB`),
and `n_ubatch = 128` (`121.77 MiB` engine peak on floor iPhone leaves `< 3 MiB`
under `124 MiB`) is dropped for R1
([ADR-0064](adr/0064-architecture-review-hardening.md)). Experiment `33.4` in
the real `SafariWebExtensionHandler` on the floor iPad Air M3 **passed** at
`107.89 MiB` peak against the `124 MiB` product cap (`cap_headroom_mib = 16.11 MiB`)
and measured `180.00 MiB` Jetsam limit (`jetsam_headroom_mib = 72.11 MiB`),
satisfying the single mobile floor device requirement of
[ADR-0065](adr/0065-single-mobile-floor-device.md); if production Swift
handler qualification leaves less than `6 MiB` headroom under `124 MiB`, card `O07`
pulls into R1, and mandatory admitted >= 8 GB mobile floor real-load qualification (ADR-0085) (`078p`)
requires peak `phys_footprint < 115 MiB` (`ADR-0072`).

**[measured, 2026-11-27] The latency trigger is the right one, and its
budget must be the sustained figure.** On the floor iPhone a continuous
session settles at 5,728 ms per item against the 4,170 to 4,400 ms the same
shape takes in a fresh process, 1.30 to 1.37 times, and it gets there in about
three minutes and then stays flat for thirty
([M-2026-11-27](measurements/2026-11-27-33-8-energy/index.md)). A budget
set from single-case runs would put **every item in normal sustained use
above budget**, and this governor would step down and then pause ML during
ordinary scrolling. The budget belongs to the steady state: the owner set
`item_latency_p95_max_ms` to `5,000 ms` on 2026-12-06, well above the measured
3-question cost on short `f10` fixtures (`~1,545 ms` at `s256` inside the
`33.4` `iPad Air M3` handler; `~2,271 ms` at `s512` from Experiment C app-process
runs; [M-2026-12-09](measurements/2026-12-09-review-measurements/index.md),
[ADR-0065](adr/0065-single-mobile-floor-device.md),
[ADR-0066](adr/0066-three-ios-nine-macos-questions.md)) and `~620–720 ms` for
9 questions on `floor-mac` Metal, while card `078` benchmarks both typical
~60–80-token filters and worst-case max-length 3×313-token Polish questions at
`1,200` chars before card `079` qualifies the scroll session
([ADR-0057](adr/0057-five-seconds-per-post.md)).

**[measured, 2026-11-27] Thermal state is corroboration, not a trigger.**
The same session reached `fair` only at ten minutes and `serious` at
thirty-one, while the throughput loss was complete at three. A five-minute
session never leaves `nominal`. The row above that pauses on `serious` is
still worth keeping, because thirty minutes of inference does reach it, but
nothing should wait for it.

**Load reservation (`incremental_load_reservation_bytes`).** The sum of the
`steady` ledger entries with this `load` that are not already resident
(excluding `handler-baseline`), plus the largest `transient` entry that can be
live during the load. Steady entries count because a load allocates them; a
guard that counted only transients would reserve nothing for pico. Example
**[computed from the example ledgers, MiB per ADR-0072]**: loading pico in the
macOS persistent XPC service reserves `308.63 MiB` (`323,624,632 B`, eight
steady entries and the `36.34 MiB` first use of the weight mapping by the GPU),
so the load needs at least `401.22 MiB` available and a current footprint of at
most `421.37 MiB` under the `730 MiB` cap. That transient is charged at the
first decode, not inside the load call, and the guard still counts it, because
the first decode follows the load in the same request. Loading `pico-t` splits
engine and product reservations cleanly: `unpolar-inference` (`078`) records
the bare engine delta `engine_load_increment_bytes` in `contract/profiles.yaml`,
while the product (`072a`) finalizes `incremental_load_reservation_bytes`
(`~105.12 MiB` preliminary on `floor-ipad`, `107.89 MiB` peak minus `2.77 MiB`
idle handler baseline in `M-2026-12-09`; `macos-decision` uses `308.63 MiB`
preliminary) in `perf/memory-ledger.yaml` against the measured post-unload
Swift runtime footprint. Before loading, the guard evicts the result cache and
checks `incremental_load_reservation_bytes <= cap_bytes` (refusing
unconditionally otherwise), `os_proc_available_memory() >= 1.3 * incremental_load_reservation_bytes`
(`~136.66 MiB`; `33.4` verified `jetsam_headroom_mib = 72.11 MiB` under the
`180.00 MiB` Jetsam limit), and on first load
`current_footprint + incremental_load_reservation_bytes <= 124 MiB`. If
post-unload heap fragmentation in a long-lived PID pushes
`current_footprint + incremental_load_reservation_bytes > 124 MiB` while
`current_footprint <= 20 MiB` (explicit fragmentation ceiling vs measured
`5.70 MiB` in `33.4`, catching real memory leaks above `20 MiB`) and
`os_proc_available_memory() >= 1.3 * incremental_load_reservation_bytes`, the
handler admits reload via `os_proc_available_memory()` without manually
terminating the `.appex` process (avoiding XPC reply truncation in
`NSExtensionContext.completeRequest`).

Visible-first classification (29.9.1), batching of at most 8 items per native message,
the active-tab queue bounds
([section 30.2](30-inference-placement.md#active-tab-scheduling)),
cancellation of requests for posts that left the window and of stale requests, and a per-minute classification
cap come from `perf/budgets.yaml`.

### 29.9.1 Per-post wait: deadline, window and decision cache

**[user requirement, 2026-12-06, 2026-12-07, 2026-12-09 and 2026-12-30; design choice where marked]** Seven
device-local settings bound how long a post waits, how late completions behave,
how many posts are computed, and cache size
([ADR-0057](adr/0057-five-seconds-per-post.md), amended by
[ADR-0097](adr/0097-r1-advanced-inference-settings-and-local-tuning-stats.md)).
They are `DecisionSettings` (`schemaVersion: 2`, lossless migration from v1) of
`filter-settings`, kept on each device and never synced, housed under
Settings → **Advanced** (`NavigationLink` showing `Default` / `Custom`) with
accessible `(i)` help sheets and a confirmation-gated **Reset to defaults**
button. `decision_wait` in `perf/budgets.yaml` holds the bounds
([example](specs/budgets.example.yaml)); invalid values cannot be constructed.

| Setting | Default | Range | What it bounds |
|---|---|---|---|
| Timeout (`timeoutMs`) | 5 s | 1 to 60 s, step 1 s **[design choice]** | Per-sighting deadline (`remainingMs`) and on-time vs late boundary |
| After timeout (`lateDecisionAction`) | `keepVisibleCacheOnly` | `keepVisibleCacheOnly` \| `dimWhenReady` | Whether an in-flight decode finishing past `timeoutMs` only caches (default) or still dims the visible sighting |
| Off-screen window (`windowItems`) | 10 posts | 0 to 20, step 1 **[design choice]** | Max posts below viewport eligible after visible posts (`0` disables off-screen prefetch) |
| Priority lookahead (`lookaheadItems`) | 3 posts | 0 to 10 (`<= windowItems`) **[design choice]** | Nearest off-screen posts prioritized right after visible posts; remaining `windowItems` use idle capacity |
| Visible posts per pass (`maxVisibleItems`) | 16 posts | 1 to 16, step 1 **[design choice]** | Max visible posts admitted per `Window` snapshot |
| Per-minute cap (`classificationCapPerMinute`) | 60 posts/min | 10 to 120, step 5 **[design choice]** | Sliding-minute cap on uncached posts entering inference (cache hits excluded; returns non-retriable `capReached`) |
| Cache size (`cacheEntries`) | 2,000 entries **[design choice]** | 0 to 10,000 (any integer; UI stepper `100`; `<= 2.0 MiB`) | Max entries remembered by the handler (`0` disables caching and clears resident cache immediately) |

1. **Eligible sightings [user requirement, 2026-12-09 and 2026-12-30].** The active page's
   eligible posts are up to `maxVisibleItems` visible posts and up to `windowItems` (N)
   posts below the viewport in page order (`windowItems == 0` sends zero off-screen work).
   They are ranked: first the visible posts, by the order in which they entered the
   viewport, newest first; right after them the lookahead, the nearest
   `min(lookaheadItems, windowItems)` posts below the viewport (`0` means idle-only
   off-screen prefetch), so a post the user scrolls to already has its decision; then
   the other posts below up to `windowItems`, which get work only while no visible or
   lookahead work waits or runs and the governor has not stepped down (29.9) **[design choice]**. The content script
   orders a page's items by visual layout position (`boundingClientRect.top`,
   breaking ties by `left` then `compareDocumentPosition`) read from
   `IntersectionObserverEntry.boundingClientRect` without forced reflows — not
   by `compareDocumentPosition` alone, because virtualized feeds such as X
   recycle containers in arbitrary DOM tree order using CSS `translateY`
   ([ADR-0064](adr/0064-architecture-review-hardening.md)). A post is below
   the viewport when its top edge is at or past the viewport's bottom edge,
   observed with an `IntersectionObserver` whose root margin extends below
   the viewport; virtualized feeds may mount fewer than N posts below, so
   effective lookahead is `min(N, mountedBelowCount)` **[design choice]**. A post entering the
   viewport gets a new sighting and a fresh deadline. An off-screen
   sighting's work is admitted when the background puts it in a native
   message, and its deadline is that moment plus the timeout.
   Refreshing the list alone never extends a deadline or retries an
   expired sighting. On `Activated` the page starts a new list.
2. **Pending and in flight.** Every `ItemBatch` message piggybacks the
   compact `Window(token, sequence, visible, below)` snapshot (at most `16`
   visible + `20` below IDs, carrying no post text) plus optional
   `prefetchedEnteredViewportDelta` (default `0`, zero extra messages,
   [ADR-0097](adr/0097-r1-advanced-inference-settings-and-local-tuning-stats.md)),
   eliminating cross-message ordering deadlocks between `Window` and `ItemBatch`
   ([ADR-0064](adr/0064-architecture-review-hardening.md)). Standalone
   `Window(token, sequence, visible, below)` updates are sent only when
   eligibility or priority changes while no `ItemBatch` is being dispatched
   (at most one standalone update outstanding).
   The handler takes only the newest sequence for the current activation,
   never blocks its serial executor waiting for a separate `Window` message,
   and enforces a native-side queue bound independent of the non-persistent
   background's counters. Background startup sends `Supersede(newToken)`
   before dispatching new batches so zombie work from an unloaded background
   instance cancels cleanly. Each item carries its sighting ID and relative
   `remainingMs` (clamped to `[0, timeoutMs]` and converted to
   `ContinuousClock.Instant` in Swift, avoiding wall-clock jumps), beside the
   activation token. A newer window invalidates queued work in either
   process. The background sends only one off-screen item at a time, one per
   message, and only when no visible work waits or runs: the lookahead first,
   then the other posts below, nearest first.
   Visible work arriving during an off-screen decode goes next, as soon as
   the current decode finishes.
3. **Admission checks, control bypass, and decoupled model load.** The handler checks the
   cache first (bypassed when `cacheEntries == 0`). Model loading is decoupled from per-post admission deadlines:
   `Activated` sends a dedicated native `Warmup(token)` message: on iOS/iPadOS
   its `NSExtensionContext` stays open during a cold load (never returning
   before loading completes, using a short ~3 s synchronous cap because task
   `023` confirmed Safari serializes `sendNativeMessage`, section 30.9 item 11,
   rather than risking `.appex` `SIGSTOP`),
   while on macOS one-time load/shader compilation stays bounded by
   `decision_wait.load_warmup_timeout_ms` (default 15,000 ms) — returning
   immediately when resident — while control messages
   (`GetSiteStatus`, `SetSiteFiltering`, `SetFiltering`, `MarkSeen`, `Supersede`) bypass
   the serial inference executor (under Safari's verified `sendNativeMessage`
   serialization, popup `GetSiteStatus` shows `Paused(warmingUp)` immediately
   from JS `background`'s local `warmingUp` flag, while queued native control
   calls wait at most one decode during `ItemBatch` or the active `Warmup`). Visible items still in the viewport when cold `Warmup(token)`
   finishes receive a fresh `timeoutMs` decision window (not consumed by
   one-time cold shader/model load, while the popup displays `Warming up`
   (`Paused(warmingUp)`) during warmup); a first sighting also ensures loading proceeds under
   `load_warmup_timeout_ms`, preventing cold-start livelock when
   `cold_load_ms + decode_ms > timeout_ms`
   ([ADR-0064](adr/0064-architecture-review-hardening.md)). Handler state
   (`DecisionEngine`, LRU cache, serial executor, `latestActivationToken`,
   per-minute post cap, stats accumulator) lives
   in a process-wide `static let shared` singleton so new `beginRequest(with:)`
   instances reuse resident state. Once the model is resident, before starting a decode the handler checks the activation,
   window, per-minute uncached-post cap (`classificationCapPerMinute`, returning
   non-retriable `UndecidedReason.capReached` when exhausted), and remaining
   monotonic deadline. It always drops queued work if `remainingMs <= 0`;
   predictive drop (`remainingMs < lastDecodeMs`, using the profile's measured
   decode cost on the first resident decode) runs under default
   `lateDecisionAction == .keepVisibleCacheOnly` and is disabled under
   `.dimWhenReady` ([ADR-0097](adr/0097-r1-advanced-inference-settings-and-local-tuning-stats.md)).
   At governor **Level 1** (29.9) it answers posts of `below` past
   `min(3, lookaheadItems, windowItems)` `expired` without a decode, at
   **Level 2** every post of `below`, and at **Level 3** at most one visible
   item per native message (step-down skips immediately past any level that
   produces zero reduction under current settings: e.g., `windowItems ==
   lookaheadItems == 2` jumps straight from Level 0 to Level 2; `windowItems ==
   0` with `maxVisibleItems > 1` jumps to Level 3; `windowItems == 0` with
   `maxVisibleItems == 1` jumps straight to `Paused`) **[design choice]**.
   A decode that started finishes.
4. **Reply early.** Safari takes one reply per message. On mobile
   (`ios-decision`), default to returning all ready cache hits plus **at most one
   uncached decode** per `ItemBatch` response (returning the remaining eligible
   items as `deferred`), so a ready visible item `v1` never expires past 5 s
   while `v2` decodes. On macOS, if the next decode would push a ready result
   past its deadline, reply with the ready result and return the remaining work
   as `deferred`. Requeue those sightings with their original deadlines and
   current eligibility.
5. **Expiry and re-entry.** Expired work waits for a new sighting. A post
   decided while off screen enters the viewport already dimmed or not and
   needs no new work. An undecided off-screen post that enters the viewport
   gets visible priority and checks the same probability cache, including
   results of prefetch.
6. **Presentation after the timeout.** Under default
   `lateDecisionAction == .keepVisibleCacheOnly`, a decision completing after a
   visible post's `timeoutMs` enters the probability cache (unless
   `cacheEntries == 0`) and returns `UndecidedReason.lateCacheOnly` without
   dimming the visible post ([ADR-0057](adr/0057-five-seconds-per-post.md),
   [ADR-0064](adr/0064-architecture-review-hardening.md)). Under user-selected
   `lateDecisionAction == .dimWhenReady` ([ADR-0097](adr/0097-r1-advanced-inference-settings-and-local-tuning-stats.md)),
   the native handler returns the normal `PresentationCommand(dim)` and the
   page-side guard bypasses only the `timeout_ms` deadline check while still
   enforcing current sighting ID, post/page generation, combined effective
   revision, and manual-reveal precedence (`REQ-REVEAL-PRECEDENCE`). A reply for
   an old sighting cannot change presentation, with one exception, which is this
   rule's only home: a decision for a post's off-screen sighting applies as
   soon as it arrives while that sighting, or the visible sighting that
   directly followed it when the post entered the viewport and before that
   visible sighting's timeout expired (or after expiry under `.dimWhenReady`),
   is current and the post generation is current, so the post scrolls into view
   already dimmed or not **[user requirement, 2026-12-09 and 2026-12-30]**. It
   never applies after the post has left the viewport and the window. A post
   decided below the viewport sends no item when it enters it (background
   binds its local `prefetchedEnteredViewportDelta` counter to the
   `decisionSettingsRevision` under which it was observed and discards it
   whenever `decisionSettingsRevision` advances on any refresh action —
   `updateWaitSettings`, `reEvaluateCached`, `reClassify`, or `stopAndReveal` —
   while `.appex` ignores deltas on stale-revision messages). `item_latency_p95_max_ms` (`5,000 ms`)
   measures per-item decode time at R1 defaults; worst-case 5-answer Polish
   filter latency at up to 3 questions on `floor-mobile` and up to 9 on
   `floor-mac` is verified in card 079 ([ADR-0065](adr/0065-single-mobile-floor-device.md),
   [ADR-0066](adr/0066-three-ios-nine-macos-questions.md)).

7. **The cache.** The probability cache of
   [section 9](09-data-architecture.md#cache-identity-and-lifetime) is one
   least-recently-used list in the handler, stored as a compact flat
   value-type layout (32-byte combined SHA-256 key, fixed `[Float; 5]`
   probabilities and `UInt32` intrusive prev/next indices in a contiguous
   array, ~72–96 bytes per entry, under 1.0 MiB at 10,000 entries;
   [ADR-0064](adr/0064-architecture-review-hardening.md)). When `cacheEntries == 0`,
   the cache is disabled and cleared immediately; otherwise every decode's
   probabilities enter it, whether its post ends up dimmed or not, on screen
   or below it, and whether or not its reply is still presented
   **[user requirement, 2026-12-09]**. On any `reEvaluateCached` cache miss
   (whether due to `cacheEntries == 0`, eviction, or `.appex` recycling), the
   handler emits `clearDim` fail-open without silently decoding
   ([section 6](06-plugin-architecture.md#activation-on-a-page)). A hit moves its entry to the front; a
   new entry goes to the front, and when the list holds the user's size, or
   its own count of key, value and per-entry bytes would pass the 2.0 MiB of
   ledger entry `result-cache`, entries leave from the back. Lowering the
   size evicts from the back at once. The governor still drops the whole
   cache under the memory-headroom signal of 29.9. A PERF-01 case with a
   full cache checks the byte bound.
8. **Where the settings are read.** The handler reads `DecisionSettings`
   from its atomic App Group revision file with each native message. The
   background gets the unified `DecisionWaitSettingsDTO` in the native answer to the
   combined revision check of
   [section 6](06-plugin-architecture.md#activation-on-a-page) item 4, which runs
   on visibility change, window focus/tab activation (qualified on macOS;
   iPadOS Split View remains `missing`/unobserved in task `023`) and before a newly started background sends its first
   `Activated`, and passes them to the content script with every answer to
   that check and with `Activated`, so a change made in the app applies when
   Safari's page is next focused or shown.

Example **[computed from M-2026-12-09, ADR-0065 and ADR-0066, defaults]**. On the
required mobile floor (`iPad Air M3`, `33.4`), 3 questions at `s256` take about
`1,545 ms` (`967 ms` prefill + `3 × 192.5 ms`); on `floor-mac` Metal, 9
questions take about `620 ms`. A user opens a page with v1 to v3 on screen and
p1 to p12 below it. The visible posts go first: v1, v2 and v3 are all decided
within `~4.6 s` on `floor-ipad` (`~1.9 s` on `floor-mac`), well under the `5.0 s`
timeout; on an optional slower iPhone Air (`~2.1 s` for 1 question, `~2.9 s` for
3), v1 and v2 complete before `5.0 s` while v3 may expire and stay undimmed until
revisit. Right after visible posts, the lookahead p1 to p3 follows, one post at
a time, and each is dimmed or not while still below the viewport. With nothing
else waiting, the engine goes on with p4 to p10, one at a time. When the user
scrolls down one post, p1 enters the viewport already decided, and the lookahead
moves to p2 to p4, whose undecided posts go next after any visible work.

**[computed] The cost of visible first.** The posts below wait for the visible
ones. On `floor-ipad` at 3 questions, p1 is decided about `6.2 s` after the page
opens (`~2.5 s` on `floor-mac` at 9 questions), so a user who scrolls faster than
one decode per post sees undecided posts enter with visible priority. Under
memory or latency pressure the governor's first step-down (29.9) stops the posts
below beyond the lookahead, and the next stops the lookahead too, whatever N is;
the user's minimum of 1 does not bound it.

## 29.10 Field data without telemetry and local tuning statistics

No performance data leaves the device through unpolar. Xcode Organizer shows
energy, hang and launch reports from users who opted in to share analytics with
developers through Apple. MetricKit payloads, including memory exceptions, may
be shown on a local diagnostics screen; they are not uploaded.

**[user requirement, 2026-12-30; ADR-0097]** To help users tune Settings →
**Advanced** without draining battery or performance, `SafariWebExtensionHandler`
(`.appex`, sole writer on both iOS/iPadOS and macOS; `072m` XPC service stays
unchanged) maintains a fixed ~256 B in-memory accumulator
(`InferenceRuntimeStats`: 8-bucket latency histogram `<0.5 s` to `>=15 s`,
decode count/sum, on-time/late-dim-sent/late-not-dimmed/expired, cache
hits/misses/evictions/size, off-screen prefetched vs scrolled-into-view via
piggybacked `prefetchedEnteredViewportDelta`, visible waited on uncached, and
governor/minute-cap/memory/thermal/Low Power throttle counters observable by
`.appex`) using only the `ContinuousClock` durations already measured on the
hot path (zero timers, zero extra hot-path syscalls, zero per-post disk writes,
zero wall-clock timestamps, zero text/domains). `.appex` loads existing
`Sensitive/inference-stats-g<N>.json` at most once per PID (on cold singleton
init or lazily before its first flush, zero per-request reads) so flushed
totals survive `.appex` process recycling (including macOS `.appex` recycles
while `072m` XPC stays warm), reads `statsResetGeneration` directly from
`DecisionSettingsRecord` (already read per request), and flushes atomically
(`temp + rename(2)`) to generation-scoped App Group
`Sensitive/inference-stats-g<resetGeneration>.json` (`isExcludedFromBackup` on
all platforms, `NSFileProtectionComplete` on iOS/iPadOS) only when dirty on
natural boundaries (`>= 30 s` or `>= 50` events per `decision_wait.stats_flush`,
local `.appex` LRU cache-drop pressure, in-process model unload on iOS/iPadOS,
or `.appex` `SIGTERM`), silently ignoring lock-time error `257` or `ENOSPC`
without failing inference or transitioning to `Paused(locked)`. **Reset stats** (and `041a` local reset)
atomically increments `statsResetGeneration` inside `DecisionSettingsRecord`
and best-effort unlinks older `g<M>` files; Settings reads only `g<current>`,
so an in-flight `.appex` flush at `g<N>` can never overwrite or resurrect reset
stats. On its next message, `.appex` adopts `N+1` in memory (zero extra
filesystem ops, discarding pre-reset `prefetchedEnteredViewportDelta`) and
prunes older `g<M>` files only on its next coalesced flush. Pure domain
functions compute p50/p95 and up to 2 localized hints once `decodedCount >= 20`
([ADR-0097](adr/0097-r1-advanced-inference-settings-and-local-tuning-stats.md)).

**Acceptance:** the handler caps and the product ledger exist in
`perf/budgets.yaml` and `perf/memory-ledger.yaml`, and the model caps,
envelope and engine ledger in the pinned contract's `profiles.yaml`; a model
one byte over a cap fails MODEL-01 locally,
MODEL-02 in GitHub Actions and MODEL-03 in a unit test; a ledger over the cap fails
PERF-03; the load guard refuses the pico load when available memory is below
1.3 times its load reservation, including the Metal first-use transient, and
when footprint plus reservation exceeds `730 MiB` on the macOS XPC service; repacking, Metal on iOS, a
Mac item without GPU execution evidence or two sequences in one
`llama_decode` fail PERF-08; a NaN readout fails MODEL-05; a per-item native message
or a decode failure never unloads the model; a seeded slowdown fails PERF-01 on a required
floor device (`floor-mobile` or `floor-mac`, [ADR-0065](adr/0065-single-mobile-floor-device.md));
no required device row is skipped silently.
