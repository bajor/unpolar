---
id: "065a"
trail: H
repository: github.com/bajor/unpolar
depends_on: ["065"]
owner_gate: true
status: Planned
---
# 065a. Capture the full R1 physical-device performance baseline (macOS, iPadOS, iOS) and publish it on a dedicated `unpolar-performance` page before R2

**[user requirement, 2026-12-25 UTC]** Mandatory final R1 gate and **hard
prerequisite before any R2 card starts** (`PERF-R2-01`, `POL-R2-01`,
`CI-R2-01`, `DEAD-R2-01`, `ARCH-SYNC-R2-01`, `BMB-R2-01`, `ENG-06`, and the
entire R2 Rust engine track `ENG-01`..`ENG-06` and `PERF-R2-02`). Before R2
begins building the project's own Rust engine
([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md),
[ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md)), run a
complete, repeatable speed, latency, memory, page-fault, scroll-session, and
energy/thermal benchmark suite of the shipped R1 release (`065`, `llama.cpp` +
`BasalRuntime`) on **all three physical Apple devices** — **macOS**
(`floor-mac`), **iPadOS** (`floor-ipad`), and **iOS** (`floor-iphone`) — freeze
the raw records as the canonical shipped-R1 reference baseline **`B0-R1-065a`**
(distinct from `B0-078`, which starts the R1 optimization trajectory in `O01`),
and publish the results on a dedicated page in
`github.com/bajor/unpolar-performance` (committed and pushed to `main`) so
every R2 engine milestone (`PERF-13`, `O15`) can be compared 1:1 against the
shipped R1 baseline.

