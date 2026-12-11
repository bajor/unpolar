---
id: "P15-bdd"
trail: P
repository: github.com/bajor/unpolar
depends_on: []
verifies: "P15"
status: Merged
merged_into: "P15"
---
# P15-bdd. Behavioral spec for P15: GitHub Actions evidence gates

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `P15` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `P15`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC; amended 2026-12-09 by ADR-0064, 2026-12-10 by ADR-0065 and ADR-0067]**
Verify with behavioral tests that [P15](P15-github-actions-evidence-gates.md) adds
GitHub Actions jobs that fail with no `continue-on-error: true` on missing changelog or
missing/failing native behavioral tests, and generate disabled `device-lab`
step templates for the two required floor devices (`floor-mobile` + `floor-mac`,
activated and live-tested in task `017b`) by calling the same `make` targets
as local workflows, under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task P15](P15-github-actions-evidence-gates.md) and the sources its Read
  first lists

## Behavior checks

Every behavioral check carries `@task-P15`.

- **B1.** Given the `unpolar` PR pipeline files produced by task `P15`, when
  they are read, then they hold active steps for the changelog check
  (`check-changelog`) and linked native behavioral tests
  (`check-behavioral-coverage` / `BDD-01`), plus the generator template for
  `main`/nightly/release/`perf/*` `device-lab` checks (`floor-mobile` +
  `floor-mac`, ADR-0065; activated on `main` in `017b`); no blocking
  R1-Essential step sets `continue-on-error: true` (`STYLE-01` nightly/advisory is added
  later in `012`/`P11`), and standalone verification-history files are absent.
- **B2.** Given a missing changelog entry or a failing linked native behavioral
  test, when the `make` targets those steps call run on each, then each fails
  naming its rule and file.
- **B3.** *(Moved to `018-bdd` B4 and `P09`, which create and enforce `make check-r1-performance`.)*
- **B4.** Given a clean change, when every applicable PR step's target runs on
  it, then each passes (and a docs-only change skips `device-lab` steps cleanly).
- **B5.** Given the `device-lab` step template (`017b` activates live queue
  execution), when it generates selections for delivered workload cases and
  `@device` tests of the affected closure, then the generated command template
  includes the canonical per-device OS lockfile wrapper
  (`tools/device-lock acquire --device <floor-mobile|floor-mac> -- ...` from
  [section 24.3](../../24-github-actions-automation.md#243-runners-and-hardware);
  live `017a` execution is tested in `017a` and `017b` B2).
- **B6.** Given fixture changes to a module that has a `@device` test and to
  one that has none, when the `device-lab` selection command lists what it will
  run, then it selects only that module's `@device` tests (`BDD-01`).

## Architecture checks

- **A1.** Given each new step, when its command is read, then it is one
  task P14 `make` target, and the pipeline files hold no check logic.
- **A2.** Given the `device-lab` step template, when its queue and target are
  read, then it targets the `device-lab` queue (activated in `017b`), and
  exclusion comes from the canonical `tools/device-lock` wrapper
  ([section 24.3](../../24-github-actions-automation.md#243-runners-and-hardware)),
  not GitHub Actions concurrency alone.

## Seeded deviations

On disposable branches:

- Set `continue-on-error: true` on the behavioral-coverage step: B1 fails.
- Inline the changelog check in the pipeline file: A1 fails.
- Make the `device-lab` step run workload cases only, ignoring `@device` tests:
  B6 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1, B2,
B4 to B6, A1, A2 and the deviations above.
