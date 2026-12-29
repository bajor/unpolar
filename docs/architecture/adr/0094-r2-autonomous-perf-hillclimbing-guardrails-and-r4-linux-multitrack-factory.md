---
type: ADR
status: Accepted
amends: "0076 (extends PERF-13 with R2 autonomous hill-climbing gate OPT-GUARD-01, serialized bench-lock, and two-stage opt/linux-frontier -> Apple main promotion), 0084 (adds OPT-GUARD-R2-01 and blocking gate OPT-GUARD-01 to R2 after PERF-R2-02 and FV-03, gating O12 and REL-R2-01 without delaying ENG-01..ENG-05), 0085 (adds opt-hillclimb draft skill, cargo xtask opt-trial, pre-commit/pre-push anti-tamper hooks, and CI verify-opt-trial-guard job), 0091 (expands R4 with Linux multi-track supervisor R4-00a, pre-triaged parallel OSIE analysis completion R4-00b, N=3 worktree optimization execution onto opt/linux-frontier, authoritative Apple PERF-13 promotion + bisect R4-07b, and mandatory 3-repo documentation), 0092 (keeps local-only physical verification: Linux optimization server runs local next-ticket-r4 supervisor and local benchmarks with zero self-hosted GitHub Actions runners; Apple floor devices remain local-only merge authority for main), 0093 (preserves Android arm64 CPU in R4 cross-platform qualification alongside Apple, Windows, and Linux)"
amended_by: "0095 (moves Linux optimization supervisor next-ticket-r3, OSIE analysis completion, and Apple-first optimization factory to R3 R3-00a..R3-08 with future cross-platform compatibility checks; moves Windows/Linux Vulkan and Android optimization to R4 R4-05; operationalizes GitHub Branch Rulesets + Linux cgroups v2 in R2 RULESET-R2-01 and cross-host device reachability preflight in DEV-REACH-R2-01)"
---
# ADR-0094: R2 autonomous performance hill-climbing guardrails (`OPT-GUARD-01`) and R4 Linux multi-track optimization factory (`opt/linux-frontier -> main`)

## Context

**[user requirement, 2026-12-27 UTC]** Once the modular Rust inference engine
(`github.com/bajor/unpolar-inference`) lands in R2 (`ENG-01`..`ENG-05b`) and
later enters dedicated cross-platform optimization in R4 (`ADR-0091`,
`R4-01`..`R4-08`), autonomous coding agents need to climb performance metrics
(`M1` latency, `M2` peak memory, `M5` energy) rapidly and in parallel without
ever breaking functionality, weakening formal/memory invariants, introducing
numerical drift, tampering with tests/baselines/budgets, or regressing another
platform or language (`en` vs `pl`, `ios-decision`, `macos-decision`,
`windows-decision`, `linux-decision`, `android-decision`).

Furthermore, the product owner provisioned a dedicated local Linux server for
parallel optimization analysis, builds, formal checks, and screening
benchmarks:

- **CPU:** AMD Ryzen 5 2600X (`6` physical cores / `12` hardware threads, Zen+,
  AVX2 + FMA, no AVX-512, `2 × 3`-core CCX with `16 MiB` L3)
- **Motherboard:** MSI B450 Tomahawk (non-MAX, `MS-7C02`)
- **RAM:** `32 GiB` DDR4 (`4 × 8 GiB`, mixed Crucial 2666 + Corsair 3200
  running at `2666 MT/s`; `~30.5 GiB` OS-usable)
- **GPU:** NVIDIA RTX 2060 (`6 GiB` VRAM, Turing TU106, Vulkan 1.3 +
  `VK_KHR_cooperative_matrix` / `coopmat1`; CUDA stays deferred to R6
  `ENG-R6-01`)
- **Storage:** Crucial P3 Plus `4 TB` NVMe (PCIe 3.0 x4 on B450; high capacity
  for parallel `git worktree`s and cloned engine repositories, QLC flash
  benefiting from shared `sccache` + `CARGO_HOME` to avoid redundant writes)

