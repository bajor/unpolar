---
id: "P01a"
trail: P
repository: github.com/bajor/unpolar-performance
depends_on: []
status: Done
completed_at: 2026-12-11
completed_commit: "059cc75a4920b9d6f13cb5ff56ce84fcdcc8d1d7"
completed_ref: "https://github.com/bajor/unpolar-performance/pull/2"
---
# P01a. Let unpolar-performance hold each repository's performance reports

**[user requirement, 2026-12-05 UTC]** The performance reports of the R1
repositories land in the open repository `github.com/bajor/unpolar-performance`,
under `reports/<repo>/`, and its site lists them at
<https://bajor.github.io/unpolar-performance/raporty.html>, beside the pages
that explain each limit. They replace the journey repository
`github.com/bajor/unpolar-dss`, which the owner removed on 2026-12-05.

**[user requirement, 2026-12-03 UTC]** A report holds only performance: the
path performance took, where it got worse and where it got better in
inference time, memory and CPU use, every speed and performance value, and
every training metric. No other value enters it: no commit counts, code
size, gate results, review findings or agent cost. Every value is a result
the performance skills already wrote, never a new measurement (PERF-12).

**[user requirement, 2026-12-03 UTC]** Each report also tells the story
behind the numbers, so the owner can rebuild it later: what changed and in
which commits, and why performance got worse or better, with code fragments
where they show it and the output of the performance tests run after each
change.

**[design choice]** This card gives `unpolar-performance` one performance
chain per repository; cards P03c and 066g then give the product and inference
repositories their `perf-report` skills right after each is created (`066h` for
`unpolar-training` waits for R2+ per `ADR-0055`). `github.com/bajor/unpolar-sites`
is active from the start of R1 (`ADR-0068`), writes no performance record
anyway, and plugins are measured in the product that pins them (`unpolar`), by
PERF-04's byte caps on the built extension and by the `perf-check` workloads
that run them. The architecture repository gets no chain either: it measures
nothing, and its limits are explained on the same site by its `refresh-limits`
skill. Card P03c runs after P01a, and 066g runs after P01a in `unpolar-inference`
(`066h` is deferred to R2+ with `unpolar-training`; each implements its inline
`-bdd` spec directly inside its own PR per ADR-0064).

## Terms

**[design choice]**

- **Performance record**: a file whose values a chain cites. `scripts/check_reports.py`
  maps each repository to its records; no repository declares them:
  - `unpolar`: every record under `performance/measurements/` (PERF-09 and
    PERF-10, [task P09](P09-device-performance-history.md));
  - `unpolar-inference` and `unpolar-training` (R2+, ADR-0055): the
    `metrics-history` entries under `docs/measurements/history/` (HIST-01, tasks
    [069a](069a-inference-metrics-history.md) and R2+ deferred
    [066f](066f-training-metrics-history.md)).
- **Budget-cited record**: a dated measurement record that a value of
  `perf/budgets.yaml` (`unpolar`) or `contract/profiles.yaml`
  (`unpolar-inference`) cites (BUDGET-03). It has no rows; the entry's Path
  names it.
- A value that no record in the checkout holds, such as PERF-04's byte
  sizes, PERF-07's host timings or a nightly or release run kept only in
  GitHub Actions, is not in a report: advisory/weekly `perf-report` (`PERF-12`,
  ADR-0064 decision 16) cites only what the checkout holds.
- **Value**: a measured statistic of a metric, such as a p95 latency or a
  kernel peak; not a raw sample, a version, a digest, or a budget or
  envelope setting.
- **Record fields**: each value in a performance record carries `metric`,
  `statistic`, `unit`, `value`, `command`, `threshold_pct` and, where the
  record has a baseline, `baseline_record` and `baseline_value`; each
  record carries its `outcome` where its gate gives one. `command` is the
  command that reproduces the value at the measured commit, which HIST-01
  calls the value's source. `threshold_pct` is the metric's
  `max_regression_pct` budget in a `perf-check` record (section 29.8) and
  the measured noise band in a history entry (tasks 069a and R2+ 066f), or
  `none`. A `perf-check` or `metrics-history` record (under
  `docs/measurements/history/`) with a value past its threshold, either
  way, also carries `cause`: the commit or pin move its investigation
  attributes the change to, how it showed that, such as a rerun at the
  parent commit or a profile, what it found and the profile file it saved;
  or `unknown` with what it tried. This list is the one home of the fields;
  tasks P09, 069a, and R2+ 066f write them, and this card's fixtures use them.
