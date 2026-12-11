---
id: "O09"
trail: O
repository: github.com/bajor/unpolar-inference
depends_on: ["O05", "O07", "O08"]
status: Planned
week: "T13, 2027-03-01"
---
# O09. Gate G1: patch llama.cpp or write an engine

**Question.** With the profile, the bounds and the first patches measured,
does the rest of the program patch llama.cpp (branch A) or build an engine of
the project's own for `pico-t` (branch B)?

## Read first

- [Section 34.6](../../34-inference-optimization.md#346-gate-g1-patch-llamacpp-or-write-an-engine): the two branches and the three conditions for B
- The records of O01 to O08

## Deliver

1. Re-profile the **adopted post-O05/O07/O08 Branch A** state (matching
   section 34.6 and ADR-0064) and compute the share of item time outside the
   matrix products and the recurrence (condition 1).
2. A one-layer prototype of branch B, one attention layer or one Gated
   DeltaNet layer of `pico-t`, compared with llama.cpp's output for that
   layer on the fixture prompts (condition 2). Its code stays in `bench/`.
3. For each branch, the predicted M1 gain, `Σ share × (1 − 1 / speedup)`
   over the operation groups, with each speedup's source: a measured patch, a
   prototype or an assumption (condition 3).
4. The owner's decision in the record, with the three conditions, their
   numbers, and `DEC-03` bit-repeatability verification on the selected branch.

## Acceptance

A record with the decision, its `DEC-03` bit-repeatability check, and its
inputs. Branch A is the default when a condition cannot be measured.
