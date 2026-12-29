---
id: "L0-07"
trail: L0
repository: github.com/bajor/unpolar-post-training
depends_on: ["L0-06"]
status: Deferred
release: R6
---
# L0-07. Answers and point statistics

**Moved to R6, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): the project's open model tuning and the publication of its models ship in R6; this card does not run in R1, R2, R3, R4 or R5.

**[design choice]** The first evaluation is the smallest one that shows
whether training helped: both tuples answer the same test items, and two
statistics are computed as point values. The bootstrap, the verdict and the
retention suite come in L1-02, on the same functions.

## Read first

- [How to execute R2–R8 cards](../README.md#how-to-execute)
- [Section 8.9](../../08-ml-architecture.md#89-measurement-against-the-original),
  its statistics table and the paragraph on serving both tuples
- MEAS-01 in the [gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. In the framework's measurement module, the answering adapter: serve one
   tuple, the GGUF with its calibration file, through `unpolar-inference`'s
   pinned `decisions` CLI (`macos-decision` on macOS for release `measure` per
   `RUN-01`; `R4-02` `linux-decision` / `ENG-R6-01` `linux-cuda` CLI on Linux
   pods/CI; zero `basal-serve` dependency per
   [ADR-0090](../../adr/0090-decouple-from-basal-from-r2-onward.md)), ask it
   every test decision and keep each item's hide probability, which is what a
   device compares with the threshold.
2. Pure functions for separation, the area under the ROC curve with ties
   counting half, and for the decision at the filter's settings, the
   balanced accuracy at its threshold; per filter, and averaged over filters
   weighted by their test items. They read no constant, and `measure` will
   wrap them.
3. `ops/study evaluate`, the one evaluation RUN-01 lets a pod run: it calls
   the adapter and the functions above and computes nothing itself, and it
   refuses inputs that are not study inputs. It writes a study run report:
   both tuples' values and the difference, marked as a study run and not a
   measurement record, holding numbers and digests only. `package` refuses
   it. Add RUN-01's evaluation cases.
4. Property tests with Hypothesis: swapping the positive and negative labels
   turns separation `s` into `1 - s`; equal answers give a difference of zero; ties
   count half.

## Verification and evidence

A fixture run that writes the report. Seeded: a report offered to `package`
as a record, and a statistic that drops a tie. Both fail.

## Stop conditions

The `measure` command still refuses to run while a constant is unset. This
card adds no constant, margin or verdict.

## Acceptance

- The fixture run writes the study report.
- The properties pass, and `package` refuses the report.
