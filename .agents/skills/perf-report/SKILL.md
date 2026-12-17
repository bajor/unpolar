---
name: perf-report
description: Use on an advisory/weekly cadence or after optimization pushes in github.com/bajor/unpolar to record a PERF-12 performance report in github.com/bajor/unpolar-performance using its shared helpers with --repo unpolar. Cites every value of every performance/measurements/ record (failing runs included), lists every commit under Changes, explains regressions and improvements from record cause fields with reproducible commands, records DecisionKit and @unpolar/sites pin moves and budget-cited records in Path, verifies with make check-perf-reports, and pushes to unpolar-performance only after unpolar's push succeeds. Never runs benchmarks and carries no copy of unpolar-performance helpers.
---

# perf-report

Advisory post-push performance reporting skill for `github.com/bajor/unpolar`
(gate `PERF-12`, [ADR-0064](../../../docs/architecture/adr/0064-architecture-review-hardening.md)
decision 16, [task P01a](../../../docs/architecture/r1-delivery/tasks/P01a-performance-reports-for-every-repository.md),
and [task P03c](../../../docs/architecture/r1-delivery/tasks/P03c-product-performance-report-skill.md)).

Reports land in `github.com/bajor/unpolar-performance` under `reports/unpolar/`
and `reports/metrics/unpolar.csv` and are listed at
<https://bajor.github.io/unpolar-performance/raporty.html>. This skill is manual
or weekly advisory: `make check-perf-reports` never runs in `.githooks/pre-push`
or GitHub Actions PR builds.

## Launch

Resolve `PERF_REPO` from `UNPOLAR_PERFORMANCE_REPO` or the single sibling
checkout beside the main repository (using `git rev-parse --git-common-dir` so
linked worktrees never clone a duplicate copy), cloning once if absent:

```sh
if [ -n "${UNPOLAR_PERFORMANCE_REPO:-}" ]; then
  PERF_REPO="$UNPOLAR_PERFORMANCE_REPO"
else
  COMMON_DIR="$(git rev-parse --path-format=absolute --git-common-dir)"
  PERF_REPO="$(dirname "$(dirname "$COMMON_DIR")")/unpolar-performance"
fi
if [ ! -d "$PERF_REPO/.git" ] && [ ! -f "$PERF_REPO/.git" ]; then
  git clone https://github.com/bajor/unpolar-performance.git "$PERF_REPO"
fi
```

Before writing anything, fetch `origin` and stop immediately if `"$PERF_REPO"`
has uncommitted/untracked changes or unpushed local commits this skill did not
make:

```sh
git -C "$PERF_REPO" fetch origin
if [ -n "$(git -C "$PERF_REPO" status --porcelain)" ]; then
  echo "PERF-12: STOP — $PERF_REPO has uncommitted or untracked changes" >&2
  exit 1
fi
if [ "$(git -C "$PERF_REPO" rev-list --count origin/main..HEAD)" -gt 0 ]; then
  echo "PERF-12: STOP — $PERF_REPO has unpushed local commits ahead of origin/main" >&2
  exit 1
fi
```

Execute the exact Drive sequence below using `unpolar-performance`'s own
helpers with `--repo unpolar` (this repository carries no copy of those
helpers). Commit in `"$PERF_REPO"` and push/merge that commit **only after
`unpolar`'s own push to `origin` succeeds**, so a published report never names
a commit the remote lacks.

## Doctor

Run these read-only checks before recording a report:

```sh
if [ -n "${UNPOLAR_PERFORMANCE_REPO:-}" ]; then
  PERF_REPO="$UNPOLAR_PERFORMANCE_REPO"
else
  COMMON_DIR="$(git rev-parse --path-format=absolute --git-common-dir)"
  PERF_REPO="$(dirname "$(dirname "$COMMON_DIR")")/unpolar-performance"
fi
git remote get-url origin
git -C "$PERF_REPO" remote get-url origin
git -C "$PERF_REPO" fetch origin
git -C "$PERF_REPO" status --short --branch
git -C "$PERF_REPO" rev-list --count origin/main..HEAD
git -C "$PERF_REPO" push --dry-run origin main
LAST_END="$(python3 "$PERF_REPO/scripts/check_reports.py" --last-end unpolar)"
TARGET_SHA="$(git rev-parse --verify "${REPORT_COMMIT:-HEAD}^{commit}")"
echo "next range: ${LAST_END}..${TARGET_SHA}"
```

Doctor must verify all four items before proceeding:

1. This repository's `origin` points to `github.com/bajor/unpolar`.
2. `"$PERF_REPO"` exists, its `origin` points to
   `github.com/bajor/unpolar-performance`, its working tree is clean, and it
   has `0` unpushed local commits ahead of `origin/main`.
3. Push access to `github.com/bajor/unpolar-performance` succeeds (`--dry-run`).
4. Prints the exact next range `<last_end>..<TARGET_SHA>` (`root..<TARGET_SHA>`
   for the first report) for `unpolar`.