- **Training metric**: a value of the training repository's metrics
  history. A trained model's measured quality ([section
  8.9](../../08-ml-architecture.md#89-measurement-against-the-original)) is
  not one: HIST-01 keeps it out of the history, and its gating statistics
  are computed on a user's marked test pairs.
- **Baseline**: the `baseline_record` a value names. A history entry names
  the newest earlier entry on `main`'s ancestry of the same history with the
  same host or device class, OS, tool versions and workload, as task P09's
  step 2 picks a device baseline.
- **Direction**: whether a metric is better lower or higher. `reports/README.md`
  lists each metric with its direction, starting with lower for
  time, memory, CPU time, energy, bytes, counts of work, terminations,
  relaunches and divergence, and higher for throughput. A metric not on the
  list, such as a thermal state, has none.
- **Verdict**, decided in this order:
  1. `none` for a `no record` or `blocked` row;
  2. `new baseline` when the value names no baseline;
  3. `unclassified` when the metric has no direction, the baseline is 0 or
     not a number, or the threshold is `none`; the delta is then empty;
  4. otherwise `regression` or `improvement` when the value is worse, or
     better, in its direction than its baseline by more than its
     `threshold_pct`, and `within threshold` when it is not. Example: with
     a threshold of 10%, a p95 latency of 120 ms against 100 ms is a
     regression (+20.0%), 95 ms is within the threshold (-5.0%) and 85 ms
     is an improvement (-15.0%).

## Read first

- [Agent protocol](../agent-protocol.md)
- [PERF-12](../../20-enforcement.md#203-gate-catalog)
- The site's rules and build as they stand:
  <https://github.com/bajor/unpolar-performance/blob/main/AGENTS.md>,
  `scripts/build.py` and `scripts/check_site.py`
- What the performance records hold: [section
  29.7](../../29-device-performance.md#297-metrics-and-benchmarks) and tasks
  P09, 066f and 069a

## Dependencies

- None in the backlog (`github.com/bajor/unpolar-performance` is an independent
  open GitHub Pages repository, [section 5.1](../../05-monorepo.md#51-repository-set)).

## Deliver

In `github.com/bajor/unpolar-performance`:

1. **One chain per repository.** A report is
   `reports/<repo>/<YYYY-MM-DD>-<to7>.md` for `unpolar` and `unpolar-inference`
   (plus `unpolar-training` in R2+ when `066f`/`066h` activate per `ADR-0055`).
   `scripts/check_reports.py --covers <repo> <sha>`
   and `--last-end <repo>` read one repository's chain: each report starts
   where the previous one of that repository ended, and the first starts at
   `root`. `scripts/build.py` lists every report on `raporty.html`, newest
   first per repository, linking its file and its charts, and the site's
   main page links that list.
2. **Metrics rows.** `reports/metrics/<repo>.csv` holds one row for every
   value of every performance record the range added, failing runs
   included, never a selection. A helper writes the rows from the record
   fields; no one edits them by hand. The columns are fixed, and no
   repository adds one:
   - the row ID `<repo>:<to7>:<n>`, unique across the reports, the range's
     first and last commit, and the last commit's author date (UTC);
   - the record's path and the commit it measured;
   - the device or host class, never a device identifier, the workload or
     command, the metric, its statistic, unit and direction;
   - the value, its baseline value and baseline record, the delta in
     percent and the threshold;
   - the record's outcome, or `none` when it has none, and the verdict.

   A range that added no record has one row, `no record` with its reason,
   such as an evidence-only range. A value that could not be measured is a
   `blocked` row with its reason.
3. **Report format.** Write it, with the list of metric directions and the
   rules for excerpts and charts, in `reports/README.md`, its one home. In a
   report a SHA is a commit of the report's repository. A report starts
   with its H1 and two lines: `- Range:` with the repository and both full
   SHAs, or `root` and the last SHA for its first report, and
   `- Records:` with the number of records and rows it cites. Then it has
   these sections, in this order, and no other:
   - `## Path`: at most 8 tagged bullets that tell, in the order it
     happened, what the range did to performance and why, citing commits
     and row IDs, naming any pin the range moved (`DecisionKit` tag or
     `@unpolar/sites` release tag from `github.com/bajor/unpolar-sites`)
     and every budget-cited record the range added; or "None".
   - `## Changes`: every commit of the range, oldest first: its short SHA,
     its subject and its Entire checkpoint ID when it has one; what it
     changed and why, from its message, diff and checkpoint, tagged
     **[verified]** with the SHA; and the row IDs of the records that
     measured it, or "no record measured it". Consecutive commits with one
     purpose may share a bullet that names each SHA.
   - `## Regressions` and `## Improvements`: one `###` write-up per group
     of rows that one explanation covers, or "None". A write-up starts
     with four lines:
     - `- Rows:` the row IDs it explains. Each row with the section's
       verdict is on the Rows line of exactly one write-up of that section,
       and a Rows line names no row with another verdict; the prose may
       cite any row.
     - `- Commits:` each commit the change is attributed to: a commit
       after the one the baseline measured and up to the measured one, in
       this range or an earlier one; an earlier commit links the report
       whose Changes names it. For a pin move it is the commit that moved
       the pin, with both pinned versions. When no commit can be named, it
       is `unknown` with those two commits. A commit is tagged
       **[verified]** when a cited record's `cause` shows the attribution,
       or when it is the only commit between those two that is not
       evidence-only, so the delta spans it alone; and **[interpretation]**
       otherwise.
     - `- Why:` the cause, tagged **[verified]** when a cited record's
       `cause` shows it and **[interpretation]** when it is read from the
       diff; or `unknown` with what was tried.
     - `- Reproduce:` inline commands that rerun the delta: check out the
       commit the baseline measured and the measured commit, and run each
       cited value's `command` at both; for each commit Commits names, the
       same at that commit and its parent.

     Then, where they explain the cause, excerpts and charts.
   - `## Failed and blocked`: each record whose outcome is fail or blocked,
     failing runs before a fix included, with the commit that fixed it if
     the range holds one, and each `blocked` row; or "None".
   - `## Charts`: the charts added or redrawn.

   An **excerpt** is a fenced block of at most 20 contiguous lines copied
   unchanged from one source named on the line above it: a hunk of
   `git show <sha> -- <path>`, with its `+`, `-` and space prefixes, or the
   file `<path>` at `<sha>`, for a commit that Changes or Commits names; a
   performance record that a cited row names, which holds the test run's
   raw samples, statistics and outcome; or a profile file that a cited
   record's `cause` names. Its info string names its language, such as
   `diff` or `swift`, never `text`. Every fenced block in a report is an
   excerpt; Reproduce commands are inline. An excerpt holds no
   **identifier**: an e-mail address, a path under `/Users/` or `/home/`, a
   UUID (8, 4, 4, 4 and 12 hex digits joined by dashes), or a device
   identifier of 8 hex digits, a dash and 16 hex digits. Commit SHAs and
   digests are allowed.

   A **chart** is an SVG the charts helper draws from the metrics rows, in
   the site's black-and-white style. The site copies no screenshot or
   profile view: pixels can show a device name or a user's data that no
   check can read. Example: a write-up attributing a 23% slower list scroll
   to commit `abc1234` shows the 12-line hunk of `abc1234` that made paging
   read the whole history, the five heaviest call paths of the record's
   profile file and the scroll chart; it passes. The same write-up with an
   Instruments screenshot fails: the check accepts no image the helper did
   not draw.
4. **Shared helpers.** `scripts/` holds the helpers every chain calls, each
   taking `--repo`: a facts helper that lists the range's commits with
   their subjects, messages, changed paths and checkpoint IDs, its pin moves
   and the records it added; the metrics helper; and the charts helper,
   drawing each metric per device or host class and workload across the
   chain, with regressions and improvements marked and labelled with the
   commit each row measured. No other repository carries a copy.
5. **Check.** `scripts/check_reports.py` fails when:
   - a chain has a gap, failing only that repository;
   - a report has a header line or section outside the format or out of
     its order, a Path of more than 8 bullets, or no metrics rows;
   - a row has a column outside the format, or neither a record path nor
     `no record` or `blocked` with a reason, or a verdict that does not
     follow from the rules above;
   - a regression or improvement row is not on the Rows line of exactly
     one write-up of its section, a Rows line names a row with another
     verdict, or a write-up lacks one of its four lines;
   - an excerpt is longer than 20 lines, lacks its source line, has `text`
     as its info string or holds an identifier;
   - an image is not a chart the helper drew.

   With `--source <checkout>` it also fails when `## Changes` does not name
   a commit of the range; an excerpt is not a contiguous run of lines of
   its source; a Reproduce line lacks the commit the baseline measured, the
   measured commit, a commit that Commits names or a cited value's
   `command`; a performance record the range added has no rows; a cited
   record is missing or holds other values; or Path does not name a
   budget-cited record the range added. `make check` runs it over every
   chain, so the site's CI runs it before publishing.
6. **Per-repo sync metadata (`data/meta.json`).** Add an optional map
   `source_commits` alongside `source_commit` (which remains
   `unpolar-architecture`'s SHA for backward compatibility) so `unpolar`
   (`P03d`), `unpolar-inference` (`066i`), and `unpolar-sites` (`036d`) record
   and check their own repo-local synced commit SHAs without resolving an
   `unpolar-architecture` SHA in their git histories.

## Verification and evidence

Fixture reports with two chains, their records written with the record
fields:

- Fail: a gap in one chain, failing only that repository; a report without
  rows; a report with a `## Cost` section; a row with a `tokens` column; a
  regression row on no Rows line or on two; an improvement write-up whose
  Rows line names a regression row; a write-up without `- Rows:`,
  `- Why:` or `- Reproduce:`; a 21-line excerpt, an excerpt without its
  source line and excerpts holding a `/Users/<name>/` path or a UUID; a PNG
  screenshot; a verdict the rules contradict.
- Pass: `blocked` and `no record` rows with a reason; a write-up whose
  Commits and Why are `unknown`; an excerpt holding a full commit SHA.
- Fail with `--source`: a record the range added without rows; a row whose
  value differs from its record; a commit missing from `## Changes`; an
  excerpt that is not in its source; a Reproduce line without the commit
  the baseline measured.
- `raporty.html` lists a fixture report under its repository, and the
  main page links it.

## Stop conditions

No estimate, and no value without the record that holds it; a value that
cannot be read is `blocked`. No measurement by the reports and no threshold
they invent, and no cause they invent: a cause no record shows is
**[interpretation]** or `unknown`. No column or section outside performance
and the commits behind it. No value, excerpt or chart from a user's data or
a user's model, no device name or identifier, and no screenshot: the site is
public. No rewrite of a published report. No product code.

## Acceptance

- `check_reports.py --covers <repo> <unrecorded commit>` fails naming the
  repository, and passes once a report covers the commit.
- A report with a section, or a row with a column, outside the format
  fails, naming it; so does a regression row the report does not list.
- A regression write-up without its Why or Reproduce line, a row on two
  write-ups, an excerpt over 20 lines or holding an identifier, and an
  image the helper did not draw each fail, naming it.
- With `--source`, a record the range added without rows, a row whose value
  differs from its record, a commit missing from `## Changes`, an excerpt
  that is not in its source and a Reproduce line without the commit the
  baseline measured each fail.
- The helpers run with `--repo` from another repository's checkout and write
  only into `unpolar-performance`, and the site lists the new report after
  its CI publishes.
