---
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
R3 BYOM tracks, or R4 training tracks begin ([ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md)) — restore
mandatory macOS CI execution in GitHub Actions (either on GitHub-hosted
`macos-26` once runner capacity is reliable, or on dedicated macOS CI runners).

## Read first

- [R2 delivery README](../README.md)
- [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md) (R2 unblocked from R3 `BYOM-01`)
- [POL-R2-01](POL-R2-01-reenable-protected-paths-manual-approval.md)
- [GitHub Actions automation](../../24-github-actions-automation.md#241-workflows)
- [ADR-0070](../../adr/0070-github-hosting-and-github-actions-cicd.md)

## Deliver (start of R2, after R1 `065a`)

1. In `github.com/bajor/unpolar-inference`:
   - Restore `.github/workflows/ci.yml` `check-swift` so it runs automatically
     on `pull_request` and `push` whenever `needs.plan.outputs.run_swift == 'true'`
     (not `workflow_dispatch`-only), and add `check-swift` back to `ci-gate`'s
     `needs` and `selected` gate.
   - Update `Tests/DecisionKitTests/GitHubActionsMigrationTests.swift` so the
     blocking `check-swift` CI gate is enforced by tests.
2. In `github.com/bajor/unpolar`:
   - Restore `.github/workflows/ci.yml` `check-apple` so it runs automatically
     on `pull_request` and `push` whenever `needs.plan.outputs.run_apple == 'true'`
     (not `workflow_dispatch`-only).
   - Restore `if plan_outputs.get("run_apple") == "true": required.append(("check-apple", ...))`
     in `tools/repo/ci_gate.py` and update
     `tools/repo/tests/test_018_apple_target_skeletons.py` accordingly.
3. Consolidate `ci.example.yml` Swift module jobs into batched `macos-26`
   jobs staying within GitHub's 5-concurrent macOS runner cap (and enable
   Cargo/CMake/`sccache` caching, or provision a dedicated self-hosted macOS CI
   runner for `unpolar-inference`'s 3-triple Rust+`ggml` builds;
   [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)).
4. Keep local `.githooks/pre-commit` and `.githooks/pre-push` Swift/Apple
   enforcement active (or confirm with the owner whether pre-commit should be
   trimmed back to fast portable checks once CI `macos-26` runners are
   reliably fast).
5. Verify empirically on both repositories that a PR touching Swift/Apple code
   triggers the mandatory macOS CI job, blocks `ci-gate` if it fails or is
   skipped, and merges cleanly when green. Record the restoration evidence in
   the active R2 handoff document and remove the temporary R1 advisory note.

## Stop conditions

Do not start before R1 completes (`065a`). If
GitHub-hosted `macos-26` runners remain capacity-constrained at the start of
R2, escalate to the owner to provision a dedicated macOS CI runner rather than
silently skipping the check.
