---
id: "O13"
trail: O
repository: github.com/bajor/unpolar-inference
depends_on: ["O01"]
status: Planned
week: "T19, 2027-04-12"
---
# O13. Make the first item cost what a warm one costs

**Question.** Why is a fresh handler process about 14% slower, how long does
the handler keep the model, and can a short warm-up decode or bounded
`madvise`/prefetch at start move that cost before the first item?

**Schedule cutoff & Rust-engine alignment ([ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)):**
because `T19` (`2027-04-12`) falls after the `2027-03-01` cutoff on
`llama.cpp`-only experiments, `O13` runs as a Rust-engine (`ENG-04`/`ENG-05`)
experiment measuring `cold_to_warm_ratio`, `ru_majflt`, bounded `madvise`
prefetch, and warm-up decode on `UnpolarEngine` (soft optional input to `O14`;
never blocks `O14` or `O15`).

## Read first

- [Section 34.5](../../34-inference-optimization.md#345-leads) lead 6 and [dotLLM, T21](https://github.com/bajor/open-source-inference-engines/blob/main/analyses/kkokosa--dotllm.md#t21-rozgrzewka-jit-przy-starcie-serwera-i-opcjonalny-native-aot)
- [Experiment 33.9](../../33-r1-experiments.md#339-handler-lifetime-with-the-model-resident): how long the handler keeps the model
- [ENG-04](../../r2-delivery/tasks/ENG-04-pluggable-backend-adapters-apple-and-cuda.md) and [ENG-05](../../r2-delivery/tasks/ENG-05-replace-llama-cpp-with-the-rust-engine.md): Rust `mmap` loader, `madvise` hooks, and `cold_to_warm_ratio` tracking

## Predict

The part of the 14% that is page faults (`ru_majflt`) on the mapped weights and
`.uvocab` v1 pages, and the part a bounded `madvise`/warm-up decode removes.

## Deliver

1. On the Rust engine (`ENG-04`/`ENG-05`, or pre-cutoff R1 feasibility if run
   before `2027-03-01`), measure the first and the second item of fresh
   processes, with `ru_majflt` / page-in counts and `cold_to_warm_ratio`.
2. Test a bounded `madvise` prefetch and/or Metal shader warm-up via the
   explicit `unpolar_engine_warmup` C-ABI hook (and/or a short warm-up decode
   of a few tokens) after the model loads, recording M1 of the first item with
   and without it, peak `phys_footprint` (`MiB`), and its energy cost (never
   using whole-file `MADV_WILLNEED` on `ios-decision`).
3. Measure the handler's lifetime with the model resident across idle gaps on
   `floor-mobile` (33.9).

## Acceptance

A record with the decomposition, the warm-up result and the owner's decision.
