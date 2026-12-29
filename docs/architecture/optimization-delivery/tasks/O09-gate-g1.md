---
id: "O09"
trail: O
repository: github.com/bajor/unpolar-inference
depends_on: ["O07"]
optional_inputs: ["O05", "O08"]  # skippable after 2027-03-01 calendar cutoff (ADR-0085)
status: Planned
week: "T13, 2027-03-01"
---
# O09. Gate G1: patch llama.cpp or write an engine

**Decided by [ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)
[design choice, derived from the user requirement of 2026-12-18 UTC].**
The program's engine is the project's own Rust core of track ENG on
existing ggml kernels, and card ENG-05 removes llama.cpp in R2. This card
records that decision and the numbers the Rust core's work starts from,
instead of choosing a branch.

**Question.** With the profile, the bounds and the first changes measured,
how much item time does the adopted profile spend above the kernels, where
the Rust core can save it without writing a kernel?

## Read first

- [Section 34.6](../../34-inference-optimization.md#346-gate-g1-patch-llamacpp-or-write-an-engine): the decision and the three conditions as inputs
- [ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md) and
  [ENG-05](../../r2-delivery/tasks/ENG-05-replace-llama-cpp-with-the-rust-engine.md)
- The records of O01 to O08

## Deliver

1. Re-profile the **adopted post-O07 state** (including `O05`/`O08` if completed
   before the `2027-03-01` calendar cutoff, matching section 34.6 and ADR-0064)
   and compute the share of item time outside the matrix products and the
   recurrence (condition 1).
2. For each operation group above the kernels (graph build, scheduling,
   thread start and barriers, copies), the predicted M1 gain,
   `Σ share × (1 − 1 / speedup)`, with each speedup's source: a
   measurement, a reference engine or an assumption (condition 3). When
   recorded before `ENG-05`, this feeds `O12` as an optional ranked input
   alongside `ENG-05` `PhaseTimingsUs` profiles (never deadlocking `O12`).
3. The record states ADR-0075's decision and these inputs on the adopted
   profile.

## Acceptance

A record with the decision of ADR-0075, the overhead share and the ranked
predicted gains.
