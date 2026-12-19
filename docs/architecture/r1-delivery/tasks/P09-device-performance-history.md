---
id: "P09"
trail: P
repository: github.com/bajor/unpolar
depends_on: ["018", "017a"]
status: Done
completed_at: 2026-12-17
completed_commit: a4d8a63bbbdfb7b405eb1c5faadde5d4f71b91ba
completed_ref: https://entire.com/gh/bajor/-/trails/66/changes/unpolar/15
---
# P09. Record device performance history for perf-gated runs

**[user requirement, 2026-11-18; amended 2026-12-09 by ADR-0064, 2026-12-10 by ADR-0065, and 2026-12-17 by [ADR-0073](../../adr/0073-r1-informational-perf-regressions-and-ipad-only-perf-check.md)]**
A root `perf-check` skill records benchmarks on the required physical mobile
floor device (`floor-mobile`, `iPad Air M3` / `iPad15,3`; `floor-mac` is
optional in R1 per ADR-0073), stores per-device baselines and informational
regression deltas in `performance/measurements/`, ties each result to the
tested commit, and runs on `main`, nightly, release and explicit perf/engine
branches (never blocking local `pre-push`, docs-only commits, or merges on R1
slowdown deltas — merge-blocking slowdown enforcement moves to R2 card
[PERF-R2-01](../../r2-delivery/tasks/PERF-R2-01-blocking-regression-gate.md)).

## Read first

