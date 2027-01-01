---
type: ADR
status: Accepted
amends: "0076 (swaps R3/R4 engine matrix activation order so R3 runs Apple-first optimization with future cross-platform compatibility checks and R4 adds Windows/Linux/Android builds + Vulkan/Android optimization pass; adds DEV-REACH-01 cross-host physical reachability preflight), 0084 (adds RULESET-R2-01 and DEV-REACH-R2-01 plus gate DEV-REACH-01 to R2 before REL-R2-01, and swaps R3 and R4 release order while keeping R5..R8 unchanged), 0085 (enforces R3 future cross-platform compatibility checks preserving Alignment::Page16K/Page4K and MOD-01 isolation prior to R4 multi-platform expansion), 0089 (moves multi-platform Chrome & Firefox limits research and native builds from R3 to R4 R4-01..R4-08 after R3 Apple-first engine optimization, keeping R4-08 as R5 unlock), 0091 (moves Apple-first OSIE catalog-driven engine optimization from R4 to R3 R3-00a..R3-08 with mandatory future cross-platform compatibility checks, while Windows/Linux Vulkan and Android arm64 CPU optimizations execute in R4 R4-05), 0092 (adds DEV-REACH-01 cross-host local/SSH/Rex physical device reachability preflight across all host/device combinations while preserving zero self-hosted GitHub Actions runners), 0093 (shifts Firefox desktop + Android arm64 companion delivery from R3 to R4 R4-01..R4-08 and Android arm64 CPU optimization into R4-05 while preserving non-blocking Android deferral), 0094 (renames Linux optimization supervisor to next-ticket-r3 in R3-00a, moves OSIE completion and Apple-first optimization factory to R3 R3-00a..R3-08 with promote/r3-* + promote/r4-* support, and operationalizes GitHub Branch Rulesets + Linux cgroups v2 in R2 RULESET-R2-01)"
amended_by: "0099 (floor-mobile defaults to physical iPhone Air iPhone18,4 first, falling back to physical iPad Air M3 iPad15,3), 0100 (extends linux-opt-host over Rex to all Rust workloads and all Linux-testable checks across R1-R8; forbids local Rust on floor-mac)"
---
# ADR-0095. Swap R3 and R4 (Apple-first engine optimization first, multi-platform second), `RULESET-R2-01`, and cross-host device reachability gate (`DEV-REACH-01`)

## Context

After shipping [ADR-0094](0094-r2-autonomous-perf-hillclimbing-guardrails-and-r4-linux-multitrack-factory.md)
(autonomous performance hill-climbing guardrails in R2 and the multi-track
Linux optimization factory for `github.com/bajor/open-source-inference-engines`),
the owner raised three concrete operational and sequencing requirements
**[user requirement, 2026-12-28 UTC]**:

1. **Swap R3 and R4 so Apple-first engine optimization runs immediately after
   R2 (`REL-R2-01`), BEFORE multi-platform expansion:**
   - Optimizing `github.com/bajor/unpolar-inference` first on Apple (`iOS/iPadOS`
     ARM64 CPU + `macOS` Metal/CPU, with parallel screening on `linux-opt-host`)
     means every desktop and Android target brought up in the subsequent
     multi-platform release inherits an already-fast, memory-trimmed Rust
     engine on day one instead of building multi-OS baselines against an
     unoptimized engine and re-qualifying everything twice.
   - **R3** runs **Apple-only physical verification (`floor-mac` Mac +
     `floor-mobile` iPad Air M3)** while developing and screening engine
     optimizations on **Linux (`linux-opt-host`)**, giving strong, measured
     Apple optimization material for the mid-2027 milestone.
   - **Zero Windows or Android variants are built or tested in R3:** because
     R3 already compiles and tests every portable crate on
     `x86_64-unknown-linux-gnu` (`linux-opt-host`) and enforces `MOD-01` crate
     DAG isolation (zero Apple-only leakage into `unpolar-core` / `admission` /
     `arena` / `tokenizer` / `runtime` / `ffi`, plus parameterized
     `Alignment::Page16K` / `Page4K`), R3 preserves future cross-platform
     compatibility *architecturally* without spending R3 effort on Windows or
     Android builds/variants. Windows (`windows-decision`), Linux desktop
     (`linux-decision`), Android (`android-decision`), and Windows/Linux Vulkan
     + Android `arm64` CPU optimization (`R4-05`) all live in **R4**.
   - **Explicit Linux-vs-Mac ticket split + host-match preflight (`DEV-REACH-01`):**
     every R3 optimization card declares its `execution_host` (`linux-opt-host`
     for `R3-00a`, `R3-00b`, `R3-02`..`R3-05`; `floor-mac` for `R3-01`,
     `R3-06`, `R3-07b`, `R3-08`) and `required_devices`, and `DEV-REACH-01`
     explicitly checks whether a ticket is being launched on Mac or Linux
     before dispatching or running any trial.
