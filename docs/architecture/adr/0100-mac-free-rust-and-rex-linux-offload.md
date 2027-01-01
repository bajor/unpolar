---
type: ADR
status: Accepted
amends: "0095 (extends linux-opt-host over Rex from R3 optimization screening to all Rust workloads and all Linux-testable checks across R1-R8; forbids installing a local Rust toolchain or rust-analyzer MCP on floor-mac)"
---
# ADR-0100: Mac-free Rust and Rex Linux offload for all Linux-testable workloads (`linux-opt-host`)

## Context

`floor-mac` (`Mac16,12`, fanless MacBook Air M4, `16 GiB` RAM, `256 GiB` internal
SSD) must remain focused on Apple-native builds, Safari extension testing, Metal
qualification, and physical `floor-mobile` (`iPhone Air` first, `iPad Air M3`
fallback per [ADR-0099](0099-mobile-floor-preference-iphone-air-then-ipad-air-m3.md))
verification. Running local Rust toolchains (`rustc`, `cargo`, `rustup`,
`rust-analyzer`, `rust-analyzer-mcp`) and parallel Linux-portable checks
(Python, Node/TypeScript/pnpm/Vitest/ESLint, static site builds, architecture
validation) alongside `xcodebuild`, CoreSimulator, and Metal probes on `floor-mac`
exhausts RAM, triggers swap thrashing and thermal contention, and previously
left runaway `rust-analyzer-mcp` processes consuming multiple Performance cores.

At the same time, the owner already operates a dedicated Linux workstation
(`linux-opt-host`, `x86_64` Ubuntu with ample RAM, NVMe storage, and an
installed Rust/Python/Node/pnpm/Kani toolchain) reachable over Rex
(`transport: "ssh_or_rex"` in
[device-reachability.example.yaml](../specs/device-reachability.example.yaml)).

On 2026-12-31 UTC the owner decided **[owner decision, 2026-12-31]**:

1. Remove all local Rust toolchains, `rust-analyzer`, and Rust MCP servers from
   `floor-mac`; never install or run Rust locally on `floor-mac`.
2. Offload **every Rust workload** and **every Linux-testable workload** from
   `floor-mac` to `linux-opt-host` over **Rex** (`rex -S "$UNPOLAR_LINUX_HOST"`).
3. Keep on `floor-mac` strictly those tasks that require macOS, Apple SDKs,
   Metal, Safari, Simulator, Apple signing, or physical `floor-mobile` devices.
4. Keep public repositories free of machine-local hostnames, paths, or
   credentials (`HYG-01`, `DEV-REACH-01` A1): repositories reference the
   abstract role `linux-opt-host` and resolve the concrete Rex host label at
   runtime via `UNPOLAR_LINUX_HOST` (set outside git in local shell/personal
   agent configuration).

## Decision

1. **Zero local Rust on `floor-mac` [owner decision, 2026-12-31].**
   - `floor-mac` carries no local `rustc`, `cargo`, `rustup`, `rust-analyzer`,
     or `rust-analyzer-mcp`.
   - Every Rust task across R2–R8 (`cargo build`, `cargo test`, `cargo clippy`,
     `cargo fmt`, `cargo xtask`, `kani`, `proptest`, `rust-analyzer`) executes
     on `linux-opt-host` (directly when the agent runs on `linux-opt-host`, or
     offloaded from `floor-mac` via Rex).
   - Apple-target Rust staticlib cross-compilation (`aarch64-apple-ios`,
     `aarch64-apple-darwin`) and final XCFramework linking/qualification remain
     governed by `BUILD-01` and `DEV-REACH-01`: whenever cross-compilation or
     Apple SDK linking is required in R2+, only the minimal Apple-SDK linking
     and physical qualification step runs on `floor-mac` (or consumes CI/Linux
     artifacts per `BUILD-01`).