Key architectural constraints:

1. **Linux x86_64 cannot build or measure Apple targets:** the Ryzen 5 2600X
   server cannot run `xcodebuild`, `ios-decision` ARM64 (`iPad Air M3`,
   `124 MiB` cap / `< 115 MiB` real-load gate `078p`), or `macos-decision`
   Apple Silicon Metal (`Mac16,12`). Therefore Linux cannot be the sole merge
   authority for `main` without risking silent Apple regressions.
2. **Concurrent compilation destroys benchmark validity:** DDR4-2666 bandwidth
   and Zen+ L3 cache are the exact bottlenecks of `Q8_0` quantized GEMM and
   18-layer Gated DeltaNet CPU prefill. Running benchmarks while sibling tracks
   compile Rust/C++ or run `Kani`/`TSan` contaminates latency and variance.
3. **Unfinished `open-source-inference-engines` catalog:** at `origin/main`
   commit `8f4d729`, `analyses/README.md` has `19` completed engine analyses
   and `88` unchecked entries (`[ ]`), mixing high-signal native engines
   (`PowerServe`, `InferLLM`, `quant.cpp`, `TinyChatEngine`, `mistral.rs`,
   `MLX Swift LM`, `FastLLM`, `torchchat`, `PMetal`, `Z-Ant`, etc.) with
   excluded JS/WASM browser engines and thin API wrappers.
4. **Zero self-hosted GitHub Actions runners ([ADR-0092](0092-local-only-device-testing-and-withdraw-self-hosted-runners.md)):**
   all local Linux server orchestration runs via a local multi-track supervisor
   (`next-ticket-r4`, the Linux counterpart of macOS `next-ticket-r1`) and local
   git hooks / verification skills — never via a self-hosted GitHub Actions
   runner.

## Decision

### 1. R2 guardrails for safe autonomous performance hill-climbing (`OPT-GUARD-01`, `OPT-GUARD-R2-01`)

