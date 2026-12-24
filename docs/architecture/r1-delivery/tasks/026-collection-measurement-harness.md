---
id: "026"
trail: C
repository: github.com/bajor/unpolar
depends_on: ["025-bdd", "COL-01"]
status: Withdrawn
release: R2
---
# 026. Add the collection measurement harness

**Withdrawn, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): unpolar has no Premium and collects no data in any release, so this card does not run. The following material records the earlier design.

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R2, which ships after R1 and before the owner's talk in June 2027 ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and does not run in R1.

**[design choice]** Measure collection independently of inference infrastructure.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Collection prerequisites](../../25-roadmap.md#253-phase-0-feasibility-measurement)
- [Metrics](../../29-device-performance.md#297-metrics-and-benchmarks)
- [Measurement protocol](../../29-device-performance.md#298-validation-protocol-and-pass-or-fail)
- [Qualified lab readiness](017a-device-lab-readiness.md)

## Deliver

1. Add narrowly scoped host/device harness entry points for synthetic collection
   operations and Safari fixture workloads. Reuse maintained Apple tooling.
   Extend task 018's measurements, task P09's history and the PERF-09 command,
   not a second runner. Preserve pre-publication comparisons while adding collection cases.
2. Record source, OS/tool versions, workload/profile identity, timing, kernel peak
   and process lifetime. Isolate runs and device concurrency correctly.
3. Support collection redaction/tokenizer/storage cases as those implementations
   arrive, plus extension-paused browsing comparisons. Do not add model benchmarks.

## Verification and evidence

Run a nonempty synthetic canary through the real harness. Prove a failed/terminated
case, missing device row and mismatched source identity cannot be a pass. Sampled
memory peaks are diagnostics, not substitutes for the required kernel reading.

## Stop conditions

Missing measurement capabilities or authorized kernel-log access must be reported.
Do not broaden privileges, invent budget values or claim simulator energy evidence.

## Acceptance

Collection experiments can be repeated and attributed to exact inputs/processes,
without loading models, training code or private user content.
