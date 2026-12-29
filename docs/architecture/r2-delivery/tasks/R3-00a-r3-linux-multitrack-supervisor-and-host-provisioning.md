---
type: Issue
id: "R3-00a"
trail: R3-CORE
release: R3
repository: github.com/bajor/unpolar-architecture
depends_on: ["REL-R2-01", "RULESET-R2-01", "DEV-REACH-R2-01"]
owner_gate: false
execution_host: "linux-opt-host"
required_devices: ["linux-opt-host"]
status: Deferred
---
# R3-00a. Linux multi-track optimization supervisor (`next-ticket-r3`) and host provisioning on Ryzen 5 2600X / RTX 2060 server

**[design choice]** Reuse the R2 Linux build and verification setup, then
calibrate parallel work and benchmark isolation on the actual host.

**[user requirement, 2026-12-27 UTC; swapped to R3 by [ADR-0095](../../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md); Deferred to R3; [ADR-0094](../../adr/0094-r2-autonomous-perf-hillclimbing-guardrails-and-r4-linux-multitrack-factory.md)]**
Build and provision the Linux-native counterpart of the owner's local macOS
`next-ticket-r1` multi-track supervisor (`r1_supervisor.py` + `parallel_planner.py`),
installed locally on the dedicated Linux optimization server as
`~/.local/bin/next-ticket-r3` (with shell alias `next-ticket-r3`), engineered
specifically for the server's hardware envelope, enforcing `DEV-REACH-01`
preflight across all `(executing_host -> target_device)` combinations, and
using zero self-hosted GitHub Actions runners
([ADR-0092](../../adr/0092-local-only-device-testing-and-withdraw-self-hosted-runners.md)).

## Target Linux server hardware (`linux-opt-host`)

- **CPU:** AMD Ryzen 5 2600X (`6` cores / `12` threads, Zen+, AVX2/FMA)
- **Motherboard:** MSI B450 Tomahawk (`MS-7C02`)
- **RAM:** `32 GiB` DDR4-2666 (`4 × 8 GiB`, `~30.5 GiB` usable)
- **GPU:** NVIDIA RTX 2060 (`6 GiB` VRAM, Turing TU106, Vulkan 1.3 + `coopmat1` — ready for R4 Vulkan screening)
- **Storage:** Crucial P3 Plus `4 TB` NVMe (PCIe 3.0 x4)

## Read first

- [ADR-0094](../../adr/0094-r2-autonomous-perf-hillclimbing-guardrails-and-r4-linux-multitrack-factory.md),
  [ADR-0095](../../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md),
  and [ADR-0092](../../adr/0092-local-only-device-testing-and-withdraw-self-hosted-runners.md)
- [Section 38: R3 Apple-First Engine Optimization Program (and R4 Vulkan/Android Pass)](../../38-r4-engine-optimization.md)
- [`opt-trial-guard.example.yaml`](../../specs/opt-trial-guard.example.yaml)
  and [`device-reachability.example.yaml`](../../specs/device-reachability.example.yaml)
- [`OPT-GUARD-R2-01`](OPT-GUARD-R2-01-autonomous-perf-hillclimbing-guardrails.md),
  [`RULESET-R2-01`](RULESET-R2-01-opt-guard-branch-rulesets-and-linux-cgroups.md), and
  [`DEV-REACH-R2-01`](DEV-REACH-R2-01-cross-host-device-reachability-preflight.md)

## Deliver

1. **Local Linux multi-track supervisor (`next-ticket-r3`):**
   - Port/generalize the macOS `next-ticket-r1` supervisor architecture to Linux
     (`tmux` / `rex` session management, live terminal dashboard, deterministic
     + LLM state classifier, conflict-aware parallel dispatch planner, Linear
     `UNP` issue sync, and git commit/push/merge automation) with zero macOS-
     only dependencies (`osascript`/AppleScript notifications replaced with
     terminal bell / optional `notify-send` / structured audit log).
   - Install locally as `~/.local/bin/next-ticket-r3` + shell alias
     `next-ticket-r3` on `linux-opt-host` (also reusable in R4 `R4-05` for
     Vulkan/Android screening).
   - Wire `DEV-REACH-01` (`device_reachability_check.py`) and
     `tools/check_rulesets.py` into `next-ticket-r3 --doctor` and pre-dispatch
     checks so any ticket requiring unreachable physical devices (`floor-mac`,
     `floor-mobile`, etc.) fails closed with explicit status before spawning an
     agent.
2. **Workload-aware track concurrency & host resource governance:**
   - **OSIE analysis mode (`R3-00b`):** dispatch up to **`N = 4`** parallel
     tracks, each in an isolated `git worktree` of
     `open-source-inference-engines`, serializing merges to `main` via
     `git-merge-lock = 1` after `make check`.
   - **Optimization implementation mode (`R3-02`..`R3-05`, and R4 `R4-05`):**
     dispatch **`N = 3`** steady-state parallel tracks in isolated
     `git worktree`s of `unpolar-inference` with disjoint crate-ownership
     scheduling (`planner` refuses two tracks mutating the same crate
     simultaneously), automatically stepping down to **`N = 2`** whenever host
     available RAM `< 8 GiB` or swap `> 1 GiB`.
   - Configure shared `sccache` + shared `CARGO_HOME` + per-worktree
     `CARGO_TARGET_DIR` on the `4 TB` NVMe (`CARGO_BUILD_JOBS=3`, dropping to
     `2` while any `formal-lock` slot is held) to maximize cache reuse and
     reduce QLC write amplification.
