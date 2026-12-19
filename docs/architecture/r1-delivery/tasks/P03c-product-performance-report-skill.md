---
id: "P03c"
trail: P
repository: github.com/bajor/unpolar
depends_on: ["P09"]
status: Done
completed_at: 2026-12-17
completed_commit: "fcd0d6b92cb96917b238901db420dfe3d97b4ca0"
completed_ref: "https://entire.com/gh/bajor/-/trails/68/changes/unpolar/16"
completed_commits:
  - "fcd0d6b92cb96917b238901db420dfe3d97b4ca0"
  - "62ae2e749d2adc475263af04c9a536f431bf26d3"
completed_refs:
  - "https://entire.com/gh/bajor/-/trails/68/changes/unpolar/16"
  - "https://entire.com/gh/bajor/-/trails/68/changes/unpolar-performance/6"
---
# P03c. Performance report skill for the product repository

**[user requirement, 2026-12-03 UTC]** A `perf-report` skill records the performance of each push as a report in `github.com/bajor/unpolar-performance`, under `reports/<repo>/` (<https://bajor.github.io/unpolar-performance/raporty.html> lists them): the path it took, its regressions and improvements
in time, memory and CPU use, and every value the performance skills
recorded, each cited by its record path and never measured again (PERF-12).
Each report also tells the story behind the numbers: what each commit of the
push changed and why, and why each regression and improvement happened,
with excerpts of code and profiles where they show it.
No other value from this repository enters a report.

**[design choice]** Cards P03c and 066g give the product and inference
repositories this skill right after each is created (`066h` for
`unpolar-training` is deferred to R2+ per `ADR-0055`); in R1
`github.com/bajor/unpolar-sites` lives separately (`ADR-0068`) and writes no
performance record ([task P01a](P01a-performance-reports-for-every-repository.md)).
The repository is created in task P01; this card runs after P03a, P01a, and
P09, because it needs skill discovery (P03), `verification_skills` (P03a),
`unpolar-performance` report chains (P01a), and `perf-check` records (P09). It
is an advisory leaf card.

## Read first

- [Agent protocol](../agent-protocol.md)
- [PERF-12](../../20-enforcement.md#203-gate-catalog)
- [Task P01a](P01a-performance-reports-for-every-repository.md): its terms, the chains, metrics rows, report format and helpers
- [Application-specific
  skills](../../21-skills.md#215-application-specific-skills-monorepo-only)
- Where the reports land: <https://github.com/bajor/unpolar-performance/tree/main/reports>, listed at <https://bajor.github.io/unpolar-performance/raporty.html>

## Dependencies

- P01: the repository and the `make` targets.
- P03 and P03a: skill discovery and SKL-02's `verification_skills`.
- P09: `performance/measurements/` records and `perf-check` history.

## Deliver

1. Write `.agents/skills/perf-report/SKILL.md` for this repository. Its launch clones `github.com/bajor/unpolar-performance` once and stops when that checkout has changes it did not make; it records, runs the check, commits there, and pushes that commit only after this repository's push succeeds, so a report never names a commit the remote lacks. It records only what P01a's report format allows: this repository's pushes as their own chain under `reports/<repo>/`, through the helpers of `unpolar-performance` with
   `--repo unpolar`. Its reports name every commit of the range under
   `## Changes` and explain each regression and improvement in a write-up,
   as P01a's format asks; no token usage, gate result or review finding enters a report. The skill carries no copy of the helpers.
2. Its doctor checks this repository's origin, the `unpolar-performance` checkout and its push access, and prints the next range for
   `unpolar`.
3. Performance: its records are the ones P01a's check maps to `unpolar`.
   Record every value of every record the range added under
   `performance/measurements/` (PERF-09 and PERF-10, [task
   P09](P09-device-performance-history.md)), failing runs included: for each
   device class and workload the latency, CPU time, kernel peak footprint,
   work counts, file growth, responsiveness, energy and thermal values the
   record holds ([section
   29.8.1](../../29-device-performance.md#2981-r1-pre-publication-regression-check)), with its
   baseline, delta, threshold and outcome. Path names each budget-cited
   record the range added (BUDGET-03, task P01a). Each write-up takes its
   Why from the cited record's `cause` and may show an excerpt of the
   profile file `perf-check` saved with it (task P09). The skill runs on its
   manual/weekly advisory cadence (`PERF-12`, ADR-0064 decision 16) using the
   records `P09` already wrote (never blocking local `pre-push`).
4. When the range moves the DecisionKit inference tag or the `@unpolar/sites`
   tag (`github.com/bajor/unpolar-sites`), the report's Path names
   the pinned range, so a regression brought by an engine or plugin update shows
   where it came from.
5. Add `make check-perf-reports`, which runs `unpolar-performance`'s
   `scripts/check_reports.py --covers unpolar <HEAD> --source .`, as a
   manual/weekly advisory target (PERF-12 per
   [ADR-0064](../../adr/0064-architecture-review-hardening.md) decision 16 —
   not a blocking local `pre-push` hook and not in GitHub Actions PR builds).
   Register the skill path in `verification_skills` (SKL-02).

## Verification and evidence

On a disposable branch, run `make check-perf-reports` before recording a
commit: it reports the uncovered commit. Record it with the skill, and
`make check-perf-reports` passes. Seed a `perf-check` record the report does
not cite, and separately a report with a token-cost section:
`make check-perf-reports` fails naming each. Record a three-commit range in
which one commit seeds a launch slowdown: `## Changes` names all three commits,
and the regression write-up names the seeded commit, shows its hunk, takes Why
from the record's `cause` and gives the commands that reproduce it.

## Stop conditions

No value a command cannot reproduce and no estimate: a value that cannot be
measured is `blocked` with its reason. No performance measurement in this
skill. No value other than performance: no commit counts, code size, gate
results, review findings or agent cost. No copy of `unpolar-performance`'s helpers in this repository. Published reports are never rewritten.

## Acceptance

- A fresh session in this repository discovers `perf-report`.
- The repository's first report covers its history from `root` and has its
  metrics rows.
- Every value of the range's `perf-check` records is a metrics row, and the report holds no section outside P01a's format.
- `## Changes` names every commit of the range, and every regression and
  improvement has a write-up with its commit, cause and the commands that
  reproduce it.
- `make check-perf-reports` fails for an unrecorded pushed commit and passes
  after the skill records it.
