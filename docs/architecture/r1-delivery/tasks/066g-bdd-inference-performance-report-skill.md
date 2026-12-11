---
id: "066g-bdd"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: []
verifies: "066g"
status: Merged
merged_into: "066g"
---
# 066g-bdd. Behavioral spec for 066g: Performance report skill for the inference repository

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `066g` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `066g`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-12-03 UTC; amended 2026-12-09 by ADR-0064]** Verify
that [066g](066g-inference-performance-report-skill.md) records advisory/weekly
performance reports for the inference repository in `unpolar-performance` with
commits, causes, and `metrics-history` rows cited by path, without blocking
ordinary local `pre-push` pushes, under the
[inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 066g](066g-inference-performance-report-skill.md) and the sources its Read first
  lists

## Behavior checks

Every behavioral check carries `@task-066g`; B1 to B7 and A3 also carry
`@agent`, because they need the `unpolar-performance` checkout that a local session has and
the GitHub Actions run does not.

- **B1.** Given a pushed commit with no report for `unpolar-inference`,
  when advisory `make check-perf-reports` runs, then `PERF-12` fails naming
  the repository and the commit (`pre-push` hook and PR CI remain unblocked
  per ADR-0064).
- **B2.** Given the skill run for that range, when `make check-perf-reports` runs,
  then it passes, and the newest metrics rows name the range's last commit.
- **B3.** Given two `metrics-history` entries the range added, when the skill
  records the range, then every value of every entry is a row with its path,
  baseline and delta, and no benchmark ran.
- **B4.** Given a range that added no history entry, when the skill records
  it, then its one row is `no record` with the reason, and `make check-perf-reports` passes.
- **B5.** Given a history entry the range added that no row cites, when
  `make check-perf-reports` runs, then it fails naming the entry.
- **B6.** Given a report with a token-cost section, when `make check-perf-reports` runs, then it fails naming the section.
- **B7.** Given a synthetic fixture range of three commits in which one slows a
  `bench/` result past its threshold (using fixture `docs/measurements/history/`
  entries before task `078`), when the skill records it, then `## Changes`
  names all three commits, and the regression write-up names that commit,
  shows its hunk, takes Why from the record's `cause` tagged **[verified]**
  (any supplemental diff explanation tagged **[interpretation]**) and gives
  the commands that reproduce it.

## Architecture checks

- **A1.** Given this repository's tree, when it is searched, then it holds
  no copy of `unpolar-performance`'s helpers, and the skill calls them with
  `--repo unpolar-inference`.
- **A2.** Given this repository's GitHub Actions workflow, when it is read, then
  no step runs `check-perf-reports`.
- **A3.** Given a fresh session in this repository, when it lists its
  skills, then it discovers `perf-report` (`@agent`).

## Seeded deviations

On disposable branches:

- Accept missing report in `make check-perf-reports`: B1 fails.
- Run a benchmark in the skill instead of citing a result: B3 fails.
- Record only the newest history entry of the range: B3 fails.
- Write token usage as a `## Cost` section: B2 fails.
- Run `check-perf-reports` without `--source`: B5 fails.
- Name in `## Changes` only the commits a history entry measured: B7
  fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B7, A1 to A3 and the deviations above.
