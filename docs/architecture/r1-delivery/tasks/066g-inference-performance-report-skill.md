---
id: "066g"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: ["066c", "P01a"]
status: Done
completed_at: 2026-12-18
completed_commit: "a6a29010ba4700de8fac8e06366aedca643e4915"
completed_ref: "https://entire.com/gh/bajor/-/trails/89/changes/unpolar-inference/11"
completed_commits:
  - "a6a29010ba4700de8fac8e06366aedca643e4915"
  - "a8c10e035abf33ad0ba3357f6441ef2c4aeaa839"
completed_refs:
  - "https://entire.com/gh/bajor/-/trails/89/changes/unpolar-inference/11"
  - "https://entire.com/gh/bajor/-/trails/91/changes/unpolar-performance/7"
---
# 066g. Performance report skill for the inference repository

**[user requirement, 2026-12-03 UTC]** A `perf-report` skill records the performance of each push as a report in `github.com/bajor/unpolar-performance`, under `reports/<repo>/` (<https://bajor.github.io/unpolar-performance/raporty.html> lists them): the path it took, its regressions and improvements
in time, memory and CPU use, and every value the performance skills
recorded, each cited by its record path and never measured again (PERF-12).
Each report also tells the story behind the numbers: what each commit of the
push changed and why, and why each regression and improvement happened,
with excerpts of code where they show it.
No other value from this repository enters a report.

**[design choice]** Cards P03c, 066g and (deferred to R2+ per ADR-0055) 066h give the product, inference
and R2+ training repositories this skill right after each is created; in R1
`github.com/bajor/unpolar-sites` publishes plugins separately (`036a`–`036g`) and
writes no performance record ([task P01a](P01a-performance-reports-for-every-repository.md),
[ADR-0068](../../adr/0068-sites-repository-in-r1-and-github-releases.md)).
The repository is created in task 066c. Its inline behavioral scenarios
(`066g-bdd`) run directly inside this card's PR.

## Read first

- [Agent protocol](../agent-protocol.md)
- [PERF-12](../../20-enforcement.md#203-gate-catalog)
- [Task P01a](P01a-performance-reports-for-every-repository.md): its terms, the chains, metrics rows, report format and helpers
- [Application-specific
  skills](../../21-skills.md#215-application-specific-skills-monorepo-only)
- Where the reports land: <https://github.com/bajor/unpolar-performance/tree/main/reports>, listed at <https://bajor.github.io/unpolar-performance/raporty.html>

## Dependencies

- 066c: the repository, its pipeline, hooks and locked generic skills.
- P01a: the chains in `unpolar-performance`, `reports/metrics/<repo>.csv`, its `scripts/check_reports.py --covers <repo> <sha>` and the helpers in its `scripts/`.

## Deliver

1. Write `.agents/skills/perf-report/SKILL.md` for this repository. Its launch clones `github.com/bajor/unpolar-performance` once and stops when that checkout has changes it did not make; it records, runs the check, commits there, and pushes that commit only after this repository's push succeeds, so a report never names a commit the remote lacks. It records only what P01a's report format allows: this repository's pushes as their own chain under `reports/<repo>/`, through the helpers of `unpolar-performance` with
   `--repo unpolar-inference`. Its reports name every commit of the range
   under `## Changes` and explain each regression and improvement in a
   write-up, as P01a's format asks; no token usage, gate result or review
   finding enters a report. Take Why from each `docs/measurements/history/`
   entry's recorded `cause` (written by task 078a / `PERF-11` for any change
   past the noise threshold), tagging any additional diff reading
   **[interpretation]**. The skill carries no copy of the helpers.
2. Its doctor checks this repository's origin, the `unpolar-performance` checkout and its push access, and prints the next range for
   `unpolar-inference`.
3. Performance: its records are the ones P01a's check maps to
   `unpolar-inference`. Record every value of every entry the range added
   to `docs/measurements/history/` ([task
   069a](069a-inference-metrics-history.md)): the fixture readouts
   `decisions check` reports, which section 29.7 counts as numerical
   validity, and the `bench/` results, each with its threshold. The
   envelope values of `contract/profiles.yaml` are settings, not results:
   Path names each budget-cited record the range added instead
   (BUDGET-03, task P01a). The skill runs on its manual/weekly advisory cadence
   (`PERF-12`, ADR-0064 decision 16; never blocking local `pre-push`), reading
   the `docs/measurements/history/` entries written by `metrics-history`
   (`069a`). Until `069a` writes the history, the report has one row,
   `no record: no metrics history yet`.
4. Add `make check-perf-reports`, which runs `unpolar-performance`'s
   `scripts/check_reports.py --covers unpolar-inference <HEAD> --source .`, as
   a manual/weekly advisory target (`PERF-12` per
   [ADR-0064](../../adr/0064-architecture-review-hardening.md) decision 16; not
   a blocking local `pre-push` hook and not in GitHub Actions PR builds).

## Verification and evidence

On a disposable branch, run `make check-perf-reports` before recording a
commit: it reports the uncovered commit. Record it with the skill, and
`make check-perf-reports` passes. Seed a history entry the report does not cite,
and separately a report with a token-cost section: `make check-perf-reports`
fails naming each. Record a three-commit synthetic fixture range (using a
fixture `docs/measurements/history/` entry before task `078` populates real
`bench/` runs) in which one commit slows a `bench/` result past its threshold:
`## Changes` names all three commits, and the regression write-up names that
commit, shows its hunk, takes Why from the record's `cause` and gives the
commands that reproduce it.

## Stop conditions

No value a command cannot reproduce and no estimate: a value that cannot be
measured is `blocked` with its reason. No performance measurement in this
skill. No value other than performance: no commit counts, code size, gate
results, review findings or agent cost. No copy of `unpolar-performance`'s helpers in this repository. Published reports are never rewritten.

## Acceptance

- A fresh session in this repository discovers `perf-report`.
- The repository's first report covers its history from `root` and has its
  metrics rows.
- Every value of the range's history entries is a metrics row, and the report holds no section outside P01a's format.
- `## Changes` names every commit of the range, and every regression and
  improvement has a write-up with its commit, cause and the commands that
  reproduce it.
- `make check-perf-reports` fails for an unrecorded pushed commit and passes
  after the skill records it.