2. **Operationalize GitHub Branch Rulesets and Linux cgroups v2 (`RULESET-R2-01`):**
   - [ADR-0094](0094-r2-autonomous-perf-hillclimbing-guardrails-and-r4-linux-multitrack-factory.md)
     depends on two host/platform controls that repository commits alone cannot
     create: (a) GitHub Branch Rulesets on `github.com/bajor/unpolar-inference`
     requiring `verify-opt-trial-guard` by exact name on `main` (with workflow
     pinned to trusted `main`) and blocking force-pushes + branch deletions on
     `opt/**`, and (b) Linux user-session cgroups v2 delegation (`systemd-run
     --user --scope -p MemoryMax=10G`) on `linux-opt-host`.
   - These need a dedicated owner-gated R2 ticket (`RULESET-R2-01`) with an
     automated drift verifier (`tools/check_rulesets.py`) rather than an
     informal checklist item.
3. **Verify cross-host physical device reachability across all combinations
   before running any device-requiring ticket (`DEV-REACH-01` / `DEV-REACH-R2-01`):**
   - Multi-host execution (`floor-mac`, `linux-opt-host`, `floor-linux`,
     `floor-windows`, plus tethered/wireless `floor-mobile` `iPad Air M3`,
     optional `floor-iphone`, and `floor-android`) creates a real failure mode:
     a supervisor or agent dispatches a ticket requiring physical device `D`
     from executing host `H` where `D` is offline, locked, or cannot be driven
     from `H` (for example, `linux-opt-host` cannot run `xcrun devicectl` or
     Apple Metal natively unless bridged to `floor-mac` over SSH/Rex, whereas
     `floor-mac` drives `iPad Air M3` directly over USB/localNetwork).
   - Burning agent turns before checking `(executing_host -> target_device)`
     reachability wastes quota and produces misleading half-finished runs. A
     deterministic, machine-readable preflight gate (**`DEV-REACH-01`**) must
     verify every `(executing_host -> target_device)` combination BEFORE
     dispatching or measuring, failing closed with an explicit status code and
     actionable remediation.

## Decision

### 1. Swap Release R3 and Release R4 (R5–R8 untouched)

```text
+-----------------------------------------------------------------------------+
| Release Order After ADR-0095 (R5..R8 unchanged; R4-08 still unlocks R5)     |
+-----------------------------------------------------------------------------+
| R1 (Safari + llama.cpp) -> R2 (Own Rust engine + OPT-GUARD-01 + RULESET +  |
|                            DEV-REACH-01, REL-R2-01)                         |
|   -> R3: Apple-first Engine Optimization from open-source-inference-engines |
|          (R3-00a Linux factory -> R3-00b OSIE N=4 -> R3-01 catalog gate ->  |
|           R3-02..R3-06 CPU/GDN/Mem/Pool/Metal + future x-plat compat checks |
|           -> R3-07b Apple PERF-13/TCB-01/078p + x-plat compat promotion     |
|           -> R3-08 sign-off & R4 unlock)                                    |
|   -> R4: Multi-Platform Chrome & Firefox (Win11/Linux/macOS + Android arm64)|
|          (R4-01 limits gate -> R4-02 Win/Lin engine + R4-03 MV3/host +      |
|           R4-04 desktop E2E + R4-06 Android arm64 + R4-07 Android app/FF +  |
|           R4-05 Win/Lin Vulkan & Android arm64 opt pass -> R4-08 sign-off   |
|           & R5 unlock)                                                      |
|   -> R5 (BYOM/ANE/Sites) -> R6 (CUDA/Open Tuning) -> R7 -> R8               |
+-----------------------------------------------------------------------------+
Legend: `->` release/gate ordering; `x-plat` = cross-platform compatibility.
```

