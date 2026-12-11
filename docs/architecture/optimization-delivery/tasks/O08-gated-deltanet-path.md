---
id: "O08"
trail: O
repository: github.com/bajor/unpolar-inference
depends_on: ["O02"]
status: Planned
week: "T12, 2027-02-22"
---
# O08. Measure the Gated DeltaNet prefill paths on the CPU

**Question.** For the 18 Gated DeltaNet layers, which prefill path is faster
on `floor-mobile`'s CPU, the fused chunked operator `b12110` selects or the
alternative, and by how much of the item?

## Read first

- [Gated Delta Networks](https://arxiv.org/abs/2412.06464): the recurrence and its chunked form
- `fused_gdn_ch` in [`llama-context.cpp` at `b12110`](https://github.com/ggml-org/llama.cpp/blob/b12110/src/llama-context.cpp) and its use in [`qwen35.cpp`](https://github.com/ggml-org/llama.cpp/blob/b12110/src/models/qwen35.cpp)
- [ChatLLM.cpp, T2](https://github.com/bajor/open-source-inference-engines/blob/main/analyses/foldl--chatllm.cpp.md#t2-chunked-prefill-gated-deltanet-w-qwen35) and [Crane, T2](https://github.com/bajor/open-source-inference-engines/blob/main/analyses/lucasjinreal--crane.md#t2-chunked-prefill-gated-deltanet-w-formie-ut-i-port-kernela-fla)

## Predict

The Gated DeltaNet share from O02, and the most the other path can save of
it.

## Deliver

1. Read which operator runs in B0, from the graph, before changing anything.
2. M1, M2, M3, and `DEC-03` bit-repeatability with each path, at states of 64,
   256 and 512 tokens.
3. If neither path is fit for a batch-1 CPU prefill, a note of what a fused
   update-and-read kernel would change, for O12
   ([CTranslate2, T29](https://github.com/bajor/open-source-inference-engines/blob/main/analyses/opennmt--ctranslate2.md#t29-rekurencja-gateddeltanet-na-cpu-z-aktualizacją-stanu-i-odczytem-w-jednej-pętli)).

## Acceptance

A record with both paths, `DEC-03` bit-repeatability, and the owner's decision;
M3 within 0.01.
