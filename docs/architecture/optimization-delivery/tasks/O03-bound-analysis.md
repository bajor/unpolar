---
id: "O03"
trail: O
repository: github.com/bajor/unpolar-inference
depends_on: ["O02"]
status: Planned
week: "T07, 2027-01-18"
---
# O03. Decide what bounds each part: compute, memory traffic or overhead

**Question.** For each operation group of O02, is its time set by arithmetic,
by bytes moved, or by work that is neither?

## Read first

- [How to Scale Your Model, rooflines](https://jax-ml.github.io/scaling-book/roofline/)
- [Making Deep Learning Go Brrrr From First Principles](https://horace.io/brrr_intro.html): compute, bandwidth and overhead
- [Section 34.5](../../34-inference-optimization.md#345-leads) lead 1

## Predict

Compute FLOPs and bytes per micro-batch for `pico-t` from its shapes (hidden
1,024, 24 layers, Q8_0 weights read once per micro-batch, F32 after
dequantization) and predict which groups are bound by bandwidth at
`n_ubatch` 64 and which move to compute at 128.

## Deliver

1. A table per operation group: FLOPs, bytes, measured time from O02, the
   achieved FLOP/s and bytes/s, and the bound it implies.
2. The device ceilings used, each with its source or its own measurement (a
   matrix product and a memory copy in the same handler).
3. One prediction the table makes for a later card, written so it can fail.

## Acceptance

A record with the table, the ceilings and their sources; no ceiling taken
from a datasheet without saying so.
