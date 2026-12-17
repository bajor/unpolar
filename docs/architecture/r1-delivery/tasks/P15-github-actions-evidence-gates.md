---
id: "P15"
trail: P
repository: github.com/bajor/unpolar
depends_on: ["P14"]
status: Done
completed_at: 2026-12-12
completed_commit: "213ba57105c519e9107ff699a729f7187f342e0d"
completed_ref: "https://entire.com/gh/bajor/-/trails/48/changes/unpolar/10"
---
# P15. Enforce changelog, scenario, and device evidence in GitHub Actions

**[user requirement, 2026-11-18; amended by ADR-0064, ADR-0065, ADR-0067, and ADR-0070]**
Inspect the GitHub Actions workflows, environments, and rulesets in
`github.com/bajor/unpolar`. CI fails for missing required changelog updates or
missing/failing linked behavioral tests on hosted PR runners (`ubuntu-latest` /
`macos-26`), while `device-lab` runner execution on `main`, nightly, release and
`perf/*`/`bump/*` branches is wired and activated in
[task 017b](017b-github-actions-device-lab-runners.md) once self-hosted runners
exist.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Workflows](../../24-github-actions-automation.md#241-workflows)
- [Runners and hardware](../../24-github-actions-automation.md#243-runners-and-hardware)
- [Settings](../../24-github-actions-automation.md#246-settings)
- [GitHub Rulesets and Entire integration](../../24-github-actions-automation.md#247-github-rulesets-and-entire-integration-ghbajor)

## Dependencies

- P01: the connected, required `.github/workflows/ci.yml` (`ci-gate`).
- P14: the shared `make` targets (actual `device-lab` runner execution activates
  later when `017b` lands; host/simulator PR jobs run immediately here).

## Deliver

1. Record the observed GitHub Actions setup (`github.com/bajor/unpolar`
   workflows, Branch Rulesets, `protected-paths` environment, and available
   hosted/self-hosted runners).
2. Add jobs to `.github/workflows/ci.yml` that call the task P14 targets:
   changelog check (`check-changelog`) and linked native behavioral tests
   (`tools/repo check-behavioral-coverage` / `BDD-01`) run on the exact commit
   (UX/visual reviews and `STYLE-01` run in nightly or release jobs).
3. Add the workflow-generator guard/template for `device-lab` jobs on
   `.github/workflows/ci.yml` (`main`, `perf/*`, and `bump/*`, docs-only
   excluded, ADR-0064; extended to `nightly.yml` in `012` and `release.yml` in
   `P17`/`063`) for the two required floor devices (`floor-mobile` +
   `floor-mac`, ADR-0065) — kept disabled until task `017b` provisions
   self-hosted runners and activates execution under task `017a`'s per-device
   locks.
4. No `continue-on-error: true` on blocking gates. Each failure names the rule
   and file. Validate workflow YAML with `actionlint` and `ruby -ryaml`.

## Verification and evidence

Push seeded changes: a missing changelog entry and a linked native behavioral
test that fails on the hosted PR runner (plus workflow-generation unit tests
verifying the `device-lab` job template emits `main`/nightly/release/`perf/*`/
`bump/*` only and excludes `docs-only`). Push one clean change and one docs-only
change.

## Stop conditions

Do not change repository ownership, tokens or permissions. A missing runner or
device is an owner action, and the affected job fails rather than passes.

## Acceptance

- Each seeded change produces a failed `ci-gate` run naming its rule, and
  `entire trail merge --dry-run --json` reports it unmergeable.
- The clean change produces a passing `ci-gate` run that executed every new job.
- The observed GitHub Actions setup is recorded in the task handoff.
