---
type: Issue
id: "CI-R2-01"
trail: R2
release: R2
repository: github.com/bajor/unpolar-architecture
depends_on: ["065a"]
owner_gate: true
status: Deferred
---
# CI-R2-01. Restore mandatory `macos-26` CI checks (`check-swift` and `check-apple`) in GitHub Actions (R2)

**[user requirement, 2026-12-18 UTC; Deferred to start of R2]**
During R1 delivery, GitHub-hosted `macos-26` runners had limited capacity and
frequently queued or abandoned PR jobs. Per owner instruction on 2026-12-18,
`check-swift` in `github.com/bajor/unpolar-inference` and `check-apple` in
`github.com/bajor/unpolar` were changed to manual advisory
(`workflow_dispatch`) in GitHub Actions CI while full local macOS enforcement
ran in `.githooks/pre-commit` and `.githooks/pre-push`. At the beginning of
R2 — immediately after R1 completes (`065a`) and before the R2 engine track,
R5 BYOM tracks, or R6 training tracks begin ([ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md)) — restore
mandatory macOS CI execution in GitHub Actions (either on GitHub-hosted
`macos-26` once runner capacity is reliable, or on dedicated macOS CI runners)
and consolidate `macos-26` job concurrency to stay within GitHub's runner cap.

## Read first

- [R2 delivery README](../README.md) and [R2 handoff](../HANDOFF.md)
- [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md) (R2 unblocked from R5 `BYOM-01`) and
  [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)
- [POL-R2-01](POL-R2-01-reenable-protected-paths-manual-approval.md)
- [`ci.example.yml`](../../specs/ci.example.yml) and [`inference-ci.example.yml`](../../specs/inference-ci.example.yml)
- [GitHub Actions automation](../../24-github-actions-automation.md#241-workflows)
- [ADR-0070](../../adr/0070-github-hosting-and-github-actions-cicd.md)

## Deliver (start of R2, after R1 `065a`)

1. In `github.com/bajor/unpolar-inference` (**R2-start phase** — before Rust
   crates exist):
   - Restore `.github/workflows/ci.yml` `check-swift` on the existing R1 layout
     (`plan`, `hygiene`, `policy-gate`/`policy-approval`, `check-swift`,
     `tag-contract-version`, `ci-gate`) so `check-swift` runs automatically on
     `pull_request` and `push` whenever `needs.plan.outputs.run_swift == 'true'`
     (not `workflow_dispatch`-only), and add `check-swift` back to `ci-gate`'s
     `needs` and `selected` gate.
   - Update `Tests/DecisionKitTests/GitHubActionsMigrationTests.swift` so the
     blocking `check-swift` CI gate is enforced by tests.
   - **Incremental R2 expansion (do NOT copy Rust/formal jobs in `CI-R2-01`
     before `Cargo.toml` exists):** the Rust, `MOD-01`, formal, sanitizer, and
     split device-lab jobs shown in [`inference-ci.example.yml`](../../specs/inference-ci.example.yml)
     activate incrementally in `ENG-02` (`linux-check-and-unit` + `MOD-01` +
     `macos-build-and-swift-sanitizers`), `FV-01`..`FV-03` (`linux-kani`,
     `linux-miri`, `linux-fuzz-corpus`, `linux-tla` on `ubuntu-latest`,
     `linux-asan-ubsan`, `linux-tsan`), and `PERF-R2-02` (split
     `device-lab-perf-floor-mobile` / `floor-mac` / `aggregate`).
2. In `github.com/bajor/unpolar`:
   - Update the generator sources (`tools/repo/gen_steps.py`,
     `tools/repo/workflow_templates.py`, and `tools/repo/ci_gate.py`) and
     regenerate `.github/workflows/ci.yml` via `make gen-steps` (`GEN-01`, never
     hand-edit generated `ci.yml`) so `check-apple` runs automatically on
     `pull_request` and `push` whenever `needs.plan.outputs.run_apple == 'true'`
     within `<= 5` batched concurrent `macos-26` jobs.
   - Restore `if plan_outputs.get("run_apple") == "true": required.append(("check-apple", ...))`
     in `tools/repo/ci_gate.py` and update
     `tools/repo/tests/test_018_apple_target_skeletons.py` accordingly.
3. In `github.com/bajor/unpolar-architecture` (and synced into `unpolar`):
   - Update [`docs/specs/ci.example.yml`](../../specs/ci.example.yml) to
     consolidate its 13 separate `macos-26` Swift module jobs into `<= 5`
     concurrent batched `macos-26` jobs staying within GitHub's 5-concurrent
     macOS runner cap (`SG-13`), enabling Cargo/CMake/`sccache` caching (or
     provisioning a dedicated self-hosted macOS CI runner for
     `unpolar-inference`'s 3-triple Rust+`ggml` builds per
     [`inference-ci.example.yml`](../../specs/inference-ci.example.yml) and
     [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)).
4. Keep local `.githooks/pre-commit` and `.githooks/pre-push` Swift/Apple
   enforcement active (or confirm with the owner whether pre-commit should be
   trimmed back to fast portable checks once CI `macos-26` runners are
   reliably fast).
5. Verify empirically on both repositories that a PR touching Swift/Apple code
   triggers the mandatory macOS CI job, blocks `ci-gate` if it fails or is
   skipped, and merges cleanly when green. Record the restoration evidence in
   [../HANDOFF.md](../HANDOFF.md) and remove the temporary R1 advisory note.

## Verification and acceptance

- [`docs/specs/ci.example.yml`](../../specs/ci.example.yml) passes `actionlint`
  and runs `<= 5` concurrent `macos-26` jobs (down from 13).
- `unpolar-inference` `.github/workflows/ci.yml` executes `check-swift`
  automatically on Swift PRs, passes `actionlint`, and passes
  `GitHubActionsMigrationTests.swift` (with Rust/formal jobs in
  [`inference-ci.example.yml`](../../specs/inference-ci.example.yml) wired
  incrementally in `ENG-02`/`FV-01`..`FV-03`/`PERF-R2-02`).
- `unpolar` `.github/workflows/ci.yml` (regenerated cleanly via `make gen-steps`
  from `tools/repo/{gen_steps,workflow_templates}.py` under `GEN-01`) and
  `tools/repo/ci_gate.py` enforce mandatory `check-apple` on Apple PRs within
  `<= 5` concurrent `macos-26` jobs and pass
  `test_018_apple_target_skeletons.py`.
- Empirical PR runs on both repositories confirm `ci-gate` fails if the macOS
  job fails or is skipped, and merges cleanly when green; evidence is recorded
  in [../HANDOFF.md](../HANDOFF.md).

## Stop conditions

Do not start before R1 completes (`065a`). If
GitHub-hosted `macos-26` runners remain capacity-constrained at the start of
R2, escalate to the owner to provision a dedicated macOS CI runner rather than
silently skipping the check.
