---
id: "078c"
trail: I
repository: github.com/bajor/unpolar
depends_on: ["079"]
owner_gate: true
status: Planned
---
# 078c. Take each engine release in the app

**[user requirement, 2026-12-04 UTC]** CI/CD takes the newest release of the
engine library. A MINOR release merges on its own once every product gate
passes on the floor devices; a MAJOR release, which changes the contract,
waits for a maintainer
([ADR-0052](../../adr/0052-engine-releases-flow-into-the-app.md) decision 4).

## Read first

- [Agent protocol](../agent-protocol.md)
- [ADR-0052](../../adr/0052-engine-releases-flow-into-the-app.md) and [ADR-0037](../../adr/0037-inference-repository.md) decisions 4 and 5
- [Task 072a](072a-pin-engine-and-serve-port.md), which added the pin and `tools/repo check-pins`
- [Protected paths](../../20-enforcement.md#204-protected-paths), [pipelines](../../24-github-actions-automation.md#241-workflows) and [the protected-path block](../../24-github-actions-automation.md#244-protected-path-gate)
- `entire agent-help trail merge` and `entire agent-help trail finding`

## Deliver

1. Add `.github/workflows/pin-bump.yml`, run on `workflow_dispatch` or a weekly
   schedule (not hourly, avoiding continuous root-set full rebuilds;
   [ADR-0064](../../adr/0064-architecture-review-hardening.md),
   [ADR-0070](../../adr/0070-github-hosting-and-github-actions-cicd.md)).
   `tools/repo bump-pin decisionkit` reads the release tags of `main` on
   `github.com/bajor/unpolar-inference` (used directly by `Package.swift` /
   `Package.resolved`) and stops when none is newer than the pin. Otherwise
   it commits the new tag to the DecisionKit requirement in `Package.swift`
   and to its `Package.resolved` entry on the branch `bump/decisionkit`, one
   commit per release, pushes it and creates or updates the PR/trail change. The
   change description holds the `release-info` facts and links the release's
   chart index.
2. Add `tools/repo check-pins --bump` (PIN-01) (omitting retired `PERF-07`, superseded in R2 by `PERF-13` + blocking `PERF-09`,
   advisory/R2+ per [section 20.3](../../20-enforcement.md#203-gate-catalog) and
   `tools/repo propose-artifact` deferred to R2 model proposals), and let `policy-gate`
   emit `needs_maintainer_approval=false` only for a diff it accepts: the diff
   touches only the DecisionKit requirement and its resolved entry, the new tag
   is a release on `github.com/bajor/unpolar-inference` `main` newer than the
   pinned one, and `contract/VERSION` is equal at both tags (with `PERF-09` and
   `PERF-10` running in live-CI `device-lab` mode on `bump/decisionkit` without
   requiring an edit to `performance/measurements/`, so `PIN-01` never deadlocks
   against `POL-01`). Any other diff to a protected path triggers
   `policy-approval` on Environment `protected-paths`.
3. When the `bump/decisionkit` PR's `ci-gate` passes (including `device-lab`
   `PERF-01`/`PERF-09`/`PERF-10`), the workflow merges the MINOR bump linearly
   via GitHub auto-merge (`gh pr merge --rebase`) or `entire trail merge --json`
   using the configured CI token (`owner_gate: true` provisioning prerequisite
   in `HANDOFF.md`). When `ci-gate` fails, it posts a review finding naming the
   failing gate and leaves the PR/change open; the next release moves the same
   branch forward.

## Verification and evidence

On a disposable copy of the pipeline and the inference repository's fixture
releases: a MINOR release merges with no human step after PERF-01, PERF-03,
PERF-09, PERF-10 and SMK-01 pass on the floor devices; a MAJOR release stays
blocked for a maintainer; a MINOR release whose PERF-01 fails stays open with
a finding and is not merged; a tag older than the pin, a tag outside the
inference `main` and a bump diff with one more file each keep the block. A
second release while a bump is open adds a commit to the same branch.
Validate the workflow YAML with `actionlint` and `ruby -ryaml`. Observe one merge by the
workflow identity and record its URL.

## Stop conditions

Never pass `--force`, never retry a failed test and never change a gate,
budget or tolerance so that a bump passes. Do not move the pin in a feature
change (run `unpolar-pin-bump` only manually or on its weekly ADR-0064
schedule). If the pipeline identity cannot merge, stop at a green change for a
human merge and report the blocker.

## Acceptance

A new MINOR release of DecisionKit reaches the product's `main` with no human
step when every gate passes on the floor devices, and a MAJOR or a failing
release never does.
