---
id: "O11"
trail: O
repository: github.com/bajor/unpolar-inference
depends_on: ["O04"]
status: Planned
week: "T15, 2027-03-15"
---
# O11. Try a smaller recurrent state and KV cache against the drift budget

**Question.** Can the `38.54 MiB` recurrent state in F16, or the `12.00 MiB` KV
cache in 8 bits, stay within 0.01 of the stock engine, and what do they free?

**Schedule cutoff & Rust-engine path ([ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)):**
if R2 `ENG-04` has not started by `2027-03-01`, pause any `llama.cpp`-only run
of `O11`. Because `T15` (`2027-03-15`) falls after the cutoff, `O11` is
eligible to run directly on the R2 Rust engine (`ENG-04b`/`ENG-05`) via
`ExecutionPlan` (`kv_cache_dtype` for `q8_0` KV cache, plus a `POL-01`-protected
`ggml.patches[]` entry if testing `GDN F16`, since stock `ggml b12110` Gated
DeltaNet operates in `F32`), and remains a soft optional input to `O14`.

## Read first

- [Section 34.5](../../34-inference-optimization.md#345-leads) lead 5
- [ChatLLM.cpp, T7](https://github.com/bajor/open-source-inference-engines/blob/main/analyses/foldl--chatllm.cpp.md#t7-stan-rekurencyjny-gated-deltanet-w-f16): a recurrent state in F16
- [ENG-04b](../../r2-delivery/tasks/ENG-04b-qwen35-hybrid-graph-and-sliced-lm-head.md) and [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md): Rust `ExecutionPlan` (`kv_cache_dtype`) and `POL-01`-protected `ggml.patches[]`
- Pre-cutoff R1 `llama.cpp` reference only: [`llama-memory-recurrent.cpp` at `b12110`](https://github.com/ggml-org/llama.cpp/blob/b12110/src/llama-memory-recurrent.cpp) and `type_k`, `type_v` in [`llama.h`](https://github.com/ggml-org/llama.cpp/blob/b12110/include/llama.h)

## Predict

The MiB each change frees and the largest probability difference you expect,
against the 0.01 budget.

## Deliver

1. The KV cache in `q8_0` (via `ExecutionPlan.kv_cache_dtype` on the Rust
   engine post-`ENG-04b`/`ENG-05`, or via `type_k`/`type_v` only if run
   pre-cutoff on R1 `llama.cpp`): M1, M2, and M3.
2. The recurrent GDN state in `F16`, either if the CPU operator accepts it or
   via the smallest `POL-01`-protected `ggml.patches[]` entry (`path`,
   `sha256`, `upstream_pr`, since stock `ggml b12110` GDN operates in `F32`):
   M1, M2, M3, and the patch's size.
3. For each, the gate decisions that changed on the MODEL-05 fixtures.

## Acceptance

A record with both changes and the owner's decision. A
change over 0.01 is rejected and its record kept (34.4 rule 6).
