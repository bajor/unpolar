---
id: "066h-bdd"
trail: I
repository: github.com/bajor/unpolar-post-training
depends_on: ["066h"]
verifies: "066h"
status: Deferred
release: R6
---
# 066h-bdd. Gherkin scenarios for 066h: Performance report skill for the training repository

**Moved to R6 (formerly R3 in ADR-0081; renumbered by ADR-0084 and ADR-0089)** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md), superseding the 2026-12-06 R2 deferral of [ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): the project's open model tuning and the publication of its models ship in R6; this card does not run in R1, R2, R3, R4 or R5.

**[user requirement, 2026-12-03 UTC]** Show with Gherkin scenarios that the
merged task [066h](066h-training-performance-report-skill.md) records each push of the
training repository as a report in `unpolar-performance` with performance and training metrics
and the commits and causes behind them, that every value of its metrics
history becomes a metrics row cited by its path, and that PERF-12 blocks an
unrecorded push, under the
[follow-up protocol](../bdd-follow-ups.md).

## Read first

- [Follow-up protocol](../bdd-follow-ups.md)
- [Task 066h](066h-training-performance-report-skill.md) and the sources its Read first
  lists

## Behavior scenarios

Every scenario carries `@task-066h`; B1 to B7 and A3 also carry
`@agent`, because they need the `unpolar-performance` checkout that a local session has and
the GitHub Actions run does not.

- **B1.** Given a pushed commit with no report for `unpolar-post-training`,
  when the pre-push hook runs, then PERF-12 fails naming the repository and
  the commit.
- **B2.** Given the skill run for that range, when `make check-perf-reports` runs,
  then it passes, and the newest metrics rows name the range's last commit.
- **B3.** Given two `metrics-history` entries the range added, when the skill
  records the range, then every value of every entry, from the wall time
  and peak memory of `derive` and `check` to the MODEL-05 divergence
  numbers, is a row with its path, baseline and delta, and no benchmark ran.
- **B4.** Given a range that added no history entry, when the skill records
  it, then its one row is `no record` with the reason, and `make check-perf-reports` passes.
- **B5.** Given a history entry the range added that no row cites, when
  `make check-perf-reports` runs, then it fails naming the entry.
- **B6.** Given a report with a token-cost section, when `make check-perf-reports` runs, then it fails naming the section.
- **B7.** Given a range of three commits in which one raises the peak memory
  of `derive` past its threshold, when the skill records it, then
  `## Changes` names all three commits, and the regression write-up names
  that commit, shows its hunk, tags Why **[interpretation]** and gives the
  commands that reproduce it.

## Architecture scenarios

- **A1.** Given this repository's tree, when it is searched, then it holds
  no copy of `unpolar-performance`'s helpers, and the skill calls them with
  `--repo unpolar-post-training`.
- **A2.** Given this repository's GitHub Actions workflow, when it is read, then
  no step runs `check-perf-reports`.
- **A3.** Given a fresh session in this repository, when it lists its
  skills, then it discovers `perf-report` (`@agent`).

## Seeded deviations

On disposable branches:

- Leave PERF-12 out of the pre-push hook: B1 fails.
- Run a benchmark in the skill instead of citing a result: B3 fails.
- Record only the newest history entry of the range: B3 fails.
- Write token usage as a `## Cost` section: B2 fails.
- Run `check-perf-reports` without `--source`: B5 fails.
- Name in `## Changes` only the commits a history entry measured: B7
  fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B7, A1 to A3 and the deviations above.