- [Agent protocol](../agent-protocol.md)
- [R1 pre-publication check](../../29-device-performance.md#2981-r1-pre-publication-regression-check)
- [Validation protocol](../../29-device-performance.md#298-validation-protocol-and-pass-or-fail)
- [Required devices](../../29-device-performance.md#295-device-coverage)
- [Local skills](../../21-skills.md#215-application-specific-skills-monorepo-only)

## Dependencies

- 018: the first runnable apps and `make check-r1-performance`. 017a: devices,
  executor and per-device locks.
- P01a: `unpolar-performance` record fields (`cause`, source/tree/build fields).
- P03 and P03a: vendored `create-verification-skill` and `verification_skills`
  (`SKL-02`). This task absorbs task 026b.

## Deliver

1. Create `performance/` (`performance/measurements/` and
   `performance/profiles/`) and register it as a single `docs` evidence module
   (`id: performance`, `path: performance`, `kind: docs` matching
   `modules.example.yaml`). One record per run: device class, OS and tool versions, workload
   case, raw samples, statistics, budget and outcome, the baseline record it
   was compared with, and the tested code: full commit, tree hash excluding
   evidence directories, and build digest. Each value carries the record
   fields of [task P01a](P01a-performance-reports-for-every-repository.md#terms). Capture
   and record the first physical baseline here on `floor-mobile` (`iPad Air M3`,
   `iPad15,3`; `floor-mac` is optional in R1 per ADR-0073) using `018`'s
   runnable apps and `017a`'s approved device route
   (exporting `.appex` telemetry via `.xcresult` attachments or containing-app
   `Documents/export/` + `devicectl ... --domain-type appDataContainer`).
   Keep device identifiers out.
   **[design choice, 2026-12-03 UTC]** Keep the record of a failing run
   too, and never delete or rewrite a record: a failure stays on record, as
   [section
   29.8](../../29-device-performance.md#298-validation-protocol-and-pass-or-fail)
   lets no diagnostic confirmation erase it.
2. Baseline per device: the latest accepted `main` record with the same device,
   OS, tools and workload. A changed OS or tool records a new baseline
   explicitly, never a comparison. Compute each metric's delta with the noise
   handling of section 29.8 and compare it with `max_regression_pct`.
3. Rule **[amended 2026-12-09 by ADR-0064, 2026-12-10 by ADR-0065, and 2026-12-17 by ADR-0073]**:
   physical runs on `floor-mobile` (`iPad Air M3`, `iPad15,3`; `floor-mac`
   optional in R1) of delivered workloads execute on `main`, nightly, release
   and explicit perf/engine branches — never blocking local `pre-push`,
   docs-only / non-app-closure commits, or merges on R1 slowdown deltas
   (informational reporting in R1; blocking enforcement moves to R2
   `PERF-R2-01`). Preserve section 29.8.1's `docs-only` and
   `pre-app` not-applicable outcomes (use `tools/repo affected` if task `009`
   is already merged, otherwise `docs/` path filtering until `009` and `026a`
   complete the wiring).
4. Extend `make check-r1-performance` with two explicit modes per
   [section 20.3](../../20-enforcement.md#203-gate-catalog): in **live CI mode**
   (`device-lab` on `main`, `bump/*`, nightly, release), evaluate fresh
   `build/perf/<device>/` outputs against the newest accepted baseline in
   `performance/measurements/` (without requiring a committed measurement file
   inside the same commit, avoiding `main`/`bump/*` deadlocks); in
   **`--check-committed-history` mode** (manual `perf/*` / `perf-check`), fail
   on a missing committed `floor-mobile` record, a record for other code, or a
   missing baseline — while reporting slowdown deltas past `max_regression_pct`
   informationally without blocking merges in R1 (ADR-0073; blocking deferred
   to R2 `PERF-R2-01`). It judges, per device and workload,
   the newest record for the pushed code; earlier records are history. It also
   fails a change that deletes or rewrites a record under `performance/measurements/`, compared with the
   merge base; a record the change adds that lacks a record field of task
   P01a or has a value past its threshold, either way, but no `cause`; and
   a change that deletes or rewrites a profile file, or adds one holding an
   identifier as task P01a defines it. Evidence-only commits after the
   tested commit keep the record valid.
5. Create the root `perf-check` skill with `create-verification-skill`: run the
   benchmarks, write records, compare, run section 29.8.1's bounded indirect-risk
   exploration and report. Drop the full-V1 model prerequisites and the option
   to defer devices to CI. It never reports pass for a missing measurement.
   Add its path to `verification_skills` (SKL-02, task P03a).
   **[design choice, 2026-12-03 UTC]** For a value past its threshold,
   either way, it investigates as section 29.8.1 step 4 asks and writes the
   record's `cause` ([task P01a](P01a-performance-reports-for-every-repository.md#terms)).
   From any profile it read it saves the heaviest call paths as a text
   file in `performance/profiles/`, named after the record and kept inside
   the single `performance` `docs` evidence module (`path: performance`): one line per path
   with its weight, symbols and binary names, without addresses, file
   paths, UUIDs or the run and device details of the export. Profile files
   are not records. The journey takes the Why of each regression and
   improvement from `cause` and shows excerpts of that text.

## Verification and evidence

On the required physical mobile floor device (`floor-mobile`, `iPad Air M3` /
`iPad15,3`, ADR-0073): run one commit twice; seed a launch slowdown, verify the
regression delta is detected and reported informationally (without blocking
merge once `cause` is recorded) and check that its record's `cause` names the
seeding commit; delete `floor-mobile`'s record; change code after recording;
add an evidence-only commit; make a docs-only change (verifying
`not-applicable` without device runs). Qualify the skill in fresh sessions,
including an unavailable `floor-mobile` device.

## Stop conditions

Do not widen tolerances, reuse a baseline across OS or tool versions, replace a
baseline with the candidate or substitute a simulator or iPhone. A missing
`floor-mobile` (`iPad Air M3`) device blocks `main`/nightly/release/perf runs.

## Acceptance

- `performance/measurements/` holds this task's records for `floor-mobile`
  (`iPad Air M3`, ADR-0073), each naming its code and its delta against the
  device baseline (`floor-mac` is optional in R1).
- The check detects and reports the seeded slowdown informationally (exiting
  `0` once `cause` is recorded, per ADR-0073, while R2 `PERF-R2-01` enables
  blocking on slowdowns), fails on the deleted `floor-mobile` record, the code
  change, an added record without `command` or with a past-threshold value but
  no `cause`, and a profile file holding a file path, and passes after the
  evidence-only commit.
- The seeded slowdown's record names the seeding commit in `cause`, with how
  the skill showed it.
- A docs-only change reports `not-applicable` and requires no device runs
  (ADR-0064).
- In fresh sessions `perf-check` reports blocked when `floor-mobile` is
  unavailable on a perf-gated run.
