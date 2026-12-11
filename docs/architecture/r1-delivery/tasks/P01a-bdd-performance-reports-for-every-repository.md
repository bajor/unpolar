---
id: "P01a-bdd"
trail: P
repository: github.com/bajor/unpolar-performance
depends_on: []
verifies: "P01a"
status: Merged
merged_into: "P01a"
---
# P01a-bdd. Behavioral spec for P01a: `unpolar-performance` holds each repository's performance reports

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `P01a` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16) and aligned with `repository: github.com/bajor/unpolar-performance` ([ADR-0067](../../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md)). Implement the `B*`/`A*` behavioral tests directly using `pytest` inside card `P01a`'s PR rather than as a separate blocking follow-up PR.

**[user requirement, 2026-12-05 UTC]** Verify with behavioral tests that
[P01a](P01a-performance-reports-for-every-repository.md) keeps
one chain of performance reports per repository in
`github.com/bajor/unpolar-performance`, with a metrics row for every value
of the performance records, nothing but performance and the commits and
causes behind it, and a site page that lists every report, under the
[inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task P01a](P01a-performance-reports-for-every-repository.md), its terms,
  and the sources its Read first lists

## Execution order

Runs directly with `P01a` in `github.com/bajor/unpolar-performance` (day-1
parallel root; [order](../bdd-follow-ups.md#order-and-execution)). Card
`066g` reads this specification (`066h` for `unpolar-training` is deferred to
R2+ per `ADR-0055`).

## Behavior checks

Every behavioral check carries `@task-P01a` and `@agent`, because each needs the
`unpolar-performance` checkout that a local session has and the GitHub Actions
build does not. Each runs that checkout's `scripts/check_reports.py` on
fixture reports with two chains.

- **B1.** Given a gap in repository A's chain, when `--covers A <sha>` and
  `--covers B <sha>` run, then only A's check fails, naming the gap.
- **B2.** Given a report without metrics rows, when the check runs, then it
  fails naming the report.
- **B3.** Given a report with a `## Cost` section, and separately a metrics
  row with a `tokens` column, when the check runs, then each fails naming
  the section or the column.
- **B4.** Given a row whose verdict its value, baseline, direction and
  threshold contradict, a regression row missing from `## Regressions`, and
  an `## Improvements` write-up whose Rows line names a regression row,
  when the check runs, then each fails naming the row.
- **B5.** Given a row `blocked` with a reason, a row `no record` with a
  reason, and a row `unclassified` whose record applies no threshold, when
  the check runs, then it passes.
- **B6.** Given two fixture reports of two repositories, when the site is
  built, then `raporty.html` lists each under its repository, newest first,
  linking its file and charts, and the main page links `raporty.html`.
- **B7.** Given a fixture checkout, a record the range added that no row
  cites, a row whose value differs from its cited record, a commit of the
  range that `## Changes` does not name, an excerpt that is not a contiguous
  run of lines of its source, and a Reproduce line without the commit the
  baseline measured, when the check runs with `--source`, then each fails
  naming the record, row, commit, excerpt or write-up.
- **B8.** Given a regression write-up without `- Why:`, an improvement
  write-up without `- Reproduce:`, a regression row on the Rows lines of two
  write-ups, an excerpt of 21 lines, an excerpt without its source line,
  excerpts holding a `/Users/<name>/` path or a UUID, and a PNG screenshot,
  when the check runs, then each fails naming the write-up, row, excerpt or
  image; given the same write-ups complete, each row on one Rows line, a
  20-line excerpt with its source line that holds a full commit SHA, and a
  chart the helper drew, it passes, and so does a write-up whose Commits and
  Why are `unknown`.

## Architecture checks

- **A1.** Given the helpers run with `--repo` from a checkout of this
  repository, when the files they wrote are listed, then all are inside the
  `unpolar-performance` checkout.
- **A2.** Given a fixture range, when the metrics helper runs twice, then
  both runs write equal rows.

## Seeded deviations

On disposable branches of `unpolar-performance`:

- Check every repository against one chain: B1 fails.
- Accept a report without metrics rows: B2 fails.
- Accept a section or a column outside the report format: B3 fails.
- Skip the check that each regression row is listed: B4 fails.
- Leave a report out of `raporty.html`: B6 fails.
- Skip the comparison with the checkout: B7 fails.
- Accept a write-up without its Why or Reproduce line, an excerpt of any
  length, or an image the helper did not draw: B8 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B8, A1, A2 and the deviations above.