3. **Exclusive host locks (`frontier-merge-lock -> formal-lock -> bench-lock ->
   vulkan-lock`, strict deadlock-free acquisition order):**
   - **`bench-lock` (`concurrency = 1`):** when any track enters Tier 4
     benchmarking (`cargo xtask opt-trial`), cooperatively pauses new compile
     launches and active `cargo`/`rustc`/`cc1plus` compile jobs in sibling
     tracks (never `SIGSTOP`ing active `Kani --timeout-minutes 30` or
     timing-sensitive `TSan` runs), pins CPU benchmarks dynamically from
     `/sys/devices/system/cpu/cpu*/topology/thread_siblings_list` (physical
     cores + optional single-CCX mode avoiding Infinity Fabric jitter),
     verifies `±5%` thermal/load canary, and resumes sibling compiles on
     release.
   - **`formal-lock` (`concurrency = 2`):** enforces `systemd-run --user
     --scope -p MemoryMax=10G` per slot (verified via `RULESET-R2-01` cgroups
     v2 delegation) plus a `>= 10 GiB` free-RAM proactive admission check
     before starting `Kani` / `TSan` / `ASan` so peak RAM stays safely under
     `32 GiB`.
   - **`vulkan-lock` (`concurrency = 1`):** serializes RTX 2060 Vulkan
     benchmarks (`< 4.5 GiB` VRAM headroom) for R4 `R4-05` screening.
   - **`frontier-merge-lock` (`concurrency = 1`):** serializes rebase ->
     re-verify (`OPT-GUARD-01`, releasing/re-acquiring inner locks strictly in
     lock order) -> fast-forward merge of passing Linux-screened winners onto
     `opt/linux-frontier`, archives rejected trial records append-only under
     `docs/measurements/rejected/` before worktree cleanup, pushes
     `opt/linux-frontier`, and updates Linear issue status/comments.
4. **Provisioning & smoke verification:**
   - Verify Rust toolchain (`rust-toolchain.toml`), `sccache`, `clang`/`lld`,
     `Kani`, `Miri`, `cargo-fuzz`, Java + `tla2tools.jar`, NVIDIA Vulkan 1.3
     driver + `vulkaninfo` (`coopmat1` probe), `systemd-run --user --scope -p
     MemoryMax=10G`, `gh`, `entire`, `tools/check_rulesets.py`, `DEV-REACH-01`
     (`linux-opt-host` local + optional `floor-mac` SSH/Rex bridge), and
     sibling checkouts (`unpolar-architecture`, `unpolar-inference`,
     `unpolar-performance`, `open-source-inference-engines`) on
     `linux-opt-host`.
   - Run a `CLASS-01` calibration check (`cargo xtask verify-classification --mode
     linux-screening`) of the `REL-R2-01` Rust engine on `linux-opt-host`
     against `perf/parity-ref-b12110-linux-x86_64.jsonl` before `R3-02` starts
     so Linux screening parity is verified green from day one.
   - Run a 3-track dry-run smoke test proving: (a) two tracks requesting
     `bench-lock` serialize cleanly with sibling compile pause, (b) `N = 3`
     drops to `N = 2` under a simulated low-RAM threshold, (c) `DEV-REACH-01`
     refuses dispatch when a required Apple device is unreachable, and (d)
     `frontier-merge-lock` cleanly rebases and re-verifies when two tracks
     finish back to back.

## Verification and acceptance

- Repeat the [ENG-02](ENG-02-rust-core-and-declarative-build-configurator.md)
  build comparison and [FV-01](FV-01-formal-verification-adr-tcb-schema-and-skills.md)
  tool checks. During the dry run record per-track peak memory, available
  RAM, swap and CPU temperature with the normal agent and editor processes.
  Start with two implementation tracks and demonstrate the three-track
  case under the admission rules above before enabling steady-state dispatch.
- Verify access to user-space counters with `perf stat -e cycles:u,instructions:u -- true`.
  Report denied or unsupported counters separately from timing results.
  After cooling, CPU, memory or OS changes, repeat the thermal/load canary
  and establish a new timing baseline on the same commit before comparing
  candidates. Never compare timings across host configurations.
- `next-ticket-r3 --doctor` passes on `linux-opt-host` with all required
  toolchains, `sccache`, cgroups v2 `MemoryMax=10G`, Vulkan 1.3 driver,
  `tools/check_rulesets.py`, `DEV-REACH-01`, locks, and repo checkouts
  verified.
- 3-track dry-run confirms zero lock races, zero OOMs, and deterministic
  `bench-lock` serialization + `frontier-merge-lock` rebase/re-verify.
- Zero self-hosted GitHub Actions runners are registered ([ADR-0092](../../adr/0092-local-only-device-testing-and-withdraw-self-hosted-runners.md)).

## Stop conditions

Do not start before `REL-R2-01`, `RULESET-R2-01`, and `DEV-REACH-R2-01` are
`Done`. Never configure a self-hosted GitHub Actions runner on
`linux-opt-host`, and never allow `next-ticket-r3` to push or merge directly to
`unpolar-inference` `main` bypassing Apple `PERF-13` (`R3-07b`).