- **Release R3 (Apple-first engine optimization + future cross-platform
  compatibility):**
  - Cards: `R3-00a` (Linux multi-track supervisor `next-ticket-r3` & Ryzen 5
    2600X / RTX 2060 host provisioning, depending on `REL-R2-01`,
    `RULESET-R2-01`, `DEV-REACH-R2-01`), `R3-00b` (OSIE pre-triage of `88`
    unchecked entries & `N = 4` parallel analysis completion), `R3-01` (HARD
    R3 CATALOG & PROFILING GATE, `owner_gate: true`), `R3-02` (CPU quantized
    GEMM/panel dequant/runtime ISA dispatch), `R3-03` (18-layer GDN CPU
    prefill & fusions), `R3-04` (memory footprint, zero-init elimination,
    drift-bounded KV/GDN state compression), `R3-05` (P-core threadpool,
    37-token prefix reuse, cold-start prefetch), `R3-06` (macOS Apple Metal
    optimizations), `R3-07b` (authoritative Apple physical `PERF-13` + `TCB-01`
    + `078p` + future cross-platform compatibility promotion via
    `promote/r3-<YYYY-MM-DD> -> main` with `git bisect` and 3-repo docs,
    `owner_gate: true`), and `R3-08` (R3 Apple-first engine optimization
    release sign-off, `unpolar` integration, `unpolar-performance` publication,
    and **R4 unlock**, `owner_gate: true`).
  - **Explicit Linux-vs-Mac ticket split in R3 (`execution_host` + `DEV-REACH-01`):**
    - **Linux development & screening tickets (`execution_host: linux-opt-host`,
      `required_devices: ["linux-opt-host"]`):** `R3-00a`, `R3-00b`, `R3-02`,
      `R3-03`, `R3-04`, `R3-05` — implement and screen CPU/GDN/memory/threadpool
      candidates in parallel worktrees on `linux-opt-host` onto
      `opt/linux-frontier`.
    - **Mac + iPad authoritative Apple tickets (`execution_host: floor-mac`,
      `required_devices: ["floor-mac"]` or `["floor-mac", "floor-mobile"]`):**
      `R3-01` (catalog freeze & post-R2 Apple + Linux baseline), `R3-06` (macOS
      Metal backend optimization on `floor-mac`), `R3-07b` (authoritative Apple
      physical `PERF-13` + `TCB-01` + `078p` verification on **Mac + iPad
      only**, `git bisect`, `promote/r3-<YYYY-MM-DD> -> main`, and 3-repo docs),
      and `R3-08` (R3 release sign-off on Mac + iPad and R4 unlock).
    - Every ticket launch verifies via `DEV-REACH-01` whether the current host
      is Mac (`floor-mac`) or Linux (`linux-opt-host`) and whether all
      `required_devices` (e.g., `floor-mobile` `iPad Air M3` from `floor-mac`)
      are reachable before starting work.
  - **Architectural cross-platform hygiene in R3 (zero Windows/Android variants tested in R3):**
    every R3 trial and `R3-07b` promotion proves:
    1. Clean `cargo check` and `cargo test --workspace` + `MODEL-05` parity on
       `x86_64-unknown-linux-gnu` (already exercised on `linux-opt-host`)
       alongside Apple `floor-mac` + `floor-mobile` (`iPad Air M3`);
    2. Zero Apple-only headers, Metal/Accelerate/Foundation/Darwin-only
       syscalls, or `#[cfg(target_os = "macos" | "ios")]` leaks into
       platform-agnostic crates (`unpolar-core`, `unpolar-admission`,
       `unpolar-arena`, `unpolar-tokenizer`, `unpolar-ggml-runtime`,
       `unpolar-ffi` ABI), keeping Apple-specific hooks isolated in
       `crates/backend-ggml-metal` or portable `cfg`-gated shims (`MOD-01`);
    3. Preserved page-alignment parameterization (`Alignment::Page16K` /
       `Page4K`) with zero hardcoded `4096` or `16384` constants in shared code.
    4. **Windows (`windows-decision`) and Android (`android-decision`) variants
       are NOT built, tested, or qualified in R3** — they enter cleanly in R4
       (`R4-01`..`R4-08`).
  - **Deferred from R3 to R4:** Vulkan (`backend-ggml-vulkan`, `coopmat`) and
    Android `arm64` physical optimization trials are cataloged in `R3-00b` /
    `R3-01` as tagged R4 candidates and executed in **R4** (`R4-05`) once R4
    adds `windows-decision`, `linux-decision`, `android-decision`, and their
    floor devices.