2. **Offload all Linux-testable workloads via Rex (`tools/rex-offload`) [owner decision, 2026-12-31].**
   - Any check or task that does not require macOS, Xcode, Apple Swift SDKs,
     Safari, Metal, or paired iOS/iPadOS devices offloads from `floor-mac` to
     `linux-opt-host` over Rex (`UNPOLAR_LINUX_HOST`):
     - `unpolar-architecture`: `verify_architecture.py`, `next_ticket.py`,
       `verify_performance_sync.py`, Python unit tests.
     - `unpolar-sites`: full workspace (`pnpm`, TypeScript, ESLint, Vitest,
       `fast-check`, contract/document/pack checks; only optional live Safari
       checks stay on `floor-mac`).
     - `unpolar-performance`: `make build` and `make check` (Python build,
       SVG/integrity tests).
     - `unpolar-website`: Python and Node/Playwright checks.
     - `unpolar-inference`: all Rust/R2+ commands, `make check-fast-portable`,
       Python tests, hygiene checks, and Kani/formal checks (Swift Apple SDK
       builds, Metal, and physical device qualification stay on `floor-mac`).
     - `unpolar`: TypeScript/pnpm/Vitest/ESLint/Playwright checks, Python repo
       tool unit tests, and portable hygiene/contract checks (Xcode, Swift/iOS/
       macOS UI tests, Safari fixture/extension tests, and `PERF-09` stay on
       `floor-mac`).
   - Every repository exposes `tools/rex-offload` (or the canonical
     [linux-offload](../../.agents/skills/linux-offload/SKILL.md) skill script)
     and `Makefile` `offload-*` targets.
   - When invoked on Linux (`sys.platform == "linux"`), `tools/rex-offload` runs
     the command directly in place with zero Rex overhead.
   - When invoked on macOS, `tools/rex-offload`:
     1. Resolves the Rex host from `--host` or `UNPOLAR_LINUX_HOST` (failing
        closed if unset — no private hostnames hardcoded in git).
     2. Syncs the exact local `HEAD` and dirty working tree delta (via minimal
        `git bundle` + `tar.gz` over `rex cp`) into an `flock`-serialized
        persistent cache directory (`$HOME/.cache/unpolar-offload/<repo>`) on
        `linux-opt-host`, preserving warm `target/`, `node_modules/`, and
        `.venv/` caches without dirtying primary checkouts under `$HOME/repos/`.
     3. Verifies post-sync tree parity fail-closed against `sync_manifest.json`
        before executing any command: exact `HEAD` commit SHA, SHA-256 +
        executable bit of every synced regular file, symlink target SHA-256,
        absence of deleted paths (including file-to-directory replacements), and
        zero unexpected extra dirty/untracked paths on `linux-opt-host`.
     4. Executes the command via `rex -S <host> run --wait`, transfers back the
        exact untruncated output log, cleans up the temporary remote directory
        and Rex window, and exits with the remote command's exact exit code.
3. **Mac preflight: no-local-Rust guard and low-disk `> 12h` auto-cleanup [owner decision, 2026-12-31].**
   - Before running Apple-native builds or tests on `floor-mac` (`xcodebuild`,
     `make check-apple`, `make apple-test`, `make apple-smoke`,
     `make check-swift`, physical `bench/` runs), repositories execute
     `tools/rex-offload --mac-preflight` (and `Makefile` portable check targets
     auto-offload to `linux-opt-host` whenever `UNPOLAR_LINUX_HOST` is set on
     macOS unless `UNPOLAR_LOCAL_ONLY=1`).
   - `--mac-preflight` enforces two local `floor-mac` invariants:
     1. **Hard ban on local Rust on macOS (`floor-mac`):** fails closed if any
        of `rustc`, `cargo`, `rustup`, `rust-analyzer`, or `rust-analyzer-mcp`
        is found on `PATH` on macOS (skipped on ephemeral GitHub-hosted
        `GITHUB_ACTIONS=true` macOS CI runners, which preinstall Rust in their
        base image).
     2. **Disk-space guard with `> 12h` auto-pruning:** checks free space on
        `/System/Volumes/Data` (and `$APPLE_DEV_ROOT` when set). If free space
        is below `15 GiB` (`$UNPOLAR_MAC_MIN_FREE_GIB`), automatically prunes
        stale artifacts and caches **older than 12 hours**
        (`CoreSimulator/.../containermanagerd/Dead/*`,
        `~/.cache/unpolar-unittest/*`, `~/Library/Logs/DiagnosticReports/*`,
        `~/.npm/_cacache`, `$APPLE_DEV_ROOT/{builds,artifacts}/*` whose newest
        file is `> 12h` old, and unavailable simulators via `xcrun simctl
        delete unavailable`). Fails closed if internal free space remains below
        `5 GiB` after cleanup.
