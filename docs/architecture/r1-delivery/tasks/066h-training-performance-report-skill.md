---
id: "066h"
trail: I
repository: github.com/bajor/unpolar-post-training
depends_on: ["066b-bdd", "P01a", "BYOM-01"]
status: Deferred
release: R6
---
# 066h. Performance report skill for `unpolar-post-training` (R6)

**Moved to R6 (formerly R3 in ADR-0081; renumbered by ADR-0084 and ADR-0089)** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md), superseding the 2026-12-06 R2 deferral of [ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): the project's open model tuning and the publication of its models ship in R6; this card does not run in R1, R2, R3, R4 or R5.

**[user requirement, 2026-12-03 UTC]** A `perf-report` skill records the performance of each push as a report in `github.com/bajor/unpolar-performance`, under `reports/<repo>/` (<https://bajor.github.io/unpolar-performance/raporty.html> lists them): the path it took, its regressions and improvements
in time, memory and CPU use, and every value the performance skills
recorded, each cited by its record path and never measured again (PERF-12).
Each report also tells the story behind the numbers: what each commit of the
push changed and why, and why each regression and improvement happened,
with excerpts of code where they show it.
From the training repository the values are every training metric its
history holds; no other value from it enters a report.

**[design choice]** Cards P03c, 066g and 066h give the product, inference
and training repositories this skill right after each is created; the
sites repository gets none ([task P01a](P01a-performance-reports-for-every-repository.md)).
The repository is created in task 066b. Only its follow-up card waits for
this one.

## Read first

- [Agent protocol](../agent-protocol.md)
- [PERF-12](../../20-enforcement.md#203-gate-catalog)
- [Task P01a](P01a-performance-reports-for-every-repository.md): its terms, the chains, metrics rows, report format and helpers
- [Application-specific
  skills](../../21-skills.md#215-application-specific-skills-monorepo-only)
- Where the reports land: <https://github.com/bajor/unpolar-performance/tree/main/reports>, listed at <https://bajor.github.io/unpolar-performance/raporty.html>

## Dependencies

- 066b: the repository, its pins, hooks and locked generic skills.
- P01a: the chains in `unpolar-performance`, `reports/metrics/<repo>.csv`, its `scripts/check_reports.py --covers <repo> <sha>` and the helpers in its `scripts/`.

## Deliver

1. Write `.agents/skills/perf-report/SKILL.md` for this repository. Its launch clones `github.com/bajor/unpolar-performance` once and stops when that checkout has changes it did not make; it records, runs the check, commits there, and pushes that commit only after this repository's push succeeds, so a report never names a commit the remote lacks. It records only what P01a's report format allows: this repository's pushes as their own chain under `reports/<repo>/`, through the helpers of `unpolar-performance` with
   `--repo unpolar-post-training` (adding `unpolar-post-training` as the canonical slug in `unpolar-performance/scripts/report_schema.py` alongside any historical `unpolar-training` alias). Its reports name every commit of the range
   under `## Changes` and explain each regression and improvement in a
   write-up, as P01a's format asks; no token usage, gate result or review
   finding enters a report. History entries carry no `cause`, so a Why
   read from the diff is **[interpretation]**. The skill carries no copy of
   the helpers.
2. Its doctor checks this repository's origin, the `unpolar-performance` checkout and its push access, and prints the next range for
   `unpolar-post-training`.
3. Training metrics: its records are the ones P01a's check maps to
   `unpolar-post-training` (once step 1 registers that canonical slug in
   `unpolar-performance/scripts/report_schema.py`). Record every value of every
   entry the range added to
   `docs/measurements/history/` ([task
   066f](066f-training-metrics-history.md)): the wall time and peak memory
   of `derive` and `check`, the sizes of what `package` writes, the MODEL-05
   divergence numbers, and every field a later command adds to the history,
   each with its threshold. The skill runs after `metrics-history` in the
   pre-push skill order, so the entry exists. Until 066f writes the history,
   the report has one row, `no record: no metrics history yet`.
4. When the range moves the inference tag pinned in `model-import.lock.json`,
   the report's Path names the pinned range.
5. Add `make check-perf-reports`, which runs `unpolar-performance`'s `scripts/check_reports.py
   --covers unpolar-post-training <HEAD> --source .`, to this repository's pre-push
   hook, never to its GitHub Actions run, which has no checkout of that repository. Run it
   under the stage-T rules of [section
   20.7](../../20-enforcement.md#207-the-training-repository).

## Verification and evidence

On a disposable branch, push a commit without recording it: the pre-push
hook fails with PERF-12 naming the repository and the commit. Record it with
the skill, and the push passes. Seed a history entry the report does not cite, and separately a report with a token-cost section: `make check-perf-reports` fails naming each. Record a three-commit range in which one
commit raises the peak memory of `derive` past its threshold: `## Changes`
names all three commits, and the regression write-up names that commit,
shows its hunk, tags Why **[interpretation]** and gives the commands that
reproduce it.

## Stop conditions

No value a command cannot reproduce and no estimate: a value that cannot be
measured is `blocked` with its reason. No performance measurement in this
skill. No value other than performance and training metrics: no commit
counts, code size, gate results, review findings or agent cost. No value
from a user's data or a user's model: the history holds synthetic fixtures
only (HIST-01), a trained model's measured quality is not a training metric
here (task P01a), and the site is public. No copy of `unpolar-performance`'s helpers in this repository. Published reports are never rewritten.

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
