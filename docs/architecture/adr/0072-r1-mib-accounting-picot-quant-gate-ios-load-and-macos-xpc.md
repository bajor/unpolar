---
type: ADR
status: Accepted
amends: "ADR-0022 (macos-decision runtime runs in a persistent XPC service rather than inside the ephemeral SafariWebExtensionHandler process), ADR-0023 (standardizes all memory caps, ledgers, and headroom formulas on binary MiB), ADR-0064 (aligns MiB unit consistency, adds pico-t quantization/vocabulary benchmark gate, and adds iOS real-load Jetsam/mmap thrashing qualification gate), ADR-0065 (retains iPad Air M3 as automated CI floor-mobile while adding a mandatory 6 GB RAM iPhone real-load Safari pressure release gate for iOS R1)"
amended_by: "0075 (R2, with ANE-01, ships before the talk)"
---
# ADR-0072: R1 MiB memory standardization, `pico-t` quantization/vocab benchmark gate, iOS real-load Jetsam/`mmap` gate, and persistent macOS XPC inference service

**Amended on 2026-12-18 UTC by
[ADR-0075](0075-r2-before-the-talk-and-one-rust-engine.md):** R2, with
ANE-01, ships after R1 and before the June 2027 talk; where the text below
says "post-June 2027", ADR-0075 moves it before the talk.

## Context

Pre-implementation architecture review of the R1 inference pipeline (targeting
the June 2027 Data Science Summit technical presentation under
[ADR-0055](0055-inference-only-until-dss-2027.md)) identified four structural
gaps across memory accounting, iOS model quantization/vocabulary quality
verification, realistic iOS memory-pressure qualification, and macOS Safari
extension process lifecycle:

1. **MiB vs. MB unit inconsistency.** Existing specs and docs mixed binary
   `MiB` (`2^20 = 1,048,576` bytes) with decimal `MB` (`10^6` bytes):
   - Experiment `33.4` on `iPad Air M3`
     ([M-2026-12-09](../measurements/2026-12-09-review-measurements/index.md))
     recorded peak `107.89 MiB` (`113.13 MB`) against the kernel Jetsam limit
     `180.00 MiB` (`188,743,680` bytes = `188.74 MB`), yielding `72.11 MiB`
     Jetsam headroom (`180.00 - 107.89`).
   - Meanwhile, the product cap was written as `130 MB` (`123.98 MiB`), which
     juxtaposed `72.11 MiB` (Jetsam headroom) next to `130 MB` (decimal product
     cap) without an explicit formula distinguishing product-cap headroom
     (`cap_mib - peak_mib`) from kernel Jetsam headroom
     (`kernel_limit_mib - peak_mib`).
   - Similar mixing appeared in macOS caps (`730 MB` vs. `1,000 MiB`), artifact
     caps (`600 MB` / `900 MB`), ledger rows, and governor thresholds.
2. **Unquantified `pico-t` quantization and Polish vocabulary-trim impact.**
   `M-2026-11-24` showed global-rank `pico-t` inflated Polish tokens by
   `1.39x–1.43x` and shifted probabilities by up to `0.320` (PL) / `0.384`
   (EN), while R1 lacked a reproducible CLI benchmark harness comparing
   `pico-t` quantization variants (`Q8_0`, `Q5_K_M`, `Q4_K_M`) against macOS
   `basal-omni-pico` (`Q8_0`) on calibration (ECE, Brier), policy flip rate
   under `FilterGate.covers`, and Polish tokenization inflation / UTF-8
   byte-fallback.
3. **Missing real-load iOS Jetsam and `mmap` thrashing gate.** Single-process
   `33.4` feasibility runs on an 8 GB iPad Air M3 did not stress `mmap` weight
   page-cache eviction (`ru_majflt` / pageins) or Safari tab pressure on a
   constrained 6 GB RAM iPhone.
4. **Cold-start penalty when Safari recycles the macOS `.appex` handler.**
   Hosting `BasalRuntime` (`llama.cpp` + Metal) directly inside macOS
   `SafariWebExtensionHandler` exposes users to repeated Metal pipeline /
   model-load / KV-cache cold starts (`4.67 s` first compile, `155–168 ms`
   warm load + reload churn) whenever macOS recycles the extension handler.

R1 remains strictly inference-only (`ADR-0055`), with **Deterministic
Inference qualification** ([section 35](../35-deterministic-inference.md),
[ADR-0061](0061-deterministic-inference-in-r2.md)) and **Core ML / ANE
(`MLState`) fallback backend** ([ANE-01](../r2-delivery/tasks/ANE-01-coreml-ane-mlstate-backend.md))
explicitly scoped to **R2** (post-June 2027).

