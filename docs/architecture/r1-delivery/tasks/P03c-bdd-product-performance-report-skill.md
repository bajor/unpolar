---
id: "P03c-bdd"
trail: P
repository: github.com/bajor/unpolar
depends_on: []
verifies: "P03c"
status: Merged
merged_into: "P03c"
---
# P03c-bdd. Behavioral spec for P03c: Performance report skill for the product repository

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `P03c` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `P03c`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-12-03 UTC; amended 2026-12-09 by ADR-0064 and 2026-12-10 by ADR-0065]**
Verify with behavioral tests that [P03c](P03c-product-performance-report-skill.md)
records advisory/weekly performance reports for the product repository in
`unpolar-performance` with commits, causes, and `perf-check` metrics rows from
the two required floor devices (`floor-mobile` + `floor-mac`), under the
[inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task P03c](P03c-product-performance-report-skill.md) and the sources its Read first
  lists

## Execution order

Runs directly with `P03c` after `P01a` and `P09` (advisory leaf;
[order](../bdd-follow-ups.md#order-and-execution)).

## Behavior checks

Every behavioral check carries `@task-P03c`; B1 to B7 and A3 also carry
`@agent`, because they need the `unpolar-performance` checkout that a local session has and
the GitHub Actions run does not.

- **B1.** Given a pushed commit with no report for `unpolar`,
  when advisory `make check-perf-reports` runs, then `PERF-12` fails naming the
  repository and commit (`pre-push` hook and PR CI remain unblocked per
  ADR-0064).
- **B2.** Given the skill run for that range, when `make check-perf-reports` runs,
  then it passes, and the newest metrics rows name the range's last commit.
- **B3.** Given `perf-check` records the range added on the two required
  floor devices (`floor-mobile` + `floor-mac`, ADR-0065), including a failing
  run before a fix with a value past its `max_regression_pct`, when the skill
  records the range, then every value of every record is a row with its path,
  baseline, delta and outcome, a write-up under `## Regressions` names that
  value's row on its Rows line and its record is under `## Failed and blocked`,
  and no benchmark ran.
- **B4.** Given a range that added no performance record, when the skill
  records it, then its one row is `no record` with the reason, and `make check-perf-reports` passes.
- **B5.** Given a `perf-check` record the range added that no row cites,
  when `make check-perf-reports` runs, then it fails naming the record.
- **B6.** Given a report with a token-cost section, when `make check-perf-reports` runs, then it fails naming the section.
- **B7.** Given a range of three commits in which one seeds a launch
  slowdown, when the skill records it, then `## Changes` names all three
  commits, and the regression write-up names the seeded commit, shows its
  hunk, takes Why from the record's `cause` and gives the commands that
  reproduce it.

## Architecture checks

- **A1.** Given this repository's tree, when it is searched, then it holds
  no copy of `unpolar-performance`'s helpers, and the skill calls them with
  `--repo unpolar`.
- **A2.** Given this repository's GitHub Actions workflow, when it is read, then
  no step runs `check-perf-reports`.
- **A3.** Given a fresh session in this repository, when it lists its
  skills, then it discovers `perf-report` (`@agent`).

## Seeded deviations

On disposable branches:

- Accept missing report in `make check-perf-reports`: B1 fails.
- Run a benchmark in the skill instead of citing a result: B3 fails.
- Record only the record that PERF-09 accepts for the pushed commit: B3
  fails.
- Write token usage as a `## Cost` section: B2 fails.
- Run `check-perf-reports` without `--source`: B5 fails.
- Name in `## Changes` only the commits a record measured: B7 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B7, A1 to A3 and the deviations above.
