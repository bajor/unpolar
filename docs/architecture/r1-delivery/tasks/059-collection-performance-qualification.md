---
id: "059"
trail: H
repository: github.com/bajor/unpolar
depends_on: ["058-bdd", "COL-01"]
status: Withdrawn
release: R2
---
# 059. Qualify complete collection performance

**Withdrawn, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): unpolar has no Premium and collects no data in any release, so this card does not run. The following material records the earlier design.

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R2, which ships after R1 and before the owner's talk in June 2027 ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and does not run in R1.

**[design choice]** Measure the complete shipped collection path, not an inference proxy.

## Read first

- [Agent protocol](../agent-protocol.md)
- [R1 gate scope](../../20-enforcement.md#203-gate-catalog)
- [Metrics and protocol](../../29-device-performance.md#297-metrics-and-benchmarks)
- [Measurement harness](026-collection-measurement-harness.md)

## Deliver

1. Run realistic synthetic X scroll and capture workloads, including cold
   handler starts, repeated transitions and long retained histories, on each floor device.
2. Measure collection latency, tokenizer/redactor/storage allocations, actual kernel
   peak, bounded page work, Safari responsiveness and sustained battery/thermal cost.
3. Complete and cite applicable R1 budgets/ledger entries under protected review.
   Keep the inference cases of task 079 separate: this task qualifies collection,
   and neither set of evidence stands in for the other.
4. Audit PERF-09 evidence and task P09's qualified `perf-check` skill against the
   complete shipped workload inventory, including retained-history, lifecycle and indirect
   regressions. Preserve the earlier per-change comparisons; this release task
   is not the first time performance is checked.
   Qualify task 020a's declared release-compatible fixture workloads against the
   unchanged release configuration before sealed-candidate evidence is accepted.

## Verification and evidence

Use the required fresh-process repetitions and matched workload/source identities;
record charging/thermal conditions. A seeded slowdown/work-count excess must fail
the maintained check. Demonstrate extension-paused versus active browsing comparisons
and distinguish physical evidence from host regression measurements.

## Stop conditions

Missing hardware, inconclusive energy capture, unmeasured active limits or an
exceeded budget blocks release. Do not raise limits or expire user history to pass.

## Acceptance

The full R1 path has repeatable physical performance evidence and measured active
limits, with no model experiment or automatic data-loss workaround required.