## Decision

### 1. Standardize all memory accounting on binary `MiB` (`phys_footprint`)

- Every memory metric, cap, ledger summary, benchmark log, and test assertion
  in `DecisionKit` (`contract/profiles.yaml`), product specs
  (`perf/budgets.yaml`, `perf/memory-ledger.yaml`), and live architecture docs
  uses **binary MiB** (`1 MiB = 1,048,576 bytes`) measured from kernel
  `phys_footprint` / `ledger_phys_footprint_peak`. Historical measurement files
  under `docs/measurements/` retain their raw recorded values verbatim.
- Every report and assertion uses explicit headroom formulas:
  - `cap_headroom_mib = cap_mib - peak_mib`
  - `jetsam_headroom_mib = kernel_limit_mib - peak_mib`
- Standardized R1 caps (preserving exact physical byte budgets on iOS without
  silently raising caps):
  - **`ios-decision` peak handler cap:** **`124 MiB`** (`130,023,424` bytes,
    binary equivalent of prior `130 MB` = `123.98 MiB`, `68.9%` of the
    measured `180.00 MiB` Jetsam limit). For `33.4` (`107.89 MiB` peak):
    `cap_headroom_mib = 124.00 - 107.89 = 16.11 MiB` (`14.11 MiB` with
    `2.0 MiB` result cache) and
    `jetsam_headroom_mib = 180.00 - 107.89 = 72.11 MiB`.
  - **`macos-decision` peak service cap:** **`730 MiB`** (`765,460,480` bytes),
    enforced directly on the persistent macOS XPC service process (`M-2026-12-09`
    Metal `u128` feasibility peak `224.9 MiB` -> `cap_headroom_mib = 505.1 MiB`).
  - **Model artifact file caps:** **`572 MiB`** (`599,785,472` bytes;
    `pico-t` = `548.95 MiB`, headroom `23.05 MiB`) for `ios-decision` and
    **`858 MiB`** (`899,678,208` bytes; stock `pico` = `774.23 MiB`, headroom
    `83.77 MiB`) for `macos-decision`.
  - **Product cache and governor thresholds:** `result-cache` `2.0 MiB`;
    between-items cache drop at `< 34 MiB` available or `> cap_mib - 4 MiB`;
    unload at `< 20 MiB` available or `>= cap_mib`; post-unload fragmentation
    ceiling `<= 20 MiB` (vs. measured `5.70 MiB` in `33.4`).

### 2. Add `pico-t` quantization & vocabulary benchmark harness (`071b`)

- `DecisionKit` (`github.com/bajor/unpolar-inference`, card
  [071b](../r1-delivery/tasks/071b-picot-quantization-and-vocab-benchmark.md))
  ships a reproducible CLI and test harness (`decisions benchmark-quant`) that
  evaluates `pico-t` quantized variants (**`Q8_0`**, **`Q5_K_M`**,
  **`Q4_K_M`**) against the macOS `basal-omni-pico` (`Q8_0`) reference on a
  bilingual PL/EN golden evaluation set conforming to
  [picot-benchmark-golden.schema.json](../specs/picot-benchmark-golden.schema.json)
  (deterministic synthetic PL/EN fixture scaffold checked into git; real
  200–300 post evaluation set dropped at `bench/fixtures/picot-golden-pl-en.jsonl`).
- The harness exports JSON and Markdown tables containing:
  - **Calibration:** 10-bin Expected Calibration Error (`ECE`, `delta_ece` vs.
    macOS `Q8_0` reference) and Brier score.
  - **Policy impact:** `FilterGate.covers` Decision Flip Rate at thresholds
    `0.5`, `0.7`, and `0.85`, plus `p95` absolute probability drift.
  - **Polish vocabulary trimming impact:** Token Inflation Ratio
    (`tokens(pico-t) / tokens(pico)`) and UTF-8 byte-fallback rate on Polish
    samples.
- **Pass/fail gates enforced in code:**
  - Decision Flip Rate at `0.7`: `<= 2.0%` (`0.02`)
  - Calibration drift (`Delta ECE`): `<= 0.02`
  - Polish Token Inflation Ratio: `<= 1.15x`
  - Polish UTF-8 Byte-Fallback Rate: `<= 5.0%` (`0.05`)
- Keeps `DecisionKit` training-free (`ADR-0055`) and keeps `DecisionEngine` /
  `ModelAdmission` policy-free (`FilterGate` flip metrics execute only inside
  the benchmark harness).

