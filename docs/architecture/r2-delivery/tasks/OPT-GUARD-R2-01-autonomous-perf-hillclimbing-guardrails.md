---
type: Issue
id: "OPT-GUARD-R2-01"
trail: R2
release: R2
repository: github.com/bajor/unpolar-inference
depends_on: ["PERF-R2-02", "FV-03", "CLASS-R2-01"]
owner_gate: false
status: Deferred
---
# OPT-GUARD-R2-01. Autonomous performance hill-climbing guardrails (`OPT-GUARD-01`), `opt-hillclimb` skill, `cargo xtask opt-trial`, and anti-tamper hooks/CI

**[user requirement, 2026-12-27 UTC; Deferred to R2 after `PERF-R2-02` and `FV-03`, gating `O12` and `REL-R2-01`; [ADR-0094](../../adr/0094-r2-autonomous-perf-hillclimbing-guardrails-and-r4-linux-multitrack-factory.md)]**
Install the complete autonomous performance hill-climbing safety harness in
`github.com/bajor/unpolar-inference` during R2 so coding agents (starting with
R2's own `O12` Rust-engine optimizations and scaling into R3's parallel Linux
Apple-first factory and R4's Vulkan/Android pass) can freely climb performance metrics (`M1` latency, `M2` peak memory,
`M5` energy) without ever breaking functionality, weakening formal/memory
guarantees, accumulating numerical drift, tampering with tests/baselines, or
degrading another platform or language (`en` vs `pl`).

## Read first

- [ADR-0094](../../adr/0094-r2-autonomous-perf-hillclimbing-guardrails-and-r4-linux-multitrack-factory.md)
- [`opt-trial-guard.example.yaml`](../../specs/opt-trial-guard.example.yaml)
- Draft skill [`opt-hillclimb`](../../../agents/unpolar-inference/.agents/skills/opt-hillclimb/SKILL.md)
- [PERF-R2-02](PERF-R2-02-engine-configuration-performance-matrix.md) and
  [FV-03](FV-03-uvocab-kani-fuzz-dti-tla-tcb01-and-engine-skill.md)
