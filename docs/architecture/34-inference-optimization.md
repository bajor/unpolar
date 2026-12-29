---
type: Plan
status: Proposed
---
# 34. Inference optimization program

**[user requirement, 2026-12-06]** After R1 the project has one job until the
Data Science Summit AI Edition talk in June 2027: understand the decision
inference and make it faster and leaner on `floor-mobile` (and optional
`floor-iphone`), inside the device limits, with every step decided by a
measurement
([ADR-0055](adr/0055-inference-only-until-dss-2027.md)). This section owns the
program: the limits, the metrics, the baseline, the rules for an experiment,
the leads, the decision between patching llama.cpp and writing an engine, and
what the talk shows. The experiments themselves are cards in the
[optimization backlog](optimization-delivery/README.md). The owner's weekly
plan that walks through them is published at
<https://bajor.github.io/unpolar-performance/plan.html>, and the measured
trajectory at <https://bajor.github.io/unpolar-performance/postep.html>.

**[user requirement, 2026-12-18 UTC]** The program measures the project's
own engine: R2 ships before the talk, the Rust core of track ENG on existing
ggml kernels replaces llama.cpp in R2, and gate G1 is decided for it
([ADR-0075](adr/0075-r2-before-the-talk-and-one-rust-engine.md)). B0, the profile and the memory map of llama.cpp (O01 to
O04, O13) stay the trajectory's start. O05 to O08, O10 and O11 measure
settings of R1's engine; a result carries over to the Rust engine only where
its core reproduces it, and O12 re-measures it there **[assumption]**. O12,
O14 and O15 measure the Rust engine after card ENG-05. The limits of 34.1 still hold;
where a limit names llama.cpp, the Rust engine meets the same bound in its
own terms.

## 34.1 The workload and the limits