### 3. Add iOS real-load Jetsam & `mmap` thrashing qualification protocol (`078p`)

- Extend the iOS feasibility/qualification harness (`bench/`, cards
  [078](../r1-delivery/tasks/078-decision-runtime-qualification.md) and
  [078p](../r1-delivery/tasks/078p-ios-real-load-jetsam-mmap-qualification.md))
  to log per-item and per-session:
  - `phys_footprint` current and peak (**MiB**, `ledger_phys_footprint_peak`)
  - Major page faults (`ru_majflt` via `getrusage` and
    `task_events_info.pageins`) to detect `mmap` weight thrashing
  - Prefill latency (`p50` / `p95` ms)
  - Per-question latency (`p50` / `p95` ms) after `llama_memory_seq_cp`
- **Mandatory R1 iOS release gate:** scripted and documented qualification on a
  **6 GB RAM iPhone** under realistic Safari memory pressure (**12–15 active
  Safari tabs**), **20 sequential posts x 3–5 filters** (`3` = `ADR-0066`
  production cap, `4–5` = stress margin), requiring **0 Jetsam kills** and
  **peak `phys_footprint < 115 MiB`** (`cap_headroom_mib > 9.00 MiB`,
  `jetsam_headroom_mib > 65.00 MiB`). Automated CI `device-lab` continues using
  `iPad Air M3` (`ADR-0065`), while R1 iOS release sign-off requires this 6 GB
  iPhone gate (failing or missing it restricts R1 TestFlight beta to macOS-only
  per `ADR-0064` / `ADR-0069`).

### 4. Move macOS `macos-decision` runtime to a persistent XPC service (`072m`)

- **Contract invariance:** `DecisionKit` (`DecisionEngine`) and product
  `InferencePort` remain unchanged at the contract level, and zero `llama.cpp`
  types cross the XPC boundary or leak into `content-filtering` /
  `filter-settings` (`DEP-01`).
- **Process topology:** On macOS, `SafariWebExtensionHandler` (`.appex`) stays
  a thin native bridge that checks durable App Group state (`AgreementState`,
  `FilterRevision`, `EffectiveStateRevision`) and delegates inference calls
  over `NSXPCConnection` to a sandboxed persistent XPC service
  (`app.unpolar.macos.inference-xpc`) hosting `BasalRuntime` (`llama.cpp` +
  Metal, `n_gpu_layers = -1`, reading `basal-omni-pico-Q8_0` read-only from
  `UnpolarBundledModel.framework`).
- **Cold-start elimination:** Recycling `SafariWebExtensionHandler` no longer
  drops the compiled Metal pipeline, mapped model, or warm state inside the XPC
  service.
- **Budget and recovery:** The **730 MiB** `phys_footprint` budget, wired-page
  verification (`host_statistics64`), load guard, `DispatchSource` memory
  pressure handler, and atomic crash marker are enforced directly on the XPC
  service process; XPC interruption/invalidation fails open without blocking
  Safari.

### 5. R1/R2 scope boundary

- R1 stays strictly inference-only (`ADR-0055`, no training or personalization).
- **Deterministic Inference qualification** (`DEC-03`, `DTI-01`..`DTI-03`,
  [section 35](../35-deterministic-inference.md)) and **Core ML / ANE
  (`MLState`) fallback backend**
  ([ANE-01](../r2-delivery/tasks/ANE-01-coreml-ane-mlstate-backend.md)) remain
  explicitly scoped to **R2** (post-June 2027) as future `InferencePort` /
  `DecisionEngine` milestones.

## Consequences and verification

- Specs (`budgets.example.yaml`, `decision-profiles.example.yaml`,
  `memory-ledger.example.yaml`, `picot-benchmark-golden.schema.json`,
  `r1-delivery-contract.yaml`) and docs (`01`, `04`, `07`, `08`, `10`, `18`,
  `20`, `25`, `29`, `30`, `33`, `34`, `35`, `36`) align on MiB units, explicit
  headroom formulas, the `pico-t` quantization gate, iOS real-load
  qualification, and macOS XPC persistence.
- New R1 cards `066m`, `071b`, `078p`, and `072m` (with inline `-bdd` specs)
  and R2 card `ANE-01` integrate cleanly into the DAG with zero cycles and zero
  topological inversions (`verify_architecture.py all`, `next_ticket.py --check`).
- Sibling `github.com/bajor/unpolar-performance` must be refreshed via
  `refresh-limits` after merging these updates to `main`.
