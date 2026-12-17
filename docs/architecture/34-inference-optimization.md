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
| Repeatability, from R2 | Zero probability-bit or decision changes for the same input/model/configuration on one qualified device; [section 35](35-deterministic-inference.md) | DEC-03, [ADR-0061](adr/0061-deterministic-inference-in-r2.md) | Session-history-dependent readouts; using MODEL-05's tolerance for repeated-run variation |
| Weights | Q8_0, mapped read-only, never repacked or copied | PERF-08, MODEL-04 | Lower-bit quantization, repacked layouts |
| Compute on iPhone and iPad | CPU only: Metal is not linked | [30.2](30-inference-placement.md#302-shared-design), PERF-08 | GPU and Neural Engine kernels on iOS |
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

**B0 [design choice]** is card 078's qualifying run: the production
`BasalRuntime` on the stock llama.cpp `b12110` build of 30.2, in a real Safari
extension handler, on the required floor devices (`floor-mobile` — iPad or
iPhone, [ADR-0065](adr/0065-single-mobile-floor-device.md) — plus `floor-mac`),
three fresh processes per shape. Every experiment is compared with B0, or with
the last adopted state when that is named, and M3 against the stock
engine (or PyTorch/CPU FP32 reference for `O07` non-BLAS checks).

Until card 078 runs, the references are the active required `floor-ipad` (`iPad Air M3`) handler and `floor-mac` (`Mac16,12`) Metal runs from [M-2026-12-09](measurements/2026-12-09-review-measurements/index.md) alongside the earlier optional `floor-iphone` app-process rows ([M-2026-11-27](measurements/2026-11-27-floor-iphone/index.md)) **[measured]**:
- Active `floor-ipad` (`33.4` real Safari handler, `pico-t` `n_ubatch=64`, `s256`): `107.89 MiB` peak (`cap_headroom_mib = 16.11 MiB`, `jetsam_headroom_mib = 72.11 MiB`), `967.1 ms` prefill, `192.5 ms` median per question, `~1,545 ms` for 3 questions.
- Active `floor-mac` (`Mac16,12` M4 Metal `n_gpu_layers=-1`, `u128`, `s256`): `224.9 MiB` peak (`cap_headroom_mib = 505.1 MiB` under `730 MiB` XPC service cap), `337.1 ms` for 3 questions (`~47 ms` marginal per question, `~620–720 ms` for 9 questions).
- Optional `floor-iphone` app-process rows (qualify nothing):

| Shape on the floor iPhone (`pico-t`, `n_ctx` 1,024) | Item time | Peak |
|---|---:|---:|
| State of 256 tokens, 1 question, `n_ubatch` 64 | 1,339 ms | 118.69 MB |
| Same, `n_ubatch` 128 | 1,267 ms | 127.31 MB |
| State of 256 tokens, 10 questions, `n_ubatch` 64 | 3,656 ms | 118.98 MB |
| Same, `n_ubatch` 128 | 3,173 ms | 127.67 MB |
| 10 questions, three fresh processes, `n_ubatch` 64 | 4,170 to 4,400 ms | 118.88 to 118.93 MB |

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
  1,267 ms) for 8.6 MB of peak. The 13% quoted elsewhere is the ten-question
  shape, which iPhone and iPad no longer run since ADR-0045 (up to 3 questions
  since ADR-0066).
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
   FP32 reference generated in `O07` / `unpolar-training` for non-BLAS Q8_0
   kernels).
   The gates below enforce the limits; the adoption itself is recorded in the experiment's
   measurement record with the owner's name for the decision.
5. **One record per experiment.** A dated measurement record in the inference
   repository (33.1 rule 5). Advisory/weekly performance reports are published to
   `unpolar-performance` (PERF-12), and the progress page lists the
   step with its M1, M2 and M3.
6. **A rejected change keeps its record [guidance].** Why a technique did not
   help is a result the talk can show.

