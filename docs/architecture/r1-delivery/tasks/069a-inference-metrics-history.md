---
id: "069a"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: ["078p"]
status: Done
completed_at: 2026-12-30
completed_commit: "c9b0f661e072685efc239568d126c6d5e6af7e1d"
completed_ref: "https://entire.com/gh/bajor/-/trails/338/changes/unpolar-inference/45"
---
# 069a. Record inference metrics with time and commit for perf-gated runs

**[user requirement, 2026-11-27 UTC]** The inference repository has a
verification skill that, for perf-gated runs (`main`, `perf/*`, `bump/*`,
nightly, release, and explicit `device-lab` runs per `ADR-0064`), records the
current metrics with the UTC time and the measured commit, so the repository
carries its own metrics history the way the product's
`performance/measurements/` does ([task P09](P09-device-performance-history.md)).
It records runnability and performance numbers only, never model quality
(HIST-01, [section 20](../../20-enforcement.md#203-gate-catalog)). It runs
after tasks 078 and P01a because the envelope, build, `pico-t` derivation, and
bench qualification produce the first real numbers and P01a defines the shared
record fields. Task 078a waits for this card.

## Read first

- [Agent protocol](../agent-protocol.md)
- [HIST-01 and BUDGET-03](../../20-enforcement.md#203-gate-catalog) and
  [the inference repository](../../20-enforcement.md#208-the-inference-repository)
- [Validation protocol](../../29-device-performance.md#298-validation-protocol-and-pass-or-fail)

## Dependencies

- 066c: the repository and its locked generic skills (`create-verification-skill`).
- P01a: `unpolar-performance` record fields (`cause`, source/tree/build fields).
- 067 to 072, 071, and 078: `decisions check` readouts, tokenizer binding,
  envelope with its build digest, `pico-t` derivation metrics, `fetch-model`,
  and qualified perf harnesses which produce the metrics worth recording.

## Deliver

1. Create `docs/measurements/history/` in the repository. One entry per run:
   the UTC time, the full measured commit, tool and OS versions, the host or
   device class without device identifiers, and the current metrics: the
   fixture readout numbers `decisions check` reports (finiteness, trim
   divergence, state-reuse delta), the envelope values of
   `contract/profiles.yaml` with the measurement record each cites
   (BUDGET-03), and the `bench/` results for any measured path the change
   touched.
   **[design choice]** Each value carries the record fields of [task
   P01a](P01a-performance-reports-for-every-repository.md#terms). Its `threshold_pct`
   tells a real change from run-to-run noise: `0` for a value the same
   inputs reproduce exactly, such as a size or a readout; for a timing or
   memory value, the largest difference in percent between the median of
   at least three runs on one commit and any one of them, measured again
   when the host class, OS or tool versions change; or `none` with its
   reason. It is a noise band, not a budget.
2. Follow `create-verification-skill` once to write
   `.agents/skills/metrics-history/SKILL.md`: run the host/device commands that
   produce the metrics, append the entry, and commit `docs/measurements/history/`
   cleanly in `perf/*` / measurement commits or on GitHub Actions `device-lab` runs
   for `main` / nightly / release (task `078a` later adds `docs/measurements/charts/`,
   never failing host-only local `pre-push` on missing physical devices or
   working-tree HEAD mismatch). A metric that cannot be measured on an
   unavailable device in an explicit measurement run is recorded as blocked,
   never invented.
3. Keep `make check` host-safe for local `pre-push` (validate schema and fields of
   any existing `docs/measurements/history/` entries without requiring every local
   commit to hold a fresh entry on `pre-push`), and put commit-freshness `HIST-01`
   checks (fail when the newest entry does not name the measured commit, when a
   measured path changed after it, or when a value lacks its source or threshold;
   evidence-only commits after the measured commit keep the entry valid) into
   `make check-device-perf` alongside `078a`'s `PERF-11` `device-lab` step.

## Verification and evidence

Seed: a push with no entry for the current commit; an entry naming another
commit; a value without a source or a threshold; a measured-path change
after the newest entry. Each fails HIST-01 with the entry and field named.
Two runs on one commit append two entries and both remain valid history.

## Stop conditions

No quality metric and no comparison between models (HIST-01): the history
records whether and how fast models run, never how good they are. Do not
invent a number for an unavailable device; record blocked and stop.

## Acceptance

- `docs/measurements/history/` holds this task's first entry, naming the UTC
  time, the measured commit and each value's source.
- Each seeded fixture fails HIST-01 until a fresh entry is recorded.
- A fresh session discovers `metrics-history`, and the skill names the entry
  path and the command that produces each metric.
