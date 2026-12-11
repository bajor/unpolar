---
id: "O11"
trail: O
repository: github.com/bajor/unpolar-inference
depends_on: ["O04"]
status: Planned
week: "T15, 2027-03-15"
---
# O11. Try a smaller recurrent state and KV cache against the drift budget

**Question.** Can the 40.4 MB recurrent state in F16, or the 12.6 MB KV cache
in 8 bits, stay within 0.01 of the stock engine, and what do they free?

## Read first

- [Section 34.5](../../34-inference-optimization.md#345-leads) lead 5
- [ChatLLM.cpp, T7](https://github.com/bajor/open-source-inference-engines/blob/main/analyses/foldl--chatllm.cpp.md#t7-stan-rekurencyjny-gated-deltanet-w-f16): a recurrent state in F16
- [`llama-memory-recurrent.cpp` at `b12110`](https://github.com/ggml-org/llama.cpp/blob/b12110/src/llama-memory-recurrent.cpp) and `type_k`, `type_v` in [`llama.h`](https://github.com/ggml-org/llama.cpp/blob/b12110/include/llama.h)

## Predict

The MB each change frees and the largest probability difference you expect,
against the 0.01 budget.

## Deliver

1. The KV cache in `q8_0` through `type_k` and `type_v`: M1, M2, M3, and `DEC-03`
   bit-repeatability.
2. The recurrent state in F16, if the CPU operator accepts it or after the
   smallest patch that makes it: M1, M2, M3, `DEC-03` bit-repeatability, and the
   patch's size.
3. For each, the gate decisions that changed on the MODEL-05 fixtures.

## Acceptance

A record with both changes, `DEC-03` repeatability, and the owner's decision. A
change over 0.01 is rejected and its record kept (34.4 rule 6).
