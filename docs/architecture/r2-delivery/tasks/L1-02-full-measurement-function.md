---
id: "L1-02"
trail: L1
repository: github.com/bajor/unpolar-post-training
depends_on: ["L1-01"]
status: Deferred
release: R4
---
# L1-02. The full measurement function

**Moved to R4, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): the project's open model tuning and the publication of its models ship in R4; this card does not run in R1, R2 or R3.

**[design choice]** The function `measure` will wrap is completed before any
constant exists, so the constants study (L1-04) runs on exactly the code that
later decides releases.

## Read first

- [How to execute R2, R3 and R4 cards](../README.md#how-to-execute)
- [Section 8.9](../../08-ml-architecture.md#89-measurement-against-the-original):
  statistics, retention suite, verdict and constants
- MEAS-01 and LIC-01 in the
  [gate catalog](../../20-enforcement.md#203-gate-catalog)
- The HateCheck row of the
  [register](../../14-licensing-strategy.md#commercial-use-register)
- [Task L0-07](L0-07-answers-and-point-statistics.md)

## Deliver

1. Extend the functions of L0-07 with the rest of 8.9: the retention suite
   (English HateCheck and Polish Multilingual HateCheck, one fixed question
   per language, their digests part of the metrics version); the diagnostics
   (cover shares, Brier score, expected calibration error in 10 bins); the
   paired bootstrap that draws test groups with replacement and suite
   templates within each language; the one-sided 95% lower bound of each
   gated difference; and the verdict, `noWorse` or `unproven` with the
   statistics that failed.
2. MEAS-01's property tests on the pure function with fixture constants and
   a synthetic fixture suite, as the training repository's `AGENTS.md`
   requires.
3. The `measure` command wraps this function and still refuses while a
   constant is unset. `ops/study evaluate` calls the function with the
   study's candidate margins and writes study reports, never measurement
   records.
4. The suites enter this repository's register with their licenses and
   attribution (LIC-01), and only the measurement reads them. The English
   half waits for the owner's confirmation that the register's HateCheck
   row asks for; without it, stop before the suite is used.

## Verification and evidence

Seeded: a constant filled in for the command, a suite case reaching
training, and a bootstrap that splits a test group. Each fails a property or
the command.

## Stop conditions

Never add a flag, file or environment variable that changes a constant, and
never compute a verdict from study margins inside the command.

## Acceptance

- MEAS-01's properties pass with fixture constants.
- `measure` refuses with constants unset, and each seeded case fails.