Add blocking gate **`OPT-GUARD-01`** ([section 20.3](../20-enforcement.md#203-gate-catalog),
`Stage: C P B I`, R2+) and R2 card
[`OPT-GUARD-R2-01`](../r2-delivery/tasks/OPT-GUARD-R2-01-autonomous-perf-hillclimbing-guardrails.md)
(`depends_on: ["PERF-R2-02", "FV-03"]`, gating `O12` and `REL-R2-01` without
delaying `ENG-01`..`ENG-05`) in `github.com/bajor/unpolar-inference`:

- **Worktree-isolated trial runner (`cargo xtask opt-trial`):** executes every
  candidate optimization inside an isolated `git worktree` against a mandatory
  pre-run hypothesis manifest (`perf/trials/<trial-id>.yaml`, schema in
  [`opt-trial-guard.example.yaml`](../specs/opt-trial-guard.example.yaml))
  recording catalog/lead citation, target metric, predicted delta, refutation
  criterion, and touched crates. Runs four fail-fast verification tiers:
  1. **Fast anti-tamper & structural tier (`~30 s` warm-`sccache` target):**
     runs the anti-tamper checker from the **trusted merge-base** (`main` or
     `opt/linux-frontier` base, never from the candidate `opt/*` tree) reading
     `<merge-base>:perf/opt-trial-guard.yaml`, rejecting any edit on `opt/*`
     branches to `xtask/**`, `tools/**`, `.agents/skills/**`, `.cargo/**`,
     `rust-toolchain*`, `engine-build-config.yaml`, `engine-perf-matrix.yaml`,
     `perf/perf-matrix-baselines/**`, `perf/parity-ref-*`,
     `perf/debug-tap-ref-*`, `perf/opt-trial-guard.yaml`,
     `formal/hardware-tcb.yaml`, `formal/kani/**`, `formal/tla/**`,
     `contract/**`, `bench/fixtures/**`, `clippy.toml`, `deny.toml`,
     `[workspace.lints]` in `Cargo.toml`, `.githooks/**`, `.github/**`, any
     deletion/mutation of existing `perf/trials/**` or `docs/measurements/**`
     records (append-only), or any removal/weakening of existing test
     assertions (`TINV-01`). Also runs `FMT-01`, `LINT-01` (zero inline
     `#[allow]`, zero `unwrap`/`expect`/`panic`), `PURE-01`, `MOD-01`
     (`cargo xtask check-modularity`), and `BUILD-01` (`check-config`,
     `check-ffi-header`, `ggml.patches[]` `verify_test` & active patch cap).
  2. **Functional & numerical parity tier (`~3 min` warm-`sccache` target):**
     full `cargo test --workspace`, `trybuild` iOS feature-wall tests,
     `strict-alloc-audit` (`0 B` Rust heap allocation in `eval_item`), `TOK-02`
     3-tier + EN/PL `PromptFitPort` checks, `DEC-01` format-2 golden prompt
     tests, `DEAD-01` fast scan, and **`MODEL-05` non-chaining numerical
     parity** against frozen references (`<= 0.01` calibrated probability diff,
     `<= 1e-2` centered option-logit diff, `071b` EN+PL flip rate `<= 0.5%`,
     `Delta ECE <= 0.005`).
  3. **Formal & sanitizer tier (`formal-lock` semaphore `<= 2` locally,
     `MemoryMax=10G` cgroup cap per slot + `>= 10 GiB` free-RAM admission check;
     mandatory PR Stage `B`):** `FORM-01` (`EngineSessionIsolation.tla`) and
     `FORM-02` (`Kani`, `Miri`, deterministic `cargo-fuzz` corpus replay, split
     `ASan`/`UBSan` and `TSan`) whenever covered crates/FFI/arena/tokenizer/
     `ggml` files change.
  4. **Serialized performance & Pareto non-degradation tier (`bench-lock`,
     `concurrency = 1`, strict lock order `frontier-merge-lock -> formal-lock
     -> bench-lock -> vulkan-lock`):** commits and pushes the pre-run manifest
     `perf/trials/<trial-id>.yaml` to `origin/opt/<trial-id>` BEFORE running
     Tier 4 (with force-push blocked on `opt/**` by the GitHub Branch Ruleset)
     and writes its `prediction_manifest_sha256` into the raw record (so both
     manifest-record integrity AND pre-measurement ordering are cryptographically
     witnessed by git history), acquires the exclusive host lock
     (`tools/bench-lock` on Linux, cooperatively pausing sibling compile
     launches/jobs without ever `SIGSTOP`ing active `Kani`/`TSan` timers +
     discovering physical cores from sysfs `thread_siblings_list` / single-CCX
     option + checking a `±5%` thermal/load canary; `tools/device-lock` on
     Apple), runs `cargo xtask perf-matrix run` + `compare --enforce-tcb01`
     (enforcing `PERF-13` + `TCB-01`, plus `OPT-01` when `UNPOLAR_RELEASE >=
     R4`) against both the current frontier/baseline and milestone
     `cumulative_anchor`, and emits a verdict (`adopted`/`rejected`) binding
     `prediction_manifest_sha256` and deterministic `code_tree_hash` into the
     raw record/verdict (never requiring `code_tree_hash` in the
     pre-implementation manifest). Accepts a candidate **only** when (a) at
     least one targeted metric (`M1`, `M2`, or `M5`) improves strictly beyond
     its calibrated noise band, and (b) zero other active `(configuration ×
     language)` rows or guard metrics (`en`, `pl`, 1/3/9 questions, worst-case
     `3×313` PL p99, `model_load_*`, `ru_majflt`, `TCB-01`,
     `native_alloc_stability`) regress. Rejected code is reverted/discarded
     automatically while its dated trial record is archived append-only under
     `docs/measurements/rejected/` on `opt/rejected-trials` (R2/R4) or
     `opt/linux-frontier` (R4) before removing the worktree.
- **Local verification skill `opt-hillclimb` (`SKL-02` / `POL-01`):** drafted
  at [`agents/unpolar-inference/.agents/skills/opt-hillclimb/SKILL.md`](../../agents/unpolar-inference/.agents/skills/opt-hillclimb/SKILL.md)
  and installed in `unpolar-inference/.agents/skills/opt-hillclimb/` in
  `OPT-GUARD-R2-01`.
- **Git hooks, GitHub Branch Ruleset & GitHub Actions CI (`GEN-01`):**
  - `.githooks/pre-commit` & `.githooks/pre-push`: `cd` into and execute the
    checker binary built/checked out from a detached trusted merge-base
    worktree (`git merge-base origin/<base> HEAD`), NEVER from the candidate
    `opt/*` directory (preventing candidate `.cargo/config.toml` or
    `rust-toolchain*` hijacking), strictly on `opt/*` branches (leaving
    existing `perf/*` baseline-refresh branches of ADR-0064/0076 untouched).
    `pre-push` runs trusted-base `--verify-evidence` (verifying
    `code_tree_hash`, `prediction_manifest_sha256`, and earliest-pushed
    manifest immutability; understanding single-trial branches vs
    integration/archive branches `opt/linux-frontier` and
    `opt/rejected-trials`).
  - `docs/specs/inference-ci.example.yml` + GitHub Branch Rulesets: adds
    `"opt/**"` to `on.push.branches`; the **`main` Branch Ruleset** requires
    `verify-opt-trial-guard` **by exact name** (alongside `ci-gate`,
    `policy-approval` on `protected-paths` for any `.github/**` edit, and
    workflow pinned to trusted `main` where supported); the **`opt/**` Branch
    Ruleset** enforces **non-force-push AND restrict branch deletions**
    (without blocking manifest pushes prior to Tier 4); and
    `verify-opt-trial-guard` runs strictly from `cd "${TRUSTED_WT}"` on both
    `opt/*` and `promote/r4-*` (with `--allow-pol01-profile-scoping` on
    `promote/r4-*` allowing only `POL-01`-approved `engine-build-config.yaml`
    scoping flags while blocking any accumulated tampering from
    `opt/linux-frontier`).

### 2. R4 Linux multi-track optimization factory & workload-aware track sizing

Keep catalog-driven engine optimization in **Release R4** (protecting R2's
June 2027 DSS deadline per [ADR-0091](0091-r4-engine-optimization-from-open-source-catalog-and-release-shift.md)),
and structure R4 around the dedicated Linux server (`linux-opt-host`: Ryzen 5
2600X `6C/12T`, MSI B450 Tomahawk `MS-7C02`, `32 GiB` DDR4-2666, RTX 2060
`6 GiB` VRAM, Crucial P3 Plus `4 TB` NVMe) using workload-aware concurrency
locked in [`docs/specs/opt-trial-guard.example.yaml`](../specs/opt-trial-guard.example.yaml):

| Phase | Workload profile | Parallel tracks (`N`) | Concurrency & resource locks |
|---|---|---:|---|
| OSIE analysis (`R4-00b`) | LLM I/O + shallow `git clone` + `make check` (`~1–1.5 GiB` RAM/track) | **`N = 4`** | 4 isolated `git worktree`s of `open-source-inference-engines`; `git-merge-lock = 1` onto `main` |
| Optimization impl (`R4-02`..`R4-05`, `R4-07`) | Rust/`ggml` compile (`sccache`, `CARGO_BUILD_JOBS=3`, `2` when formal active) + tests + formal + Linux screening bench (`screening_host_never_deciding`) | **`N = 3`** (auto-drop to **`N = 2`** if avail RAM `< 8 GiB` or swap `> 1 GiB`) | 3 isolated `git worktree`s of `unpolar-inference` with disjoint crate ownership; `formal-lock = 2` (`MemoryMax=10G` cgroup + `>= 10 GiB` free-RAM admission); **`bench-lock = 1`** (cooperative compile pause without `SIGSTOP`ing active `Kani`/`TSan` + sysfs `thread_siblings_list` pinning + `±5%` canary); **`vulkan-lock = 1`** (`< 4.5 GiB` VRAM); **`frontier-merge-lock = 1`** (lock order: `frontier -> formal -> bench -> vulkan`) |
| Apple Metal (`R4-06`) & multi-OS frontier promotion (`R4-07b`) | Physical `floor-mac`, `floor-mobile`, `floor-linux` (no-dGPU), `floor-windows` (Win 11), & `floor-android` (`arm64` CPU if admitted) | **`N = 1`** per device | `tools/device-lock` (ADR-0092); `PERF-13` + `TCB-01` + `078p` + automated `git bisect` across all 4 OS families |

### 3. Two-stage frontier (`opt/linux-frontier -> main`) and mandatory 3-repo documentation

1. **Stage 1 — Autonomous Linux frontier (`opt/linux-frontier`):** passing
   Linux candidates (green `OPT-GUARD-01` + `OPT-01` + Linux CPU/Vulkan Pareto
   improvement + zero Linux EN/PL regressions + `MODEL-05` + `MOD-01` +
   `FORM-01` + `FORM-02`) are merged autonomously by `next-ticket-r4` onto
   `opt/linux-frontier` under `frontier-merge-lock` (rebasing and re-verifying
   when another track advanced `opt/linux-frontier` first) so every subsequent
   trial starts from the newest fastest frontier.
2. **Stage 2 — Authoritative multi-OS physical gate (`R4-07b` -> `main`):**
   `opt/linux-frontier` never bypasses physical multi-OS qualification.
   Promotion to `unpolar-inference` `main` runs locally across **all four
   shipped R1–R3 OS families** admitted by `R3-05` — **Apple** (`floor-mobile`
   `iPad Air M3` + `floor-mac` `Mac16,12`), **Linux** (`floor-linux` no-dGPU
   laptop, distinct from the RTX 2060 screening server), **Windows 11 x64**
   (`floor-windows` no-dGPU laptop), and **Android arm64** (`floor-android`
   `arm64` CPU `16 KiB` pages when admitted by `R3-05`; ADR-0092, ADR-0093) —
   executing full `PERF-13` + `TCB-01` + `MODEL-05` + `FORM-01` + `FORM-02`
   (plus iOS-only `078p` `< 115 MiB` real-load on `floor-mobile`). Metal
   branches (`R4-06`, `opt/metal-*`) run locally on `floor-mac` and join
   promotion directly in `R4-07b`. Promotion executes on an owner promotion
   branch outside `opt/*` (`promote/r4-<YYYY-MM-DD>`) so that if a frontier
   batch regresses any OS family (Apple ARM64/Metal, Linux no-dGPU, Windows 11,
   or Android arm64) or language (`pl` vs `en`), automated `git bisect`
   isolates the offending commit to either an owner-approved `POL-01`
   declarative `engine-build-config.yaml` profile flag (without tripping
   `opt/*` anti-tamper) or clean rejection with a dated record.
3. **Mandatory 3-repo documentation for every merged optimization (and
   archived rejection records):** no optimization is considered closed until
   documented across:
   - `github.com/bajor/unpolar-inference`: dated measurement record
     (`docs/measurements/`), `docs/measurements/history/` (`HIST-01`),
     regenerated SVG charts (`HIST-02`), and `ARCH-SYNC-01` when topology/
     kernels change;
   - `github.com/bajor/unpolar-architecture`: updated adopted/rejected catalog
     status in [section 38](../38-r4-engine-optimization.md) and any updated
     limits/ADRs;
   - `github.com/bajor/unpolar-performance`: refreshed limits, trajectory
     (`postep.html`, `raporty.html`, `silnik-r2.html`) via `refresh-limits` +
     `bro-visual-review` (`make build && make check`, pushed to `main`).

### 4. Pre-triaged OSIE completion and new R4 backlog cards (`R4-00a`, `R4-00b`, `R4-07b`)

- **`R4-00a`** (`unpolar-architecture`, `depends_on: ["R3-05"]`): build and
  provision the local Linux multi-track supervisor (`next-ticket-r4`, Linux
  counterpart of macOS `next-ticket-r1`) and host locks (`bench-lock`,
  `formal-lock`, `vulkan-lock`, `frontier-merge-lock`, shared `sccache`) on
  the Ryzen 5 2600X / RTX 2060 server, with automated Linear status sync,
  commit, push, and `opt/linux-frontier` merge.
- **`R4-00b`** (`open-source-inference-engines`, `depends_on: ["R4-00a"]`):
  pre-triage the `88` unchecked entries in `analyses/README.md` (recording and
  skipping thin API/UI wrappers with zero custom runtime and excluded JS/WASM
  browser-only engines), then run `N = 4` parallel tracks via `next-ticket-r4`
  to finish all remaining relevant engines and update `analyses/unpolar.toml`.
- **`R4-01`** (updated, `depends_on: ["R3-05", "R4-00b"]`, `owner_gate: true`):
  freeze the completed OSIE catalog, filter strictly to high-chance `unpolar`
  candidates, assign atomic `OPT-R4-<nnn>` trial IDs with disjoint crate
  ownership for `N = 3` parallel execution, and lock post-R3 profiles and
  patch/kernel governance.
- **`R4-02`..`R4-07`** (updated, `depends_on: ["R4-01"]`): execute parallel
  worktree trials under `OPT-GUARD-01` / `opt-hillclimb` / `next-ticket-r4`
  onto `opt/linux-frontier` (`R4-06` Metal on `floor-mac`), documenting every
  winner across all three repositories and archiving every rejected trial.
- **`R4-07b`** (`unpolar-inference`, `depends_on: ["R4-02".."R4-07"]`,
  `owner_gate: true`): authoritative multi-OS physical `PERF-13` + `TCB-01` +
  iOS-only `078p` promotion (`Apple`, `Linux`, `Windows`, `Android` via
  `promote/r4-<YYYY-MM-DD> -> main`) with automated bisect guard and complete
  3-repo documentation audit.
- **`R4-08`** (updated, `depends_on: ["R4-07b"]`, `owner_gate: true`): R4
  integrated `unpolar` cutover, final `unpolar-performance` publication, and
  R5 unlock.

## Consequences

- R2 gains zero-regression autonomous hill-climbing guardrails
  (`OPT-GUARD-01`, `OPT-GUARD-R2-01`) right before `O12` without delaying
  `ENG-01`..`ENG-05` or threatening the June 2027 DSS deadline.
- R4 gains full parallel throughput on the owner's Ryzen 5 2600X / 32 GiB /
  RTX 2060 / 4 TB NVMe Linux server (`N = 4` OSIE analysis, `N = 3` opt
  implementation, `bench-lock = 1` clean measurements, autonomous
  `opt/linux-frontier` accumulation) while preserving 100% Apple physical
  `PERF-13` / `TCB-01` / `078p` authority before anything lands on `main`.
- Every merged optimization leaves complete, reproducible, auditable evidence
  across `unpolar-inference`, `unpolar-architecture`, and `unpolar-performance`.

Acceptance: `verify_architecture.py all`, `next_ticket.py --check`,
`next_ticket.py --release R2 --check`, architecture unit tests,
`linear_plan.py`, and `verify_performance_sync.py all` pass with zero errors;
Linear R2 and R4 issues mirror the updated DAG.