If any check fails, stop and report the exact failure without editing either
repository.

## Drive

Follow these steps in exact order on every advisory reporting run (never run
benchmarks or re-measure anything — cite only existing files under
`performance/measurements/`):

1. **Run Doctor and fix `TARGET_SHA`:**
   Run the Doctor commands above (`TARGET_SHA="$(git rev-parse --verify "${REPORT_COMMIT:-HEAD}^{commit}")"`).
   Ensure `"$PERF_REPO"` is fast-forwarded to `origin/main` before writing.
2. **Collect range facts (read-only):**
   ```sh
   python3 "$PERF_REPO/scripts/report_facts.py" --repo unpolar --source . --to "$TARGET_SHA"
   ```
   Inspect `range_from`, `range_to`, `author_date_utc`, `commits` (oldest first,
   with subjects, messages, changed paths, and `checkpoint_id`), `pin_moves`
   (`DecisionKit` in `Package.resolved` and `@unpolar/sites` in
   `package.json`/`pnpm-lock.yaml`), `added_records` under
   `performance/measurements/`, and `budget_cited_records` from
   `perf/budgets.yaml`.
3. **Write metrics rows with the shared helper (never by hand):**
   - If `added_records` is non-empty:
     ```sh
     python3 "$PERF_REPO/scripts/report_metrics.py" --repo unpolar --source . --to "$TARGET_SHA"
     ```
     This records **every value of every record** added in the range under
     `performance/measurements/` (`PERF-09` and `PERF-10`, task `P09`),
     **failing runs included** (never a selection and never only the final
     passing record): latency, CPU time, kernel peak footprint, work counts,
     file growth, responsiveness, energy, and thermal values with baseline,
     delta, threshold, and outcome. Unmeasurable values emit `blocked: <reason>`.
   - If `added_records` is empty:
     ```sh
     python3 "$PERF_REPO/scripts/report_metrics.py" --repo unpolar --source . --to "$TARGET_SHA" \
       --no-record-reason "<concise factual reason, e.g. docs-only or tooling range with no device run>"
     ```
     This writes a single `no record: <reason>` row with verdict `none`.
   - Do not execute any benchmark or device run in this skill.
4. **Render SVG charts with the shared helper:**
   ```sh
   python3 "$PERF_REPO/scripts/report_charts.py" --repo unpolar
   ```
   Charts are black-and-white SVGs under `reports/unpolar/charts/`. Never add
   screenshots, PNG/JPG images, or hand-edited charts.