Gates that guard every step, with no new gate: PERF-11 (`main`, `perf/*`,
`bump/*`, nightly and release device-lab runs of the inference repository
measured on the floor devices against its contract; host-safe local `pre-push`),
PERF-08 (the envelope), PERF-03 (the ledger), MODEL-05 (drift against the
reference), BUDGET-03 (values cite records) and PERF-12 (advisory/weekly
reports). Rules 2 and 6 are guidance only.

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
5. **State precision.** The recurrent state is 40.4 MB of the iOS ledger in
   F32 and the KV cache 12.6 MB (29.4). F16 state or 8-bit KV would free
   memory and move readouts, against an M3 budget the cross-platform
   difference already shows is small (9.675e-03 between macOS and iOS,
   30.2); F16 Gated DeltaNet state carries high drift risk across long
   prompts, so `O07` (removing the retained 26.9 MB BLAS buffer) takes
   priority over `O11` ([ADR-0064](adr/0064-architecture-review-hardening.md)).
   Cards `O05` to `O12` each record whether their change alters repeated-run
   bit repeatability so R1 optimizations do not silently regress R2 `DEC-03`.
6. **Fresh against warm.** A fresh process is about 14% slower (34.3); a
   short decode right after the handler starts could move that cost before
   the first item.
7. **Up to 9 Mac / 3 iOS questions.** The template, system message and `State:`
   header are 37 tokens on every item
   ([M-2026-11-24](measurements/2026-11-24-decision-runtime-spike/index.md));
   keeping their state between items saves them across up to 3 mobile / 9 Mac
   questions ([ADR-0066](adr/0066-three-ios-nine-macos-questions.md)).

Every technique the engine analyses rate for unpolar, with its reason:
<https://bajor.github.io/open-source-inference-engines/unpolar/>.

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

**[design choice]** After the profile, the bound analysis and the first
patches (cards O01 to O08), card O09 decides how the rest of the program
works, in the first week of March 2027.

- **Branch A, a patch series on llama.cpp (default).** The inference
  repository keeps a small series of patches on `b12110`, each upstreamable,
  built into the pinned XCFrameworks whose digests the contract records
  (30.2).
- **Branch B, an engine of the project's own.** A forward pass for `pico-t`
  only (embeddings, 18 Gated DeltaNet and 6 attention layers, the final norm
  and the option-code readout) in C with Accelerate, behind `DecisionEngine`
  as a second engine ([ADR-0037](adr/0037-inference-repository.md)
  decision 4), first in `bench/` only.

Branch B is chosen only when all three hold, with Condition 1 measured on
the **adopted post-O05/O07/O08 Branch A profile** (not raw B0, so overhead
Branch A already eliminated such as BLAS F32 dequantization is not
double-counted; [ADR-0064](adr/0064-architecture-review-hardening.md)):

1. Work outside the matrix products and the recurrence (graph build,
   scheduling, thread start and barriers, copies and remaining
   dequantization) is at least 30% of the adopted Branch A item time (M6).
2. A one-layer prototype matches llama.cpp's output for that layer, and its
   readouts stay within 0.01 when that layer is swapped into the stock
   engine.
3. Branch B's predicted gain exceeds branch A's by at least 20% of item time,
   each predicted from the profile as the sum over operation groups of
   `share × (1 − 1 / speedup)`.

The owner decides; the record states the inputs. Either branch reaches the
app only as a DecisionKit release that passes REL-02 and PERF-11
([ADR-0052](adr/0052-engine-releases-flow-into-the-app.md)).

## 34.7 What the talk shows

1. One decision on `floor-mobile`, from a post to a probability: the
   prompt, the tokens, the layers, the copied state and the readout of the
   option codes, with logits taken from the device.
2. The limits of 34.1 and the one that decided each step.
3. The trajectory from B0 to the final state in M1, M2 and M3, every adopted
   and every rejected step, each linked to its record.
4. Gate G1: which branch, and the numbers behind it.

No number reaches a slide without a measurement record. The demo is recorded
on the device, so the talk does not depend on a live run.
