---
type: Research
title: Sources of inference nondeterminism on the unpolar path
timestamp: 2026-12-08T00:00:00Z
status: Complete
---
# Sources of inference nondeterminism

## Method and scope

Research on 2026-12-08 UTC: Entire history search, architecture and recorded
device measurements, official numerical-computing documentation and source
inspection of llama.cpp `b12110`, resolved through GitHub to immutable commit
`cd959bae99ff4bed22bef2604f45241c09bbb8c8`. Sources [1–5] were fetched.
No device benchmark, kernel race reproduction or product validation ran.
PyTorch documentation explains mechanisms; unpolar's Apple runtime is
llama.cpp/Accelerate/Metal, not PyTorch. Its CUDA controls are not app fixes.

The question is repeatability on one device for fixed semantic input and
model, not equality between the Mac's pico and iOS's `pico-t`. Forward-pass
mathematics alone does not specify the floating-point execution order.

## Findings

1. **Floating-point arithmetic is not associative. [verified; high
   confidence]** Goldberg [1] and PyTorch's numerical-accuracy guide [2]
   independently explain why changing operation order changes rounded
   results. Batched and individual computations can use different
   implementations [2]. **[inference]** A fixed execution graph may repeat
   exactly; a different graph producing different values is not by itself
   evidence of random execution.
2. **Prefix reuse can change arithmetic. [documented, single source;
   low confidence for transfer to our handler]** The pinned llama.cpp server
   README [3], `cache_prompt`, warns that batch sizes can affect logits when
   cached prefixes skip work. This is completion-server documentation, not
   proof that unpolar's direct `BasalRuntime` is defective. Our own
   [M-2026-11-24](../measurements/2026-11-24-decision-runtime-spike/index.md)
   recorded a `3.6e-03` difference between sequence reuse and whole decode
   on the iPad, and
   [M-2026-11-27](../measurements/2026-11-27-floor-iphone/index.md)
   recorded `1.781e-03` between two `n_ubatch` settings. These are configuration
   comparisons, not a repeated-run test. **[inference]** Test identical
   semantic requests across cold/warm prefix paths and pin chunking.
3. **Sampling and calibration are different. [documented, single source;
   low confidence]** Source [3], `/v1/systemone`, returns option probabilities
   and zero generated output tokens; its temperatures scale probabilities.
   The architecture's [direct readout](../30-inference-placement.md#305-filters-at-inference)
   uses no generated answer. **[inference]** Adding a seed or setting
   generation temperature to zero would not repair a reduction-order or
   state-reuse discrepancy; removing calibration would change the model.
4. **Backend and compiler choices matter. [verified mechanism; high
   confidence]** Sources [1–2] explain rounding/implementation differences.
   Apple [4] [COI: Apple] documents that Metal's fast math mode permits
   transformations that may violate IEEE 754. The pinned Metal CMake file
   [5] has an explicit `-fno-fast-math` branch for shader debugging, while
   its normal branch uses `-O3` **[documented, single source]**. Neither
   source proves repeated-run nondeterminism in our Mac build. **[inference]**
   Inspect the actual compiled and runtime-loaded libraries; disabling fast
   math is a candidate experiment, not a sufficient guarantee or a reason
   to ship a debug build. Thread scheduling is a risk only where it changes
   accumulation order; multithreading itself is not proof of a defect.
5. **Session state and input assembly need their own tests. [inference;
   unmeasured on this path]** Our
   [serial-session design](../30-inference-placement.md#302-shared-design)
   retains prefix, recurrent and KV state. Incorrect reset, stale buffers
   or asynchronous reuse could make `A, B, A` disagree. Changed extraction,
   tokenization, option order, calibration, or unordered hiding-set summation
   can also change the result. These are audit hypotheses, not observed
   bugs. Compare bytes/tokens first, then logits, probabilities and policy
   to find the first difference instead of guessing at a kernel fix.

## Contradictions and evidence limits

The earlier architecture calls sequence copying "exact" while accepting the
nonzero iPad difference under MODEL-05's `0.01` tolerance. That establishes
numerical agreement, not bitwise equality. Existing measurements neither
prove nor refute stable repetitions on one fixed production path. Different
models/devices are allowed to disagree under the owner's requirement.

## Recommendation and traceability

**[design choice]** Define exact repeated-run equality separately from
MODEL-05's between-implementation tolerance. Characterize before selecting
kernel/build changes; the low-confidence handler hypotheses above require
device evidence. Keep one canonical computation across production reuse
paths and test failures near the actual cover threshold. No new model,
integer-only engine, CPU-only Mac fallback or unverified CLI flag is selected.

The owner's R2 allocation is recorded in
[ADR-0061](../adr/0061-deterministic-inference-in-r2.md), the contract in
[section 35](../35-deterministic-inference.md), and implementation in
[track DTI](../r2-delivery/README.md#dti-deterministic-free-inference).

# References

All sources accessed on 2026-12-08 UTC. Source [4] is vendor documentation;
the other external sources are a published paper or open-source project
documentation/source. No performance number is derived from these sources.

1. GOLDBERG, David. **What Every Computer Scientist Should Know About Floating-Point Arithmetic**. ACM Computing Surveys, 1991; reprint. Available at: <https://docs.oracle.com/cd/E19957-01/806-3568/ncg_goldberg.html>.
2. PYTORCH CONTRIBUTORS. **Numerical accuracy**. Version 2.15. Available at: <https://docs.pytorch.org/docs/2.15/notes/numerical_accuracy.html>.
3. GGML CONTRIBUTORS. **llama.cpp server README**, `cache_prompt` and `/v1/systemone`. Commit `cd959bae99ff4bed22bef2604f45241c09bbb8c8` (`b12110`). Available at: <https://github.com/ggml-org/llama.cpp/blob/cd959bae99ff4bed22bef2604f45241c09bbb8c8/tools/server/README.md>.
4. APPLE. **MTLCompileOptions.mathMode**. [COI: Apple]. Available at: <https://developer.apple.com/documentation/metal/mtlcompileoptions/mathmode>.
5. GGML CONTRIBUTORS. **Metal CMakeLists.txt**, shader compilation. Commit `cd959bae99ff4bed22bef2604f45241c09bbb8c8`. Available at: <https://github.com/ggml-org/llama.cpp/blob/cd959bae99ff4bed22bef2604f45241c09bbb8c8/ggml/src/ggml-metal/CMakeLists.txt>.
