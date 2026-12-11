---
id: "079-bdd"
trail: I
repository: github.com/bajor/unpolar
depends_on: []
verifies: "079"
status: Merged
merged_into: "079"
---
# 079-bdd. Behavioral spec for 079: Inference performance and the scroll session

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `079` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `079`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that
[079](079-inference-performance-qualification.md) leaves repeatable physical
evidence for the shipped inference path on `floor-mobile` + `floor-mac`,
including platform-appropriate sustained energy checks (`2,100 s` on `floor-mac`,
`300 s` saturated-duty + `Power Profiler` / `powerlog` on `floor-ipad`, `33.8`), activated `PERF-10`
device enforcement, and measured budgets with zero waived gates, under the
[inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 079](079-inference-performance-qualification.md) and the sources its
  Read first lists

## Behavior checks

Every behavioral check carries `@task-079` and `@REQ-EFFICIENCY`; B1 also carries
`@REQ-RUNTIME-PROMPTS`.

- **B1.** Given the product's handler with the pinned engine on `floor-mobile`
  and `floor-mac` (ADR-0065), when PERF-01 runs with 1 and 3 questions on
  `floor-mobile` and 1, 3 and 9 questions on `floor-mac` (ADR-0066) at both
  typical (~60–80-token) questions and the longest allowed 5-answer Polish
  question/answers with states at the storage window (`1,200` chars) and at the
  median length, then every `PERF-01` memory/completion case passes under
  section 29.8's repetition rules and the 3×313-token worst-case headroom or
  overrun is recorded (`@device`).
- **B2.** Given a separate `300 s` scroll session on X and Instagram on
  `floor-mobile` and `floor-mac`, plus the platform-appropriate sustained energy
  run (`2,100 s` / 35 min battery-drain on `floor-mac`; `300 s` saturated-duty
  + `Power Profiler` / `powerlog` on `floor-ipad`, [section 33.8](../../33-r1-experiments.md#338-energy-of-a-sustained-inference-session)),
  on battery against the paused extension, with stale replies, cancellation,
  tab hide and reopen, lock and unlock and memory pressure, when PERF-02 and
  section 33.8 run, then each site's record holds thermal state, handler
  restarts, battery/energy delta, coverage and item latency, and evidence for
  only one site leaves R1 qualification incomplete (`@device`).
- **B3.** Given `item_latency_p95_max_ms`, the owner's 5,000 ms
  ([ADR-0057](../../adr/0057-five-seconds-per-post.md)), when PERF-10 runs on
  `floor-mobile` and `floor-mac`, then the newest record of each device holds
  the required question-count rows (`1, 3` mobile; `1, 3, 9` Mac, ADR-0066)
  for the measured commit, and the maximum-question row (`3` mobile, `9` Mac)
  for the scroll sessions and typical (~60–80-token) load stays within
  5,000 ms (while synthetic 3×313-token PL worst-case runs are recorded
  diagnostically, `@device`).
- **B4.** Given a run whose energy figure from the human Power Profiler
  review is missing or inconclusive, when the run ends, then the result is
  blocked, not passed, and no energy figure comes from host timing
  (`@device`).
- **B5.** Given the `decision_runtime` entries the task completed, when
  BUDGET-03 runs, then each value cites an existing measurement record,
  `item_latency_p95_max_ms` cites ADR-0057, and any R1-applicable numeric
  per-device budget or `max_regression_pct` still null (outside
  `floor-mobile.session_energy_delta_pct`, which uses
  `powerlog_human_signoff_required: true`, and R2-deferred
  `redaction_p95_ms_per_item`) blocks `make check-r1-performance` in release mode.

## Architecture checks

- **A1.** Given a change to `perf/budgets.yaml`, when the protected-path
  policy runs on it, then the build waits for a maintainer
  ([section 20.4](../../20-enforcement.md#204-protected-paths)).
- **A2.** Given the inference cases, when PERF-09 runs on the same candidate,
  then non-inference launch/idle workloads remain reported separately alongside
  the inference rows (collection comparisons in task 059 remain deferred to R2
  Free opt-in collection per ADR-0055 and ADR-0071).

## Seeded deviations

On disposable branches:

- Add a fixed delay to each decision: B1 fails on `floor-mobile` (ADR-0065).
- Count a run with inconclusive energy capture as passed: B4 fails.
- Write a `decision_runtime` value other than `item_latency_p95_max_ms`
  without a measurement citation: B5 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1, A2 and the deviations above. The energy figure comes from the human
Power Profiler review that
[section 29.7](../../29-device-performance.md#297-metrics-and-benchmarks)
makes the release method, and the handoff records it once.