- **Release R4 (Multi-platform Chrome & Firefox + Vulkan/Android optimization):**
  - Cards: `R4-01` (HARD R4 LIMITS & DESIGN GATE, `depends_on: ["R3-08"]`,
    `owner_gate: true`), `R4-02` (Windows 11 & Linux native Rust engine builds
    inheriting R3's optimized engine + `PERF-13` baselines), `R4-03` (Desktop
    Chrome & Firefox MV3 WebExtensions, Rust `unpolar-host`, and `PLAT-01`),
    `R4-04` (Windows, Linux, and macOS Chrome & Firefox desktop builds,
    installers, Authenticode signing, and E2E qualification), `R4-06` (Android
    `arm64` `16 KiB` engine profile `android-decision` and `floor-android`
    `PERF-13` baseline), `R4-07` (Android companion app, authenticated
    `127.0.0.1` loopback, Firefox for Android MV3 extension, and `floor-android`
    E2E), **`R4-05`** (Windows 11 / Linux Vulkan backend optimizations —
    pipeline cache, push constants, `coopmat` screened on RTX 2060 and verified
    on no-dGPU `floor-windows`/`floor-linux` — plus Android `arm64` CPU
    optimization pass under `OPT-GUARD-01`, `OPT-01`, `DEV-REACH-01`, and
    `promote/r4-<YYYY-MM-DD> -> main` with 3-repo docs; `depends_on: ["R4-02",
    "R4-06"]`), and **`R4-08`** (R4 multi-platform release sign-off, CWS/AMO/
    desktop/Android publication, `unpolar-performance` publication, and **R5
    unlock**, `depends_on: ["R4-04", "R4-05", "R4-07"]`, `owner_gate: true`).
  - **Non-blocking Android deferral rule preserved intact:** if the owner
    explicitly defers Android in `R4-01`, `R4-01` removes `"R4-06"` from
    `R4-05`'s `depends_on`, removes `"R4-07"` from `R4-08`'s `depends_on`, AND
    removes `"floor-android"` from `R4-05` and `R4-08`'s `required_devices`
    (with `DEV-REACH-01` additionally honoring `optional_if_r4_01_deferred:
    true`), leaving `R4-06`/`R4-07` `Deferred` with dated deferral notes
    referencing `R4-01` (never falsely marked `Done`), so Android deferral
    never blocks `R4-05`, `R4-08`, desktop Chrome + Firefox delivery, or R5
    unlock.
- **Stable chapter and ADR filenames:** `docs/37-cross-platform-and-browser-limits.md`
  (now Release R4), `docs/38-r4-engine-optimization.md` (now Release R3
  Apple-first + R4 Vulkan/Android pass), and historical ADR filenames such as
  `0094-r2-autonomous-perf-hillclimbing-guardrails-and-r4-linux-multitrack-factory.md`
  keep their existing file paths so historical ADR links and external
  `unpolar-performance` citations never break.

### 2. Dedicated R2 ruleset & cgroups ticket (`RULESET-R2-01`)

Add `RULESET-R2-01` (`release: R2`, `trail: R2`, `owner_gate: true`,
`depends_on: ["OPT-GUARD-R2-01"]`, gating `REL-R2-01` and `R3-00a`) to:
1. Configure GitHub Branch Rulesets on `github.com/bajor/unpolar-inference`
   enforcing:
   - `main`: required status check `verify-opt-trial-guard` (exact name),
     `ci-gate`, `policy-approval` on `protected-paths`, and guard workflow
     pinned to trusted `main`;
   - `opt/**`: forbid force-push AND restrict branch deletions (while keeping
     pre-Tier-4 manifest pushes unblocked by required status checks);
   - `promote/**`: restrict branch creation and push strictly to repository
     owner/maintainers AND forbid force-push + branch deletions (preventing
     agents from spoofing `promote/r3-YYYY-MM-DD` / `promote/r4-YYYY-MM-DD`).
2. Add an automated read-only audit script (`tools/check_rulesets.py`, wired
   into `next-ticket-r3 --doctor` and `REL-R2-01`) querying GitHub Rulesets
   via `gh api` so silent ruleset drift fails closed before any autonomous
   hill-climbing run.
3. Verify Linux user-session cgroups v2 delegation (`systemd-run --user --scope
   -p MemoryMax=10G`) on `linux-opt-host` (when available; or record deferred
   host-side verification to `R3-00a --doctor` if `linux-opt-host` is provisioned
   after R2, while GitHub rulesets are mandatory in R2 before `REL-R2-01`).

### 3. Cross-host physical device reachability preflight gate (`DEV-REACH-01` / `DEV-REACH-R2-01`)

Introduce blocking gate **`DEV-REACH-01`** in R2 via card `DEV-REACH-R2-01`
(`release: R2`, `trail: R2`, `owner_gate: false`, `depends_on: ["PERF-R2-02"]`,
gating `REL-R2-01` and `R3-00a`) and normative contract
[`docs/specs/device-reachability.example.yaml`](../specs/device-reachability.example.yaml):