5. **Write `reports/unpolar/<YYYY-MM-DD>-<to7>.md` in `"$PERF_REPO"`:**
   Use the UTC author date of `range_to` (`YYYY-MM-DD`) and its first 7 hex
   characters (`<to7>`). Follow `"$PERF_REPO/reports/README.md"` strictly:
   - Header: H1 title plus **only** these two lines:
     - `- Range: unpolar <from_sha_or_root>..<to_sha>`
     - `- Records: <N> records, <M> rows` (`N` = distinct cited record paths;
       `0` for a `no record` range)
   - Exact six `##` sections in exact order, and **no other section** (never
     add token usage, agent cost, commit counts, code size, gate results, or
     review findings):
     1. `## Path`: `None` or at most 8 tagged bullets in chronological order
        citing commits and row IDs. Name every `DecisionKit` tag move
        (`Package.resolved`) and every `@unpolar/sites` tag move
        (`github.com/bajor/unpolar-sites`) with its pinned range
        (`from_ref -> to_ref`), and name every `budget_cited_records` path added
        in the range (`BUDGET-03`, `perf/budgets.yaml`).
     2. `## Changes`: every commit of the range, oldest first, with its short
        SHA, subject, optional Entire checkpoint ID, what changed and why tagged
        `**[verified]**` with the SHA, and the row IDs of records that measured
        it or `no record measured it`. Consecutive commits with one purpose may
        share a bullet that names every SHA.
     3. `## Regressions`: `None` or one `###` write-up per group of `regression`
        rows. Every `regression` row MUST appear on `- Rows:` of **exactly one**
        write-up, and `- Rows:` MUST list only `regression` rows.
     4. `## Improvements`: `None` or one `###` write-up per group of
        `improvement` rows, following the same rules.
     5. `## Failed and blocked`: `None` or every `fail` / `blocked` record and
        row (failing runs before a fix included, naming the fixing commit if in
        the range).
     6. `## Charts`: `None` or Markdown image links `![label](charts/<file>.svg)`
        for the helper-drawn SVG charts added or redrawn.
   - Each `###` write-up under `## Regressions` or `## Improvements` starts with
     exact four lines:
     - `- Rows:` row IDs explained by this write-up.
     - `- Commits:` attributed commit(s) tagged `**[verified]**` (when a cited
       record's `cause` proves it or it is the sole non-evidence commit in the
       span) or `**[interpretation]**`, or `unknown` with the baseline-measured
       and measured commits; for a pin move, name the commit and both pinned
       versions.
     - `- Why:` taken from the cited record's `cause` (`**[verified]**`), or
       `**[interpretation]**` from the diff, or `unknown` with what was tried.
     - `- Reproduce:` inline commands (never a fenced block) that check out the
       baseline-measured commit, the measured commit, and each attributed commit
       (with its parent) and run each cited value's `command`.
   - Optional excerpts: fenced code block of at most 20 contiguous lines copied
     unchanged from its source named on the line immediately above it
     (`Source: git show <sha> -- <path>`, `Source: <path> at <sha>`,
     `Source: record <record_path>`, or `Source: profile <profile_path>` from a
     cited record's `cause`), with a language info string (never `text`) and
     zero identifiers (no email, `/Users/` or `/home/` path, UUID, or device
     identifier).
6. **Validate against this checkout and rebuild the site:**
   ```sh
   make check-perf-reports PERF_REPO="$PERF_REPO" REPORT_COMMIT="$TARGET_SHA"
   make -C "$PERF_REPO" build && make -C "$PERF_REPO" check
   ```
   Both commands must exit `0` with zero errors.
7. **Commit and push in `unpolar-performance` only after `unpolar` is pushed:**
   Verify `git fetch origin && git branch -r --contains "$TARGET_SHA" | grep -q 'origin/'`,
   then commit the new report, updated `reports/metrics/unpolar.csv`, charts,
   and rebuilt `site/` in `"$PERF_REPO"` and publish/merge to
   `github.com/bajor/unpolar-performance` `main`.

## Evidence

- Published report: `reports/unpolar/<YYYY-MM-DD>-<to7>.md` in
  `github.com/bajor/unpolar-performance`.
- Metrics rows: `reports/metrics/unpolar.csv` (19 fixed columns written only by
  `scripts/report_metrics.py`).
- Charts: `reports/unpolar/charts/*.svg` (written only by
  `scripts/report_charts.py`).
- Rebuilt index: `site/raporty.html` linking the report and its charts.
- Passing outputs from `make check-perf-reports` (`PERF-12`) and
  `make -C "$PERF_REPO" check`.

## Cleanup

Leave `github.com/bajor/unpolar` completely untouched (this skill writes only
inside `unpolar-performance`). Remove any temporary scratch files outside both
repositories; never rewrite or delete a published report in
`unpolar-performance`.

## Helpers

All helpers live exclusively in `github.com/bajor/unpolar-performance` (never
copied into `unpolar`):

| Command | Purpose |
|---|---|
| `python3 "$PERF_REPO/scripts/check_reports.py" --last-end unpolar` | Print last covered `unpolar` commit SHA or `root` |
| `python3 "$PERF_REPO/scripts/report_facts.py" --repo unpolar --source . --to "$TARGET_SHA"` | Extract commits, checkpoint IDs, pin moves, added records, and budget-cited records |
| `python3 "$PERF_REPO/scripts/report_metrics.py" --repo unpolar --source . --to "$TARGET_SHA"` | Idempotently write fixed-column CSV rows for every value of every added record |
| `python3 "$PERF_REPO/scripts/report_charts.py" --repo unpolar` | Render black-and-white SVG charts from `reports/metrics/unpolar.csv` |
| `make check-perf-reports` | Advisory `PERF-12` check running `scripts/check_reports.py --covers unpolar <TARGET_SHA> --source .` |
| `make -C "$PERF_REPO" build && make -C "$PERF_REPO" check` | Rebuild `raporty.html` and validate all report chains, tests, and site links |

## Stop Conditions

- **Dirty or ahead `unpolar-performance` checkout:** stop immediately if
  `"$PERF_REPO"` has uncommitted/untracked changes or unpushed local commits
  this skill did not make.
- **Unpushed `unpolar` commit:** never push a report to `unpolar-performance`
  before `TARGET_SHA` is pushed to `github.com/bajor/unpolar`.
- **No measurements here:** never run `perf-run`, `xcodebuild`, or any
  benchmark inside `perf-report`; cite only records already in
  `performance/measurements/`.
- **No estimates or non-performance sections:** no value a command cannot
  reproduce (`blocked: <reason>` when unmeasurable), and no commit counts, code
  size, gate results, review findings, or agent/token cost sections or columns.
- **No local helper copies and no report rewrites:** never copy
  `unpolar-performance/scripts/*` into `unpolar`, and never rewrite a published
  report (corrections land as a new report).

## Report

Summarize the run with:

| Item | Value |
|---|---|
| Range | `unpolar <from>..<to>` |
| Records & rows | `<N> records, <M> rows` (`no record` if 0) |
| Pin moves & budget-cited records | `<list or none>` |
| Report path | `reports/unpolar/<YYYY-MM-DD>-<to7>.md` |
| `make check-perf-reports` | `PASS` |
| `unpolar-performance` commit / ref | `<sha / trail-or-pr URL>` |