- Gate `OPT-GUARD-01` in [section 20.3](../../20-enforcement.md#203-gate-catalog)
- [`inference-ci.example.yml`](../../specs/inference-ci.example.yml)

## Deliver

1. **Protected guardrail manifest (`perf/opt-trial-guard.yaml`):**
   - Pin `perf/opt-trial-guard.yaml` (from
     [`opt-trial-guard.example.yaml`](../../specs/opt-trial-guard.example.yaml))
     under `POL-01` protection in `tools/protected-paths.yaml`, defining
     forbidden paths on `opt/*` branches, required pre-run prediction fields in
     `perf/trials/<trial-id>.yaml`, 4-tier verification rules, `MODEL-05`
     non-chaining bounds, Pareto non-degradation rules, and host lock slots.
2. **Worktree-isolated 4-tier trial harness (`cargo xtask opt-trial`) & host
   locks (`tools/bench-lock`, `tools/formal-lock`):**
   - Implement `cargo xtask opt-trial --manifest perf/trials/<trial-id>.yaml`
     and `cargo xtask opt-trial --verify-evidence` running fail-fast:
     - **Tier 1 (`~30 s` warm-`sccache` target):** runs the anti-tamper diff
       checker from the **trusted merge-base** (`--trusted-base`, reading
       `<merge-base>:perf/opt-trial-guard.yaml`, never trusting the candidate
       tree) rejecting any `opt/*` edit to `xtask/**`, `tools/**`,
       `.agents/skills/**`, `.cargo/**`, `rust-toolchain*`,
       `engine-build-config.yaml`, `engine-perf-matrix.yaml`, `perf/perf-matrix-baselines/**`,
       `perf/parity-ref-*`, `perf/debug-tap-ref-*`, `perf/opt-trial-guard.yaml`,
       `formal/hardware-tcb.yaml`, `formal/engine-classification-parity.yaml`, `formal/kani/**`, `formal/tla/**`,
       `contract/**`, `bench/fixtures/**`, `clippy.toml`, `deny.toml`,
       `[workspace.lints]` in `Cargo.toml`, `.githooks/**`, `.github/**`,
       non-append-only edits to `perf/trials/**` or `docs/measurements/**`, or
       any removal/weakening of existing tests (`TINV-01`). Also runs `FMT-01`,
       `LINT-01` (zero inline `#[allow]`, zero `unwrap`/`expect`/`panic`),
       `PURE-01`, `MOD-01` (`cargo xtask check-modularity`), and `BUILD-01`
       (`check-config`, `check-ffi-header`, `ggml.patches[]` `verify_test` +
       patch cap).
     - **Tier 2 (`~3 min` warm-`sccache` target):** full `cargo test --workspace`,
       `trybuild`, `strict-alloc-audit` (`0 B` Rust heap alloc in `eval_item`),
       `TOK-02`, `DEC-01`, `DEAD-01` fast scan, non-chaining `MODEL-05`
       parity against frozen references (`<= 0.01` calibrated prob diff,
       `<= 1e-2` centered option-logit diff), and `CLASS-01` fast canary
       (`cargo xtask verify-classification --mode fast-canary`,
       [ADR-0096](../../adr/0096-r2-r3-formal-engine-classification-parity-verification.md)).
     - **Tier 3 (`tools/formal-lock`, max `2` slots on Linux, `MemoryMax=10G`
       cgroup + `>= 10 GiB` free-RAM admission check):** `FORM-01`
       (`EngineSessionIsolation.tla`) and `FORM-02` (`Kani`, `Miri`,
       `cargo-fuzz` deterministic replay, split `ASan`/`UBSan` + `TSan`)
       whenever covered crates/FFI/arena/tokenizer/`ggml` files changed.
     - **Tier 4 (`tools/bench-lock`, exclusive `concurrency = 1`, strict lock
       order `frontier-merge-lock -> formal-lock -> bench-lock -> vulkan-lock`):**
       commits and pushes `perf/trials/<trial-id>.yaml` to
       `origin/opt/<trial-id>` BEFORE measuring (under non-force-push Branch
       Ruleset on `opt/**`) and writes `prediction_manifest_sha256` into the
       raw benchmark record, acquires the exclusive host lock (cooperatively
       pausing sibling compile jobs on Linux without ever `SIGSTOP`ing active
       `Kani`/`TSan` timers, or `tools/device-lock` on Apple), checks `±5%`
       thermal/load canary, executes `cargo xtask perf-matrix run` + `compare
       --enforce-tcb01` (`PERF-13` + `TCB-01`, plus full `CLASS-01`
       `--mode linux-screening` on Linux or `--mode full-models` on Apple, and
       `OPT-01` when `UNPOLAR_RELEASE >= R3`), enforces strict Pareto non-degradation, binds
       the verdict (`adopted`/`rejected`) in the raw record/verdict to
       `prediction_manifest_sha256` and deterministic `code_tree_hash`
       (`sha256` of sorted `git ls-tree -r --full-tree HEAD` excluding
       `docs/measurements/` and `perf/trials/`; NOT required in the
       pre-implementation manifest), and archives dated rejection records
       append-only under `docs/measurements/rejected/` on `opt/rejected-trials`
       (R2/R3/R4) or `opt/linux-frontier` (R3/R4) before worktree cleanup.
3. **Local verification skill `opt-hillclimb` (`SKL-02` / `POL-01`):**
   - Copy and qualify `.agents/skills/opt-hillclimb/SKILL.md` from the draft
     under `POL-01` protection, wired to `cargo xtask opt-trial`.
4. **Git hooks, GitHub Branch Rulesets & GitHub Actions CI (`GEN-01`):**
   - `.githooks/pre-commit` & `.githooks/pre-push`: `cd` into and execute the
     anti-tamper and evidence checker from a detached `git merge-base`
     worktree (NEVER from the candidate `opt/*` directory, preventing
     `.cargo/config.toml` / `rust-toolchain*` hijacking) strictly on `opt/*`
     branches (never blocking existing `perf/*` baseline-refresh branches per
     ADR-0064/0076), distinguishing single-trial branches from
     `opt/linux-frontier` and `opt/rejected-trials`.
   - `.github/workflows/ci.yml` (`inference-ci.example.yml`) + GitHub Branch
     Rulesets: add `"opt/**"` to `on.push.branches`, add
     `verify-opt-trial-guard` (`name: "verify-opt-trial-guard"`) on
     `ubuntu-latest` executing from `cd "${TRUSTED_WT}"` on `opt/*`,
     `promote/r3-*`, and `promote/r4-*` (with `--allow-pol01-profile-scoping`
     on `promote/r3-*` and `promote/r4-*`); live GitHub Branch Rulesets
     enforcing `verify-opt-trial-guard` on `main` and non-force-push +
     restrict-deletions on `opt/**` are operationalized and audited in
     [RULESET-R2-01](RULESET-R2-01-opt-guard-branch-rulesets-and-linux-cgroups.md).
5. **Seeded negative verification (`@task-OPT-GUARD-R2-01`):**
   - Prove that each seeded violation fails closed: (a) editing a baseline,
     `xtask/**`, `engine-build-config.yaml`, or `max_regression_pct` on
     `opt/seeded-tamper`, (b) deleting or weakening an existing unit test
     (`TINV-01`), (c) adding an unjustified `#[allow(...)]`, (d) missing a
     pre-run prediction manifest or amending it after measurement
     (`prediction_manifest_sha256` mismatch), (e) exceeding `0.01` `MODEL-05`
     drift, (f) regressing `pl` while improving `en`, (g) running a benchmark
     without acquiring `bench-lock`, and (h) pushing with stale
     `code_tree_hash`.

## Verification and acceptance

- All 8 seeded negative tests fail with explicit `OPT-GUARD-01` error codes,
  and a clean no-op / valid trial passes Tiers 1–4.
- `cargo xtask check-config`, `cargo xtask check-modularity`, `make check`,
  and CI job `verify-opt-trial-guard` are green.
- `opt-hillclimb` is installed under `.agents/skills/` and protected in
  `tools/protected-paths.yaml`.

## Stop conditions

Do not start before `PERF-R2-02`, `FV-03`, and `CLASS-R2-01` are `Done`. Never allow
`opt/*` branches to auto-relax budgets, tolerances, TCB caps, or test counts.