```text
+-----------------------------------------------------------------------------+
| DEV-REACH-01 Cross-Host Reachability Matrix (executing_host -> target)      |
+-------------------+--------+--------+--------+--------+--------+------------+
| Executing Host \  | floor- | floor- | floor- | linux- | floor- | floor-     |
| Target Device     | mac    | mobile | iphone | opt    | linux  | win / andr |
+-------------------+--------+--------+--------+--------+--------+------------+
| floor-mac         | LOCAL  | DIRECT | DIRECT | BRIDGE | BRIDGE | BRIDGE/ADB |
| linux-opt-host    | BRIDGE | BRIDGE | BRIDGE | LOCAL  | BRIDGE | BRIDGE/ADB |
| floor-linux       | BRIDGE | BRIDGE | BRIDGE | BRIDGE | LOCAL  | BRIDGE/ADB |
| floor-windows     | BRIDGE | BRIDGE | BRIDGE | BRIDGE | BRIDGE | LOCAL/ADB  |
+-------------------+--------+--------+--------+--------+--------+------------+
Legend: LOCAL = self; DIRECT = USB/LAN devicectl; ADB = direct USB/TCP adb or
bridge; BRIDGE = SSH/Rex bridge to owner host driving target (fail-closed if
bridge host offline or target disconnected/locked/unsupported).
```

- **Deterministic preflight before dispatch or measurement:** any ticket or
  command declaring `required_devices: [...]` (or resolving required floor
  devices from `engine-perf-matrix.yaml` / `opt-trial-guard.yaml`) runs
  `device_reachability_check.py --ticket <id> --host <executing_host> --json`
  (and `cargo xtask opt-trial --check-reachability`) BEFORE claiming a ticket
  or executing a run.
- **Explicit status taxonomy (never silent simulator substitution):**
  - `reachable_local`: target IS the executing host (validated via hardware
    product/model/ISA probe) or directly attached (`devicectl` paired +
    unlocked + Developer Mode enabled for `floor-mobile`/`floor-iphone`; `adb`
    authorized `arm64-v8a` for `floor-android`);
  - `reachable_via_bridge:<bridge_host>`: executing host reaches `<bridge_host>`
    via configured SSH/Rex non-interactive transport AND `<bridge_host>`
    confirms live `reachable_local` probe for the target device (e.g.,
    `linux-opt-host -> floor-mac -> floor-mobile` `iPad Air M3`);
  - `unreachable_offline`: target or required bridge host is powered off,
    disconnected, unpaired, or locked (exits non-zero with exact owner
    remediation steps);
  - `host_cannot_drive_target`: executing host lacks both native toolchain/
    transport AND any configured bridge to drive the target (e.g., bare Linux
    attempting Apple `devicectl`/Metal without a reachable `floor-mac` bridge);
  - `locked_busy`: target is reachable, but its OS lock (`tools/device-lock` /
    `tools/bench-lock`) is currently held by another active run (waitable vs
    fail-fast depending on `--wait` flag).
- **Zero self-hosted GitHub Actions runners ([ADR-0092](0092-local-only-device-testing-and-withdraw-self-hosted-runners.md)):**
  all probes and bridges execute strictly over local host/LAN/SSH/Rex tools,
  never via GitHub-hosted or self-hosted Actions runners.

## Consequences

- **Positive:**
  - Apple users (`iOS/iPadOS` + `macOS` Safari) receive the full OSIE-driven
    engine speedup immediately in R3 without waiting on Windows/Linux/Android
    browser packaging and store approvals.
  - R4 desktop Chrome/Firefox and Android companion builds inherit the faster,
    smaller R3 engine from their very first baseline, reducing duplicated
    qualification work.
  - Future cross-platform compatibility checks in R3 prevent Apple-specific
    shortcuts from silently breaking Linux/Windows/Android portability.
  - `RULESET-R2-01` closes the operational gap between repo-committed
    `OPT-GUARD-01` code and enforced GitHub Branch Rulesets + Linux cgroups v2.
  - `DEV-REACH-01` eliminates wasted autonomous runs caused by disconnected,
    locked, or cross-host-unreachable physical devices across every host/device
    combination.
  - Keeping `R4-08` as R4's closure card preserves R5–R8 DAG dependencies with
    zero downstream churn.
- **Trade-offs:**
  - Desktop Chrome/Firefox and Firefox for Android shift by one release slot
    (from R3 to R4).
  - Vulkan (`coopmat`) and Android `arm64` CPU optimization trials wait for R4
    (`R4-05`), because their target profiles and floor hardware are introduced
    in R4 (`R4-01`, `R4-02`, `R4-06`).
  - R2 adds two focused cards (`RULESET-R2-01`, `DEV-REACH-R2-01`; `22 -> 24`
    active R2 cards in `docs/r2-delivery/tasks/`), both small and bounded
    before `REL-R2-01`.