4. **Host split summary.**

```text
+-----------------------------------------------------------------------------+
| Execution Host Split (ADR-0100)                                             |
+-----------------------------------------------------------------------------+
| linux-opt-host ($UNPOLAR_LINUX_HOST via Rex)                                |
|   - All Rust: cargo, clippy, rustfmt, xtask, proptest, kani, rust-analyzer  |
|   - All Linux-testable checks: Python tests/linters, Node/pnpm/TS/Vitest,   |
|     ESLint, Playwright, unpolar-sites, unpolar-performance, unpolar-website,|
|     unpolar-architecture, unpolar-inference portable checks                 |
|                                                                             |
| floor-mac (local Apple Silicon Mac + paired floor-mobile)                   |
|   - Only Apple-native work: xcodebuild, Apple Swift/iOS/macOS SDK builds &  |
|     tests, Safari extension checks, Metal, Simulator, physical iPhone Air / |
|     iPad Air M3 (ADR-0099), PERF-09/PERF-11/PERF-13, Apple signing/release  |
+-----------------------------------------------------------------------------+
Legend: `->` or host heading indicates where commands execute.
```

## Enforcement

- Gate **`OFFLOAD-01`** in [section 20](../20-enforcement.md):
  - `unpolar-architecture`: `.githooks/pre-push` and `.github/workflows/ci.yml`
    (`specs` job) run `.agents/skills/linux-offload/tests/test_rex_offload.py`,
    enforcing fail-closed `UNPOLAR_LINUX_HOST` resolution, direct Linux
    execution, warm-cache `flock` sync, zero-`eval` path expansion, NUL-safe
    deletions, `--mac-preflight` local-Rust rejection, and `> 12h` low-disk
    auto-pruning.
  - [device-reachability.example.yaml](../specs/device-reachability.example.yaml)
    (`DEV-REACH-01`) keeps `linux-opt-host` registered with `transport:
    "ssh_or_rex"` and zero private hostnames or paths (`HYG-01`, A1).
- Sibling repositories (`unpolar`, `unpolar-inference`, `unpolar-sites`,
  `unpolar-performance`, `unpolar-website`, `unpolar-models-metrics`):
  - Provide `tools/rex-offload` and `Makefile` auto-offload + `mac-preflight`
    prerequisites on Apple-native build/test targets (`check-apple`,
    `apple-test`, `apple-smoke`, `check-swift`, `check-r1-performance`,
    `check-live-sites`, `pdf`), and document the Mac-vs-Linux split in root
    `AGENTS.md`.

## Trade-offs and consequences

- **Immediate relief on `floor-mac`:** Eliminating local Rust toolchains and
  offloading Python/Node/TS/static-site/architecture checks frees CPU, RAM, and
  disk bandwidth on `floor-mac` for Xcode, Simulator, and clean physical device
  measurements.
- **Warm caches on NVMe:** Persistent per-repo offload directories on
  `linux-opt-host` retain `target/`, `node_modules/`, and `.venv/` caches across
  runs while isolating dirty Mac edits from `$HOME/repos/*`.
- **Network/Rex dependency for offloaded runs:** Offloading from `floor-mac`
  requires `linux-opt-host` to be reachable via Rex (`rex -S "$UNPOLAR_LINUX_HOST"
  whoami --json`). Pure Python/Node checks remain portable and can still run
  locally in an emergency (or directly on GitHub Actions `ubuntu-latest`), while
  Rust workloads strictly require `linux-opt-host` (or Linux CI).
