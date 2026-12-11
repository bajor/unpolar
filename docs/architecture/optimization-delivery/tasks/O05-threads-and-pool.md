---
id: "O05"
trail: O
repository: github.com/bajor/unpolar-inference
depends_on: ["O02"]
status: Planned
week: "T09, 2027-02-01"
---
# O05. Choose the thread count and try a persistent thread pool

**Question.** Is 4 threads right for `floor-mobile`, and does a thread pool
that lives as long as the context cut the time spent starting threads?

## Read first

- [Section 34.5](../../34-inference-optimization.md#345-leads) lead 3 and [CTranslate2, T8](https://github.com/bajor/open-source-inference-engines/blob/main/analyses/opennmt--ctranslate2.md#t8-trwała-pula-wątków-i-równoległe-pętle-z-progiem-ziarna)
- `llama_attach_threadpool` in [`llama.h` at `b12110`](https://github.com/ggml-org/llama.cpp/blob/b12110/include/llama.h) and the thread code of [`ggml-cpu.c`](https://github.com/ggml-org/llama.cpp/blob/b12110/ggml/src/ggml-cpu/ggml-cpu.c)

## Predict

From O02's share of thread start and barriers, the most a pool can save.
State whether you expect the readouts to stay bit-identical.

## Deliver

1. M1 at 3, 4, 5 and 6 threads, one change at a time.
2. A persistent pool attached to the context in `BasalRuntime`, then M1, M2,
   M3, and `DEC-03` bit-repeatability (`3` runs on the same fixtures) with it.
3. The envelope change, if adopted, as a separate reviewed change to
   `contract/profiles.yaml` (PERF-08 bounds the thread count).

## Acceptance

A record with every row, `DEC-03` bit-repeatability pass, and the owner's
adoption decision; M3 within 0.01.
