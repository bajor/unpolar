---
id: "029"
trail: D
repository: github.com/bajor/unpolar
depends_on: ["028-bdd", "COL-01"]
status: Withdrawn
release: R2
---
# 029. Measure and pin the capture profile

**Withdrawn, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): unpolar has no Premium and collects no data in any release, so this card does not run. The following material records the earlier design.

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R2, which ships after R1 and before the owner's talk in June 2027 ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and does not run in R1.

**[design choice]** Replace R1 collection placeholders with cited measurements.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Profile definition](../../09-data-architecture.md#capture-window)
- [Budgets](../../29-device-performance.md#293-budgets-and-hard-caps)
- [Validation protocol](../../29-device-performance.md#298-validation-protocol-and-pass-or-fail)

## Deliver

1. Measure the actual redactor and standalone tokenizer using the qualified harness
   and representative bounded synthetic text on each floor device.
2. Set the versioned capture profile's tokenizer digest, storage token/byte limits
   and required collection budgets, each with its measurement citation, inside
   the bounds and counting rule card 026c records.
3. Add real capture-tokenizer, detector and buffer ledger entries; do not reuse
   inference totals as proof of collection memory. Keep inference budgets separate.
4. Make BUDGET-04/release validation reject missing, inconsistent or unmeasured
   applicable profile values; fixture budgets cannot qualify an app release.

## Verification and evidence

Record the required repeated fresh-process results and exact input/tool identities.
Seed a missing citation, changed tokenizer digest and boundary excess; verify the
maintained check fails. Submit protected profile changes for the human gate.

## Stop conditions

Missing device rows, an unmet existing limit or inconclusive measurement remains
a blocker. Do not invent numbers, raise budgets or perform inference experiments.

## Acceptance

R1's capture profile and allocations are measured, reproducible, protected and
usable without any model-budget decision.
