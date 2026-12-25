---
id: "O12"
trail: O
repository: github.com/bajor/unpolar-inference
depends_on: ["O09", "ENG-05"]
optional_inputs: ["O10", "O11"]  # paused if the 2027-03-01 cutoff fires (optimization-delivery/README.md)
status: Planned
week: "after ENG-05, before the talk; the owner sets the weeks (ADR-0075)"
---
# O12. The project's own engine above the kernels

**Question.** How far can changes to the Rust core above ggml's kernels
move M1 and M2, with M3 within 0.01, without writing a kernel
([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md))?

## Read first

- The record of [O09](O09-gate-g1.md) and [section 34.6](../../34-inference-optimization.md#346-gate-g1-patch-llamacpp-or-write-an-engine)
- [ENG-05](../../r2-delivery/tasks/ENG-05-replace-llama-cpp-with-the-rust-engine.md),
  which puts the Rust engine in place of llama.cpp
- Every technique rated for unpolar: <https://bajor.github.io/open-source-inference-engines/unpolar/>

## Deliver

1. Re-measure, on the Rust engine, each result adopted by O05 to O08, O10
   and O11, and keep it only where it still holds; those cards measured
   R1's engine.
2. The changes O09 ranked highest by predicted gain, one per change, each
   above the kernels: for example the graph built once per model and reused
   per item, `PrefillGraph` (skipping `lm_head`) and `QuestionGraph` (slicing
   `lm_head` to 2–5 option-code rows via `ggml_get_rows`), one persistent
   `ggml_threadpool_t` kept across items, or the 2-slot state copied per
   question without a new allocation. A change that needs a kernel the
   existing backends do not have is out of scope, and a result that needs a
   patched `ggml` kernel (`O07`, `O11`) uses the `POL-01`-protected
   `ggml.patches[]` array (`path`, `sha256`, `upstream_pr`) with owner approval
   ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md),
   [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md),
   [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)).
3. Each change with its own M1, M2, M3,
   and build digests (PERF-08, BUILD-01).
4. The Rust engine reaches the app only in a DecisionKit release (REL-02,
   PERF-11).

## Acceptance

A record per change, the
owner's decision on each, and no change that adds a kernel.
