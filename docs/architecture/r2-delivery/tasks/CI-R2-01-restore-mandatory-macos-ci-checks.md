---
id: "CI-R2-01"
trail: R2
release: R2
repository: github.com/bajor/unpolar-architecture
depends_on: ["BYOM-01"]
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
R2 — immediately after `BYOM-01` closes and before R2 engine, BYOM,
collection, determinism, or training implementation tracks begin — restore
mandatory macOS CI execution in GitHub Actions (either on GitHub-hosted
`macos-26` once runner capacity is reliable, or on dedicated macOS CI runners).

## Read first

- [R2 delivery README](../README.md)
- [BYOM-01](BYOM-01-custom-model-verification-architecture.md) (hard R2 pre-implementation blocker)
- [POL-R2-01](POL-R2-01-reenable-protected-paths-manual-approval.md)
- [GitHub Actions automation](../../24-github-actions-automation.md#241-workflows)
- [ADR-0070](../../adr/0070-github-hosting-and-github-actions-cicd.md)

## Deliver (start of R2, after `BYOM-01`)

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
3. Keep local `.githooks/pre-commit` and `.githooks/pre-push` Swift/Apple
   enforcement active (or confirm with the owner whether pre-commit should be
   trimmed back to fast portable checks once CI `macos-26` runners are
   reliably fast).
4. Verify empirically on both repositories that a PR touching Swift/Apple code
   triggers the mandatory macOS CI job, blocks `ci-gate` if it fails or is
   skipped, and merges cleanly when green. Record the restoration evidence in
   the active R2 handoff document and remove the temporary R1 advisory note.

## Stop conditions

Do not start before R1 completes and owner approval closes `BYOM-01`. If
GitHub-hosted `macos-26` runners remain capacity-constrained at the start of
R2, escalate to the owner to provision a dedicated macOS CI runner rather than
silently skipping the check.