One call decides one item: the runtime decodes the template, the system
message and the item's text (the state) once, continues one question from a
copy of that sequence, and reads the option codes' logits at the last
position; nothing is generated
([section 30.5](30-inference-placement.md#305-filters-at-inference)). iPhone
and iPad ask up to three questions per item, the Mac up to nine
([ADR-0045](adr/0045-one-filter-per-domain.md),
[ADR-0066](adr/0066-three-ios-nine-macos-questions.md)). So the work to speed up is a
batch-1 prefill of a few hundred tokens through `pico-t`'s 24 layers (18 Gated
DeltaNet, 6 attention) on the `floor-mobile` (`iPad Air M3`) CPU.

Every experiment works inside these limits. Breaking one makes the change
unadoptable, whatever it gains; changing a limit is the owner's decision.

| Limit | Value | Owner | What it rules out |
|---|---|---|---|
| Peak handler footprint, iOS | 124 MiB (`< 115 MiB` real-load gate `078p`), under the kernel's 180.00 MiB ([ADR-0072](adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)) | [29.3](29-device-performance.md#293-budgets-and-hard-caps), PERF-01 | Any saving of time paid for with memory the margin does not hold |
| Model artifact, iOS | 572 MiB | 29.3, MODEL-01 to 03 | A larger vocabulary or model |
| Numerical drift | Every fixture probability within 0.01 of the stock engine (or PyTorch/CPU reference for non-BLAS Q8_0 kernels per M-2026-12-09) on the same device, gate decisions unchanged except within 0.01 of a threshold | MODEL-05 | Arithmetic that moves readouts further |
| Weights | `Q8_0` baseline, or late-R1 single-step BF16-derived `Q4_K_M` (fallback `Q5_K_M`) once qualified by `071b`/`071e` ([ADR-0077](adr/0077-r1-post-training-repo-bf16-q4-quantization-and-hf-publication.md)); always mapped read-only, never repacked or copied at runtime | PERF-08, MODEL-04 | Unqualified lower-bit quantization, runtime repacked layouts |
| Compute on iPhone and iPad | CPU only: Metal is not linked | [30.2](30-inference-placement.md#302-shared-design), PERF-08 | GPU kernels on iOS; the Neural Engine only through R5's Core ML adapter [ANE-01](r2-delivery/tasks/ANE-01-coreml-ane-mlstate-backend.md), if it qualifies |
| Sequences | One per `llama_decode`, `n_seq_max` 2 | PERF-08 | Batching items or questions into one decode |
| Context, iOS | `n_ctx` 1,024 | [30.3](30-inference-placement.md#303-ios-and-ipados-profile-ios-decision) | Longer states without memory to pay for them |
| Prompts | Never shortened for speed | REQ-RUNTIME-PROMPTS | Cutting the state or the question |
| Devices | Every admitted device: iPhone 15 Pro class and later, M1 and later iPads and Macs | REQ-DEVICE-FLOOR | A CPU instruction that some admitted device lacks, unless chosen at run time |
| Process | The Safari extension handler: static linking, no environment variables, killed at the limit | [30.6](30-inference-placement.md#306-lifecycle-fallback-and-recovery) | Tuning through environment variables, helper processes |

## 34.2 Metrics

**[design choice]** Every experiment records the same metrics, so steps can be
compared and charted.

| ID | Metric | Unit | How |
|---|---|---|---|
| M1 | Item latency, p50 and p95, 1 and 3 questions on `floor-mobile` (1, 3 and 9 on `floor-mac`, [ADR-0066](adr/0066-three-ios-nine-macos-questions.md)), state at 256 tokens and at the state window | ms | Engine benchmark of [section 29.7](29-device-performance.md#297-metrics-and-benchmarks): three fresh processes, then a warm loop |
| M2 | Peak footprint and headroom (`cap_headroom_mib = cap_mib - peak_mib`, `jetsam_headroom_mib = kernel_limit_mib - peak_mib`) plus major page faults (`ru_majflt`) | MiB, count | Kernel `ledger_phys_footprint_peak` (highest of three fresh processes, 29.8) and `getrusage`/`task_events_info.pageins` |
| M3 | Largest probability difference from the stock engine on the same device (or PyTorch/CPU reference for non-BLAS Q8_0 kernels per M-2026-12-09), and changed gate decisions | absolute | MODEL-05 fixtures through `decisions check` |
| M4 | State prefill rate and per-question cost `c` | tokens/s, ms | From M1 at several state lengths, with the cost model of [30.5](30-inference-placement.md#305-filters-at-inference) item 10 |
| M5 | Energy and thermal state of a sustained run | battery points per hour / Power Profiler + `powerlog` | `floor-mac`: 2,100 s (35-min) `caffeinate -dimsu` + unprivileged `IOPSCopyPowerSourcesInfo` 1% steps + Power Profiler (no `sudo` / `powermetrics`); `floor-ipad`: 300 s saturated-duty capture + human Power Profiler / `powerlog` review (29.7) |
| M6 | Share of item time per operation group (matrix products, dequantization, Gated DeltaNet, attention, norms, threads, other) | % | A profile of one item; explains, never gates |

Each metric has the noise threshold its history records (HIST-01, task 069a).
A difference inside the threshold is "no effect", whichever way it points.

## 34.3 The baseline B0 and today's numbers

**B0 (`B0-078` vs `B0-R1-065a`) [design choice].** The optimization trajectory
has two distinct named baselines:
- **`B0-078`** (start of the R1 trajectory): card `078`'s qualifying run of
  production `BasalRuntime` on stock `llama.cpp` `b12110` (30.2) in a real
  Safari extension handler on `floor-mobile` ([ADR-0065](adr/0065-single-mobile-floor-device.md))
  and persistent XPC service on `floor-mac`, three fresh processes per shape.
  R1 optimization steps (`O01`–`O11`, `O13`) compare against `B0-078` (or the
  last adopted state), and M3 against the stock engine (or PyTorch/CPU FP32
  reference for `O07` non-BLAS checks).
- **`B0-R1-065a`** (frozen 3-device R1 baseline for R2 `PERF-13` and `O15`):
  the complete physical-device baseline of the shipped R1 release (`065`)
  captured across all three floor devices (`floor-mac`, `floor-ipad`,
  `floor-iphone`) in card
  [065a](r1-delivery/tasks/065a-r1-full-device-performance-baseline-before-r2.md)
  and published in `unpolar-performance` before R2 starts. Every R2 Rust engine
  milestone (`ENG-05`, `PERF-13`, `O12`, `O14`, `O15`) compares against
  `B0-R1-065a`.

Until card 078 runs, the references are the active required `floor-ipad` (`iPad Air M3`) handler and `floor-mac` (`Mac16,12`) Metal runs from [M-2026-12-09](measurements/2026-12-09-review-measurements/index.md) alongside the earlier optional `floor-iphone` app-process rows ([M-2026-11-27](measurements/2026-11-27-floor-iphone/index.md)) **[measured]**:
- Active `floor-ipad` (`33.4` real Safari handler, `pico-t` `n_ubatch=64`, `s256`): `107.89 MiB` peak (`cap_headroom_mib = 16.11 MiB`, `jetsam_headroom_mib = 72.11 MiB`), `967.1 ms` prefill, `192.5 ms` median per question, `~1,545 ms` for 3 questions.
- Active `floor-mac` (`Mac16,12` M4 Metal `n_gpu_layers=-1`, `u128`, `s256`): `224.9 MiB` peak (`cap_headroom_mib = 505.1 MiB` under `730 MiB` XPC service cap), `337.1 ms` for 3 questions (`~47 ms` marginal per question, `~620–720 ms` for 9 questions).
- Optional `floor-iphone` app-process rows (qualify nothing; binary `MiB` with
  `[historical decimal MB pre-ADR-0072]` in parentheses):

| Shape on the floor iPhone (`pico-t`, `n_ctx` 1,024) | Item time | Peak (`MiB` / historical `MB`) |
|---|---:|---:|
| State of 256 tokens, 1 question, `n_ubatch` 64 | 1,339 ms | `113.19 MiB` (`118.69 MB`) |
| Same, `n_ubatch` 128 | 1,267 ms | `121.41 MiB` (`127.31 MB`) |
| State of 256 tokens, 10 questions, `n_ubatch` 64 | 3,656 ms | `113.47 MiB` (`118.98 MB`) |
| Same, `n_ubatch` 128 | 3,173 ms | `121.76 MiB` (`127.67 MB`) |
| 10 questions, three fresh processes, `n_ubatch` 64 | 4,170 to 4,400 ms | `113.37–113.42 MiB` (`118.88–118.93 MB`) |

Read with the cost model `item_ms = state_prefill(S) + N × c`
**[computed from those rows]**:

- One more question costs 225 to 270 ms on the iPhone: (2,241 − 1,339) / 4
  for the first four added, (5,006 − 3,656) / 5 for the last five. For
  comparison, [M-2026-12-09](measurements/2026-12-09-review-measurements/index.md)
  measured `192.5 ms`/question inside the real Safari handler on `floor-ipad`
  and `~47 ms`/question on `floor-mac` Metal (30.5 item 10; the earlier 170 ms
  figure was the pre-Metal app-process measurement).
- The state prefill of 256 tokens is therefore about 1,070 to 1,115 ms, about
  230 to 240 tokens per second, and it is most of one item.
- `n_ubatch` 128 saves 5.4% of one item with one question (1,339 to
  1,267 ms) for `8.2 MiB` (`8.6 MB` `[historical decimal MB pre-ADR-0072]`) of
  peak. The 13% quoted elsewhere is the ten-question shape, which iPhone and
  iPad no longer run since ADR-0045 (up to 3 questions since ADR-0066).
- A fresh process is about 14% slower than a warm one, and a sustained
  session settles at 1.30 to 1.37 times the fresh-process time
  ([M-2026-11-27 energy](measurements/2026-11-27-33-8-energy/index.md)).

## 34.4 Rules for every experiment

1. **One change.** An experiment changes one thing against B0 or the named
   adopted state, and compares like with like (29.8 rule 5).
2. **Prediction first [guidance].** Before the run, the card's record states
   the predicted M1, M2 and M3 and the observation that would refute the
   hypothesis. A result is read against that prediction, and the gap between
   them is part of the result.
3. **Tightest mobile floor first.** Experiments target `floor-mobile` (active
   `iPad Air M3` or optional `iPhone Air`, which has the tightest headroom;
   [ADR-0065](adr/0065-single-mobile-floor-device.md)). Mac rows follow when
   the change reaches its build.
4. **Adoption [design choice].** The owner adopts a change when M1 or M2
   improves beyond its noise threshold, no metric regresses beyond its
   threshold, and M3 stays within 0.01 of the stock engine (or PyTorch/CPU
   FP32 reference generated in `O07` / `unpolar-post-training` for non-BLAS Q8_0
   kernels).
   The gates below enforce the limits; the adoption itself is recorded in the experiment's
   measurement record with the owner's name for the decision.
5. **One record per experiment.** A dated measurement record in the inference
   repository (33.1 rule 5). Advisory/weekly performance reports are published to
   `unpolar-performance` (PERF-12), and the progress page lists the
   step with its M1, M2 and M3.
6. **A rejected change keeps its record [guidance].** Why a technique did not
   help is a result the talk can show.

Gates that guard every step, with no new R1 gate: PERF-11 (`main`, `perf/*`,
`bump/*`, nightly and release device-lab runs of the inference repository
measured on the floor devices against its contract; host-safe local `pre-push`),
PERF-08 (the envelope), PERF-03 (the ledger), MODEL-05 (drift against the
reference), BUDGET-03 (values cite records) and PERF-12 (advisory/weekly
reports). From R2 (`CLASS-R2-01`, [ADR-0096](adr/0096-r2-r3-formal-engine-classification-parity-verification.md)),
`O12` and R3 optimization steps additionally enforce blocking `CLASS-01`
(`verify-engine-classification`, non-chaining against frozen `b12110`
references with `0` flips outside the `0.01` threshold band). Rules 2 and 6 are
guidance only.

## 34.5 Leads

Facts that seed the first experiments. Each is a hypothesis until its card
measures it.

1. **Dequantization per micro-batch [verified in the pinned source].** The
   BLAS backend converts the whole Q8_0 weight matrix to F32 in its work
   buffer before each `cblas_sgemm`, on `std::async` threads
   ([`ggml-blas.cpp` at `b12110`](https://github.com/ggml-org/llama.cpp/blob/b12110/ggml/src/ggml-blas/ggml-blas.cpp)).
   `ggml-blas.cpp` (`26.8 MB` / `25.6 MiB` steady between items,
   [ADR-0064](adr/0064-architecture-review-hardening.md)), and the conversion
   writes and reads the weights in F32 once per micro-batch. **[assumption]** An
   int8 matrix product on the CPU backend could be faster and remove that
   retained BLAS work buffer.
2. **No ARM target in the iOS build [verified].** The XCFramework script
   builds with `GGML_NATIVE=OFF` and sets no `GGML_CPU_ARM_ARCH`
   ([`build-xcframework.sh` at `b12110`](https://github.com/ggml-org/llama.cpp/blob/b12110/build-xcframework.sh)),
   and `ggml-cpu` compiles its `dotprod`, `i8mm` and `sme` paths only for a
   target that enables them
   ([`ggml-cpu/CMakeLists.txt` at `b12110`](https://github.com/ggml-org/llama.cpp/blob/b12110/ggml/src/ggml-cpu/CMakeLists.txt)).
   **[assumption]** Some admitted devices lack `i8mm` (an M1 iPad), so a path
   that needs it must be chosen at run time (34.1, devices).
3. **Threads per graph split [from an engine analysis].** Without OpenMP and
   without `llama_attach_threadpool`
   ([`llama.h` at `b12110`](https://github.com/ggml-org/llama.cpp/blob/b12110/include/llama.h)),
   the CPU backend starts its threads for each split of the graph, and the
   BLAS backend starts tasks for each product
   ([CTranslate2, T8](https://github.com/bajor/open-source-inference-engines/blob/main/analyses/opennmt--ctranslate2.md#t8-trwała-pula-wątków-i-równoległe-pętle-z-progiem-ziarna)).
4. **The Gated DeltaNet prefill path [verified default].** `b12110` turns
   `fused_gdn_ch` on by default
   ([`llama-context.cpp` at `b12110`](https://github.com/ggml-org/llama.cpp/blob/b12110/src/llama-context.cpp)),
   and two analyses report that the chunked and the sequential paths win on
   different hardware
   ([ChatLLM.cpp, T2](https://github.com/bajor/open-source-inference-engines/blob/main/analyses/foldl--chatllm.cpp.md#t2-chunked-prefill-gated-deltanet-w-qwen35),
   [Crane, T2](https://github.com/bajor/open-source-inference-engines/blob/main/analyses/lucasjinreal--crane.md#t2-chunked-prefill-gated-deltanet-w-formie-ut-i-port-kernela-fla)).
5. **State precision.** The recurrent state is `38.54 MiB` of the iOS ledger in
   F32 and the KV cache `12.00 MiB` (29.4, [ADR-0072](adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)). F16 state or 8-bit KV would free
   memory and move readouts, against an M3 budget the cross-platform
   difference already shows is small (9.675e-03 between macOS and iOS,
   30.2); F16 Gated DeltaNet state carries high drift risk across long
   prompts, so `O07` (removing the retained `25.65 MiB` BLAS buffer) takes
   priority over `O11` ([ADR-0064](adr/0064-architecture-review-hardening.md)).
6. **Fresh against warm.** A fresh process is about 14% slower (34.3); a
   short decode right after the handler starts could move that cost before
   the first item.
7. **Up to 9 Mac / 3 iOS questions.** The template, system message and `State:`
   header are 37 tokens on every item
   ([M-2026-11-24](measurements/2026-11-24-decision-runtime-spike/index.md));
   keeping their immutable prefix state between items is gated fail-closed by
   per-profile `allow_system_prefix_slot: bool` (default `false`; `true` on
   `macos-decision` with `505 MiB` headroom and opt-in for R4 desktop profiles,
   modeled in R2 as optional `PrefixReuseStrategy::SystemPrefix3Slot` where a
   single language-bound GDN `seq_sys` slot plus KV prefix `[0..37)` survive
   inter-item `reset_or_cancel()` while post slots `seq0`/`seq1` and KV
   `[37..n_ctx)` are cleared) and **hard-rejected wherever
   `allow_system_prefix_slot != true`** — including `ios-decision` and
   `macos-cpu-ref` (`PlanReject::SystemPrefixSlotNotAllowed` in
   `verify_profile_policy`),
   where a third Gated DeltaNet slot (`+19.27 MiB`) on iOS would breach the `115 MiB`
   real-load gate and conflict with iOS's 2-slot full-arena reset between items
   ([ADR-0066](adr/0066-three-ios-nine-macos-questions.md),
   [ADR-0085](adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)).

Every technique the engine analyses rate for unpolar, with its reason:
<https://bajor.github.io/open-source-inference-engines/unpolar/>.
Immediately after R2 ships the modular Rust engine before the June 2027 talk,
**Release R3** ([section 38](38-r4-engine-optimization.md),
[ADR-0091](adr/0091-r4-engine-optimization-from-open-source-catalog-and-release-shift.md),
[ADR-0094](adr/0094-r2-autonomous-perf-hillclimbing-guardrails-and-r4-linux-multitrack-factory.md),
[ADR-0095](adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md),
cards `R3-00a`..`R3-08`, gates `OPT-01`, `OPT-GUARD-01`, `DEV-REACH-01`)
dedicates an entire Apple-first release exclusively to systematically
implementing and measuring the prioritized techniques from that catalog
(developed/screened on `linux-opt-host`, authoritatively verified and shipped
on **Apple Mac + iPad only**, zero Windows/Android variants in R3, producing
DSS 2027 evidence), before **Release R4** adds multi-platform Chrome & Firefox
builds and runs the Windows/Linux Vulkan + Android `arm64` CPU optimization
pass (`R4-05`).

**Offline-packed weights [design choice, experiment candidate].** Compare
the existing Q8_0 file with a file whose tensor blocks are arranged for one
candidate CPU kernel ahead of time. Keep quantized values and scales
identical for this comparison. Give the candidate layout an explicit
version and map the bytes read-only. An ordinary GGUF can still run on
the stock backend. Do not select a candidate for a device whose CPU lacks
the required instructions or whose file, measured footprint or readouts
miss the profile limits. Compare it with the direct Q8_0 path of O07 on
the same input and build settings. Record file bytes, load and first use,
sustained p95, peak footprint and MODEL-05 readouts. Prefer O07 if the
packed layout buys no qualifying gain. This study needs no new model
training and does not change the R1 artifact or PERF-08.

## 34.6 Gate G1: patch llama.cpp or write an engine

**Decided by [ADR-0075](adr/0075-r2-before-the-talk-and-one-rust-engine.md)
[design choice, derived from the user requirement of 2026-12-18 UTC].** The program's engine
is the project's own Rust core of track ENG
([ADR-0074](adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md))
on existing ggml kernels, and card ENG-05 removes llama.cpp in R2. Neither
branch below is taken as written: branch A patches llama.cpp, which R2
removes, and branch B is an engine in C beside llama.cpp; ADR-0075 keeps
branch B's idea, an engine of the project's own, in Rust on existing
kernels, replacing llama.cpp. Card O09 records the decision and the numbers that explain it,
in the first week of March 2027, instead of choosing. The branches as they
stood before the decision:

- **Branch A, a patch series on llama.cpp (default).** The inference
  repository keeps a small series of patches on `b12110`, each upstreamable,
  built into the pinned XCFrameworks whose digests the contract records
  (30.2).
- **Branch B, an engine of the project's own.** A forward pass for `pico-t`
  only (embeddings, 18 Gated DeltaNet and 6 attention layers, the final norm
  and the option-code readout) in C with Accelerate, behind `DecisionEngine`
  as a second engine ([ADR-0037](adr/0037-inference-repository.md)
  decision 4), first in `bench/` only.

What the gate's three conditions still do, measured on the **adopted
post-O05/O07/O08 profile** (not raw B0;
[ADR-0064](adr/0064-architecture-review-hardening.md)):

1. **Condition 1, the overhead share.** Of the work outside the matrix
   products and the recurrence (M6), graph build, scheduling, thread start
   and barriers, and copies are the work the Rust core owns above the
   kernels and the first target of card O12; remaining dequantization stays
   with the kernels.
2. **Condition 2, parity.** MODEL-05 compares the Rust engine with
   fixtures frozen from llama.cpp `b12110` on each floor device before
   ENG-05 removes it.
3. **Condition 3, the predicted gain.** Each change to the Rust core
   predicts its gain as `Σ share × (1 − 1 / speedup)` over operation
   groups (34.4 rule 2).

The Rust engine reaches the app only as a DecisionKit release that passes
REL-02 and PERF-11
([ADR-0052](adr/0052-engine-releases-flow-into-the-app.md)), and replaces
llama.cpp in that release (ENG-05).

## 34.7 What the talk shows

**[user requirement, 2026-12-18 UTC; ADR-0074, ADR-0075]** At Data Science
Summit AI Edition (June 2027), the talk's unifying subject is the project's
**modular on-device inference engine** (shared Rust core on existing kernels,
independent selectable tokenizer with Single Vocab Ownership, declarative build
configurator, replacing `llama.cpp`'s model layer in R2):

1. **One decision on `floor-mobile`:** from a post to calibrated option
   probabilities — the prompt, the tokens, the layers, the copied state, and
   the readout of the option codes, with logits taken from the device.
2. **The limits of 34.1 and why they force compile-time modularity:** the
   device limits (`180 MiB` Jetsam / `124 MiB` cap, `70.6–72.5 MiB` Metal
   linkage cost, `14.02 MiB` vocabulary, `25.6 MiB` BLAS scratch) and which
   limit decided each backend, tokenizer, and optimization step.
3. **Measured optimization trajectory & degradation tracking:** the trajectory
   from `B0` to the final state in `M1`, `M2`, and `M3`, every adopted and
   rejected step linked to its record and tracked in `unpolar-performance`
   (which serves as the performance and potential-degradation support
   repository for R1 optimizations and, from R2, for every engine
   configuration (profile, backend, tokenizer, model, device) of the
   device pool,
   `PERF-R2-02` and gate `PERF-13`,
   [ADR-0076](adr/0076-r2-engine-platforms-and-per-configuration-performance-matrix.md)).
4. **Why the project runs its own modular Rust engine on existing kernels:**
   the profile of `llama.cpp` (`B0`, condition 1 of 34.6), the Rust engine's
   measured trajectory from it across pluggable backends and declarative target
   configs ([ADR-0074](adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md),
   [ADR-0075](adr/0075-r2-before-the-talk-and-one-rust-engine.md)).

No number reaches a slide without a measurement record. The demo is recorded
on the device, so the talk does not depend on a live run.