> **Why all three devices are mandatory here:** Daily R1 CI/PR gates require
> one mobile floor device (`floor-mobile`: iPad or iPhone) plus `floor-mac`
> ([ADR-0065](../../adr/0065-single-mobile-floor-device.md)). This one-time
> end-of-R1 reference freeze intentionally requires **all three physical
> devices — Mac, iPad, and iPhone — with zero simulator substitution**, so R2
> engine comparisons cover every shipped Apple platform class without blind
> spots.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Task 065 (shipped R1 release)](065-authorized-release.md)
- [Task 079 (R1 inference performance qualification)](079-inference-performance-qualification.md)
- [Task 078p (iOS real-load Jetsam & `mmap` protocol)](078p-ios-real-load-jetsam-mmap-qualification.md)
- [Task P01a (`unpolar-performance` publication rules)](P01a-performance-reports-for-every-repository.md)
- [Device coverage](../../29-device-performance.md#295-device-coverage),
  [Metrics and benchmarks](../../29-device-performance.md#297-metrics-and-benchmarks), and
  [Validation protocol](../../29-device-performance.md#298-validation-protocol-and-pass-or-fail)
- [ADR-0057](../../adr/0057-five-seconds-per-post.md),
  [ADR-0065](../../adr/0065-single-mobile-floor-device.md),
  [ADR-0066](../../adr/0066-three-ios-nine-macos-questions.md),
  [ADR-0072](../../adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md),
  [ADR-0076](../../adr/0076-r2-engine-platforms-and-per-configuration-performance-matrix.md), and
  [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)
- Downstream R2 consumers:
  [PERF-R2-01](../../r2-delivery/tasks/PERF-R2-01-blocking-regression-gate.md),
  [PERF-R2-02](../../r2-delivery/tasks/PERF-R2-02-engine-configuration-performance-matrix.md), and
  [ENG-01](../../r2-delivery/tasks/ENG-01-ios-rust-staticlib-and-tokenizer-memory-spike.md)

## Required physical device matrix

| Platform | Device class | Physical hardware | Shipped R1 profile(s) to measure | Languages |
|---|---|---|---|---|
| macOS | `floor-mac` | MacBook Air M4 16 GB (`Mac16,12`) | `macos-decision` (persistent XPC + Metal) and `macos-cpu-ref` (CPU reference for R2 Metal-vs-CPU comparisons) | `en`, `pl` |
| iPadOS | `floor-ipad` | iPad Air M3 (`iPad15,3`) | `ios-decision` (real `SafariWebExtensionHandler` `.appex`) | `en`, `pl` |
| iOS | `floor-iphone` | iPhone Air (`iPhone18,4`) | `ios-decision` (real `SafariWebExtensionHandler` `.appex`) | `en`, `pl` |

All three rows are **required** by default. Never substitute a simulator, and
never silently omit iPhone because iPad passed (or vice versa).

**Contingency clauses (`SG-12`):**
- **(a) macOS-only R1 release:** if R1 ships macOS-only per
  [section 25](../../25-roadmap.md) /
  [section 18](../../18-risks-and-unknowns.md), `065a` records `floor-mac` and
  explicitly marks the iOS/iPadOS rows as `deferred-until-iOS-qualification`
  (never as passing or simulated) so R2 macOS work can proceed cleanly.
- **(b) Unpaired physical `iPhone Air` (`floor-iphone`) at R1 close:** if
  physical `iPhone Air` (`floor-iphone`) is not yet paired in the lab when R1
  closes, the owner may record an explicit signed `POL-01` exception moving
  `floor-iphone` to `optional` until paired (recording `floor-iphone` as
  `not measured` rather than deadlocking R2 start, and backfilling it as soon
  as the device joins the lab).

## Deliver

1. **Pin the exact shipped R1 provenance.**
   Record the exact release commit SHAs, tags, and artifact digests from task
   `065` across `github.com/bajor/unpolar`, `github.com/bajor/unpolar-inference`
   (`DecisionKit` tag), and `github.com/bajor/unpolar-sites` (`@unpolar/sites`
   tag), together with the exact bundled model identifiers and SHA-256 digests
   (`basal-omni-pico` on macOS, winning R1 qualified `pico-t` (`Q4_K_M`,
   `Q5_K_M`, or `Q8_0` per `071e`) on iPadOS and iOS),
   plus `device_model`, `os_version`, `os_build`, and Xcode build version on
   each of the three physical devices. Include zero device UDIDs, personal
   names, signing identities, credentials, or local machine paths.
2. **Run the complete physical R1 speed and performance suite on Mac, iPad, and iPhone.**
   Execute under the statistical and thermal protocol of
   [section 29.8](../../29-device-performance.md#298-validation-protocol-and-pass-or-fail)
   and [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)
   (minimum 3 fresh processes per case, `warmup >= 3`, `measured >= 20`,
   inter-row thermal cooldown on fanless Apple Silicon, aggregating latency by
   `median` across processes and memory / `ru_majflt` by `max`, separately for
   `en` and `pl`, with `tools/device-lock` serializing physical device access
   and wireless `devicectl` `systemCrashLogs` `.ips` + completion timestamp
   checks):
   - **Model load latency:** cold load (`model_load_cold_ms`), warm load
     (`model_load_warm_ms`), and `cold_to_warm_ratio`.
   - **Inference speed and latency percentiles:** `state_prefill_p50_ms`,
     `state_prefill_p95_ms`, `state_prefill_p99_ms`, `item_latency_p50_ms`,
     `item_latency_p95_ms`, `item_latency_p99_ms`, and throughput (`tokens/s`
     and `items/min`) for:
     - `1` and `3` questions on iPhone and iPad (`ios-decision`),
     - `1`, `3`, and `9` questions on Mac (`macos-decision` and `macos-cpu-ref`),
     - both typical prompts (~60–80 tokens) and worst-case prompts (longest
       allowed Polish question with 5 answers ~313 tokens at the `1,200`-char /
       `2,400 B` state window).
   - **Binary MiB memory (`phys_footprint`) and `mmap` paging (`078p`):**
     `ledger_phys_footprint_peak` during load and inference,
     `cap_headroom_mib` (against `124 MiB` on iOS/iPadOS `.appex` and `730 MiB`
     on macOS XPC), `jetsam_headroom_mib` (against `180 MiB` on iPhone and
     iPad), **`product_overhead_mib`** (end-to-end app/extension
     `phys_footprint` minus standalone engine peak, isolating product wrapper
     overhead), post-unload footprint (verifying `<= 20 MiB`), `ru_majflt`
     major page faults under real load, and on macOS Metal
     `wired_memory_delta_mib`, **`xpc_ipc_overhead_ms`** (`NSXPCConnection`
     round-trip delta between `SafariWebExtensionHandler` and
     `app.unpolar.macos.inference-xpc`), plus verified GPU execution.
   - **End-to-end scroll sessions and sustained energy/thermal behavior (`PERF-02`):**
     300 s battery scroll sessions separately on `fixture_pages.x` and
     `fixture_pages.instagram` on Mac, iPad, and iPhone recording item coverage,
     post-3-minute p95 latency (capturing steady-state thermal throttling on
     fanless devices), handler restarts (`0`), thermal state transitions, and
     sustained energy (macOS `IOPSCopyPowerSourcesInfo` + human `Power Profiler`
     review; iPad and iPhone human `Power Profiler` / `powerlog` review).
   - **Reference output parity snapshot for R2:** save the R1 reference answer
     probabilities and option-logit outputs on the fixed EN + PL benchmark
     corpus so R2 engine milestones (`ENG-04b`, `ENG-05`, `PERF-R2-02`) can
     verify output parity alongside speed and memory deltas.
3. **Freeze the raw reproducible baseline records in the source repositories.**
   Commit immutable, machine-readable measurement records (with exact
   reproduction commands, raw statistics, units, OS/device metadata, and R1
   commit SHAs) under:
   - `github.com/bajor/unpolar/performance/measurements/` (product end-to-end
     and scroll-session R1 baseline for `PERF-R2-01` and R1-vs-R2 comparisons),
   - `github.com/bajor/unpolar-inference/docs/measurements/` (engine-level R1
     reference **`B0-R1-065a`** baseline per `(profile x device x language)`
     for `ENG-01`..`ENG-06`, `PERF-R2-02`, and `O15`),
   and push both verified `main` commits before publishing the summary page.
4. **Publish the R1 device baseline on a dedicated page in `github.com/bajor/unpolar-performance` (commit to `main` and push).**
   In `github.com/bajor/unpolar-performance`:
   - Create a dedicated Polish page `src/baseline-r1.html` (published at
     `https://bajor.github.io/unpolar-performance/baseline-r1.html`), register
     it in `data/pages.json`, and link it clearly from `src/index.html`,
     `src/postep.html`, and `src/silnik-r2.html` as the frozen R1 baseline
     against which the R2 Rust engine is compared.
   - Structure `src/baseline-r1.html` following `unpolar-performance/AGENTS.md`
     (natural Polish with `bro-model` clarity, `zmierzone` tags on every
     number, monochrome ink-on-paper SVG charts via `data/charts.json` and/or
     `src/diagrams/*.svg`, and `<p class="sources">` linking directly to the
     merged `main` measurement records in `unpolar` and `unpolar-inference`):
     - side-by-side platform tables for **macOS (MacBook Air M4)**,
       **iPadOS (iPad Air M3)**, and **iOS (iPhone Air)** across `en` and `pl`,
     - speed & latency breakdown (cold/warm load, prefill p50/p95/p99, item
       latency p50/p95/p99 for 1/3/9 questions, typical vs worst-case 313-token
       PL, throughput),
     - memory & paging headroom (`ledger_phys_footprint_peak` in binary `MiB`,
       `product_overhead_mib`, cap and Jetsam headroom, post-unload footprint,
       `ru_majflt`, and macOS `xpc_ipc_overhead_ms`),
     - 300 s X and Instagram scroll-session, thermal, and energy summary,
     - exact reproduction commands and frozen R1 commit/model provenance, plus
       an explicit R1-vs-R2 comparison template column ready to receive R2 Rust
       engine measurements.
   - Run `bro-visual-review` (`bro-model` pass + monochrome SVG checks +
     independent fresh-subagent review), update `data/meta.json` (`as_of` and
     merged `source_commits`) and `data/sync-manifest.json`, run
     `make build && make check`, commit directly to `main`, and
     `git push origin main`.
5. **Owner review and handoff.**
   Record the merged commit SHAs and live URL
   (`https://bajor.github.io/unpolar-performance/baseline-r1.html`) in the
   delivery handoff and obtain explicit owner sign-off (`owner_gate: true`)
   unblocking the R2 start gates.

## Verification and evidence

- All three physical devices (`Mac16,12`, `iPad15,3`, `iPhone18,4`) have
  complete `en` and `pl` measurement records committed on `main` in `unpolar`
  and `unpolar-inference` with zero simulator rows, zero missing metrics, and
  zero private identifiers (no UDIDs, user paths, or credentials).
- Every numeric value on `https://bajor.github.io/unpolar-performance/baseline-r1.html`
  matches its cited source record verbatim; `make build && make check` passes
  in `github.com/bajor/unpolar-performance` and strict
  `verify_performance_sync.py all` passes in `unpolar-architecture`.
- The dedicated page is live on GitHub Pages from `main` and linked in the
  site navigation (`data/pages.json`).

## Stop conditions

Missing physical hardware outside the explicit `Contingency clauses (SG-12)`
above, incomplete `en`/`pl` rows, simulator substitution, unmeasured
energy/thermal sign-off, broken `make check` in `unpolar-performance`,
unpushed commits, or missing owner sign-off blocks completion and **blocks
starting any R2 card**. Never fabricate, extrapolate, or copy iPad numbers
onto iPhone (or vice versa), and never start R2 engine implementation
(`PERF-R2-01` / `ENG-01`+) until `B0-R1-065a` is frozen and published on
`main`.

## Acceptance

Accept this task (unblocking R2) only when:
1. Full R1 physical speed, latency, memory (including `product_overhead_mib`
   and macOS `xpc_ipc_overhead_ms`), `mmap`, scroll-session, and
   energy/thermal benchmarks (`B0-R1-065a`) are completed and recorded on
   **macOS (MacBook Air M4)**, **iPadOS (iPad Air M3)**, and **iOS (iPhone
   Air)** for both `en` and `pl` (unless an explicit contingency clause (a) or
   signed `POL-01` exception (b) above is recorded).
2. Immutable source baseline records are committed and pushed to `main` in
   `github.com/bajor/unpolar` and `github.com/bajor/unpolar-inference`.
3. The dedicated baseline page (`src/baseline-r1.html`) is published,
   verified (`make build && make check` + `bro-visual-review`), committed, and
   pushed to `main` in `github.com/bajor/unpolar-performance`.
4. The owner explicitly approves the frozen R1 baseline (`owner_gate: true`).
