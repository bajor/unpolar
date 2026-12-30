---
id: "079"
trail: I
repository: github.com/bajor/unpolar
depends_on: ["076", "050b", "026a", "073a"]
owner_gate: true
status: Planned
---
# 079. Qualify inference performance and the scroll session

**[design choice]** Performance is a correctness property, so the shipped inference path is measured as the user browses, not as a benchmark in isolation.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Release scope](../../25-roadmap.md#254-releases-after-bootstrap) and [ADR-0034](../../adr/0034-inference-ships-in-r1.md)
- [Metrics and benchmarks](../../29-device-performance.md#297-metrics-and-benchmarks)
- [PERF gates](../../20-enforcement.md#203-gate-catalog)
- [ADR-0065](../../adr/0065-single-mobile-floor-device.md) and [ADR-0066](../../adr/0066-three-ios-nine-macos-questions.md)

## Deliver

1. Verify the owner's `item_latency_p95_max_ms`, 5,000 ms per item at p95
   in step 2's scroll session after its first three minutes at R1 defaults
   (`timeout = 5 s`, `lateDecisionAction = keepVisibleCacheOnly`,
   `window = 10`, `lookahead = 3`, `maxVisible = 16`, `capPerMinute = 60`,
   `cache = 2,000`; [ADR-0057](../../adr/0057-five-seconds-per-post.md),
   [ADR-0097](../../adr/0097-r1-advanced-inference-settings-and-local-tuning-stats.md)),
   on every required device (
   [ADR-0072](../../adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md):
   all memory reported in binary **MiB** against `124 MiB` iOS `.appex` cap,
   `078p`'s mandatory admitted >= 8 GB mobile floor `< 115 MiB` / `ru_majflt` real-load gate,
   and `730 MiB` macOS persistent XPC service cap `072m`; a page asks up to three questions
   on iPhone and iPad and up to nine on the Mac, [ADR-0066](../../adr/0066-three-ios-nine-macos-questions.md)):
   run PERF-01 (`make perf-engine`) and PERF-10 in this product's handler with
   the pinned engine on the required devices (`make perf-engine ...` generating
   `build/perf/<device>/annotation.md` per `nightly.example.yml`), with 1 and 3 questions on `floor-mobile` and 1, 3 and 9 questions on `floor-mac`, at both typical (~60–80-token) configurations (where `PERF-10` enforces `<= 5,000 ms` p95) and longest allowed question/5-answer (~313-token Polish) configurations with states at the storage window (`1,200` chars) and at the median length (recording headroom or overrun diagnostically from card 078 on the 3×313-token worst case), exporting `.appex` telemetry via `.xcresult` or `Documents/export/` + `devicectl ... --domain-type appDataContainer`.
2. Run PERF-02's scroll session (`make perf-scroll`) for 300 s on battery against the paused
   extension, separately on `fixture_pages.x` and `fixture_pages.instagram` in
   `perf/budgets.yaml` on every required device (plus a
   platform-appropriate energy run via `make perf-sustained MODE=saturated|energy`
   per [section 29.7](../../29-device-performance.md#297-metrics-and-benchmarks)
   and [section 33.8](../../33-r1-experiments.md#338-energy-of-a-sustained-inference-session):
   `2,100 s` / 35 min unprivileged `IOPSCopyPowerSourcesInfo` 1% wrapped in
   `caffeinate -dimsu` + human `Power Profiler` review on `floor-mac` with zero
   `powermetrics`/`sudo`; `300 s` `MODE=saturated` + human `Power Profiler` /
   `powerlog` sign-off on `floor-ipad`, verifying continuous on-device completion
   timestamps in the log rather than trusting the `devicectl` Wi-Fi tunnel exit
   code alone),
   including stale replies, cancellation, tab hide and reopen, lock and
   unlock, and memory pressure. Activate real physical-history enforcement for
   `PERF-10` (`make check-filter-latency`) on `main`, nightly, release,
   `perf/*`, and `bump/*` branches using `017b`'s self-hosted `device-lab`
   runners. Report step 1's latency and the scroll-session / sustained energy
   results per site; evidence from X alone does not qualify Instagram.
3. Record energy, thermal state, handler restarts, coverage and item latency,
   verify or refine the `[design choice]` initial synthetic-fixture bounds
   (`engine_benchmark`, `scroll_session`, `classification_cap_per_minute`,
   `native_batch.max_bytes`) against the physical fixture runs (leaving optional
   live-feed calibration `33.6` as owner/post-R1 `O13` refinement), and replace all
   remaining R1-applicable numeric `null` budgets and `max_regression_pct` values
   in `perf/budgets.yaml` (keeping `floor-mobile.session_energy_delta_pct`
   governed by `powerlog_human_signoff_required: true`, not numeric `null`, and
   excluding `redaction_p95_ms_per_item`, which no release uses because
   on-device redaction of captures is withdrawn by
   [ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)) under protected review.
4. Implement `make perf-summary` (`TIER=nightly`, aggregating `build/perf/**/*`
   artifacts into `build/perf/summary.md` per `nightly.example.yml`) and
   extend `.agents/skills/device-perf/SKILL.md` (created in `026a`) with
   `PERF-01` and `PERF-02` physical-session instructions.

## Verification and evidence

The repetition and failure rules of section 29.8 apply; a seeded slowdown must
fail PERF-01 on `floor-mobile` and `floor-mac` (ADR-0065). (Task 059's
collection comparisons are withdrawn with collection, `ADR-0081`.)

## Stop conditions

Missing hardware, inconclusive energy capture or an exceeded budget blocks the release. A device above 5,000 ms goes back to the owner with its record; do not change the target, the timeout or the window to pass. Do not infer energy from host timing and do not lower a budget to pass.

## Acceptance

The shipped inference path has repeatable physical evidence on every required device, with measured budgets and no waived gate.
