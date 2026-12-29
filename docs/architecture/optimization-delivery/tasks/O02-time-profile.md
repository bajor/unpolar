---
id: "O02"
trail: O
repository: github.com/bajor/unpolar-inference
depends_on: ["O01"]
status: Planned
week: "T06, 2027-01-11"
---
# O02. Profile where the time of one item goes

**Question.** Of B0's item time on `floor-mobile`, what share goes to the
matrix products, the dequantization before them, the Gated DeltaNet
recurrence, attention, norms and element-wise operations, thread start and
barriers, and everything else (M6)?

## Read first

- [Section 34.5](../../34-inference-optimization.md#345-leads) leads 1, 3 and 4
- The graph of the model, [`src/models/qwen35.cpp` at `b12110`](https://github.com/ggml-org/llama.cpp/blob/b12110/src/models/qwen35.cpp), and the scheduler, [`ggml-backend.cpp` at `b12110`](https://github.com/ggml-org/llama.cpp/blob/b12110/ggml/src/ggml-backend.cpp)

## Predict

Write the share you expect for each group before you look. Lead 1 predicts
that dequantization is a large share at `n_ubatch` 64.

## Deliver

1. Profile one item, a 256-token state and one question, in the `bench/`
   handler with the Time Profiler of Instruments, on a fresh process and on
   a warm one, and attribute the samples to the groups above by symbol
   (`cblas_sgemm`, `dequantize_row_q8_0`, the Gated DeltaNet op, and so on).
2. Cross-check the attribution with per-node timings from a `cb_eval`
   callback in a separate run; that run's latency and footprint are not
   numbers (30.4).
3. Draw the shares as one bar per run.

## Stop conditions

A profile run's numbers never replace M1: profiling slows the decode.

## Acceptance

A record with the shares from both methods and the prediction beside them;
the figure is ready for the mid-2027 milestone.
