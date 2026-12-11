---
type: Research
status: Applied to sections 29 and 30 on 2026-11-11
---
# Research: local inference profiles for iOS and macOS (2026-11-11)

Working record from independent research agents, reconciled by the
coordinator. Applied in sections 8.9, 29 and 30; this record keeps the detail. Tags: **[V]** checked at
the source, **[E]** estimate, **[U]** unknown. MB = 10^6 bytes.

## 1. What the memory probe measured

Source: [measurement M-2026-11-10](../measurements/2026-11-10-extension-memory-probe/index.md),
audited independently against its code and raw evidence.

- Dirty anonymous memory (`mmap` plus `arc4random_buf`) inside the
  `SafariWebExtensionHandler` appex, read with `TASK_VM_INFO.phys_footprint`.
  No ML runtime was linked: only SafariServices, Foundation, CoreFoundation,
  libobjc, libSystem.
- iPhone Air (iOS 27.2): 4 ramps (the report lists 3) and iPad Air M3 (iPadOS
  26.6.2): 3 ramps, all end after step 44 (176 MiB allocated, 178.44 to 178.64
  MiB footprint), each followed by a new PID. No jetsam report. A memory kill is
  the most likely cause by elimination, not proven. If the kill is immediate,
  the limit lies between about 178.6 and 182.4 MiB on both devices; a common
  limit is not proven (different OS versions, 4 MiB step).
- Mac (MacBook Air M4, 16 GiB, macOS 26.5.2): every ramp reached the probe's
  2 GiB cap; the ceiling is unknown and at least about 2,152 MB.
- Not measured: file-mapped weights, Metal and Neural Engine memory, model
  load, lifetime with a resident model, background or locked states,
  distribution signing.
- Next probe: log `limit_bytes_remaining` and `ledger_phys_footprint_peak` from
  `task_vm_info` **[V]** ([xnu task_info.h](https://github.com/apple-oss-distributions/xnu/blob/main/osfmk/mach/task_info.h)),
  plus the `ledger_tag_neural_*` fields **[V]**, with 64 KiB steps near the
  boundary and console capture of the kill reason.

## 2. iOS profile (recommendation, not measured)

- Generative LMs: no Polish-capable model fits. SmolLM2-135M is English only;
  Qwen3-0.6B Q8_0 is 639 MB; Gemma 3 270M needs vocabulary trimming and carries
  Gemma Terms derivative restrictions.
- Primary: `intfloat/multilingual-e5-small` (MIT **[V]**, lists Polish **[V]**,
  117.65M params of which about 96M are the 250k-token embedding table),
  trimmed to about 40k Polish and English tokens (about 37M params **[E]**),
  int8 transformer plus 4-bit embedding table, about 29 MB **[E]**, Core ML
  `mlprogram`, six-output multi-label head. Evaluate the `sdadas/mmlw-e5-small`
  initialization for Polish.
- Fallback: the same artifact on CPU only, batch 1, 128 tokens.
- Proposed hard caps **[E]**: compiled model artifact at most 32 MB; resident
  weight bytes after load at most 35 MB; peak handler footprint at most 130 MB
  (0.70 of 187.1 MB, because 3 GB devices such as iPhone SE 2 are unmeasured);
  design target 100 MB. Basis: fixed costs about 60 MB (handler 10, runtime 20
  **[U]**, tokenizer 5, activations 20, headroom 5) and weights possibly counted
  twice (heap copy plus Neural Engine copy).
- Reported, not yet verified by the coordinator (Apple pages did not render to
  the fetch tool): iOS 27 release notes attribute Neural Engine memory to the
  calling process and restrict Neural Engine access for background processes;
  MetricKit `MemoryExceptionDiagnostic` covers app extensions in iOS 27. These
  must be checked in the release notes before section 30 relies on them.
- Core AI requires iOS 27; the iPad test device runs iPadOS 26, so Core ML is
  the runtime until the deployment target reaches 27.

## 3. macOS profile (recommendation, not measured)

- Verified basal inventory: 50 repositories under `Remek`, all Apache-2.0 in
  their metadata. Smallest: `basal-omni-pico` Q8_0 GGUF, 811,843,104 bytes,
  base Qwen3.5-0.8B, Polish and English **[V]**
  ([files](https://huggingface.co/Remek/basal-omni-pico-GGUF/tree/main)).
  `basal-2.0-mini` Q5_K_M 1,168.1 MB, Q8_0 1,699.6 MB, MLX 8-bit 1,789.3 MB
  **[V]**. No Swift, Core ML or ONNX path; the prompt contract (FORMAT2) has
  published test vectors.
- Primary: pico Q8_0 on a pinned llama.cpp XCFramework, in the handler.
  Estimated peak 1,020 to 1,380 MB at `n_ctx` 2,048 with outputs reserved for
  at most 8 sequences **[E]**; latency 0.5 to 1.5 s per comment on a MacBook
  Air M4, 3 to 9 s on Intel CPUs **[E]**.
- Caps **[E]**: artifact 900 MB, peak 1,200 MB, sized for an 8 GB Mac with
  Safari open.
- Fallback: the iOS encoder through Core ML.
- License risk: basal 4.5B descends from a Bielik base initialized from
  Qwen2.5-3B, which is non-commercial.

## 4. Custom categories

- iOS: topical categories are realistic with embedding prototypes from the same
  encoder (about 1.5 KB per prototype) or tiny heads (1.5 to 50 KB) trained
  off-device and synced. New subjective rhetoric categories are not realistic
  zero-shot on iOS.
- Mac: zero-shot user criteria with a larger decision model are plausible
  (basal decision API), with abstention and a short calibration step.
- A category that targets one political side is a topic filter and must be
  labeled as such.

## 5. Task fit and evaluation (summary)

- Well-grounded dimensions: us-vs-them, dehumanization, fearmongering. Weak or
  not rhetoric: rage bait, spam, promotion.
- Fine-tuned small encoders beat zero-shot LLMs on these classification tasks;
  teacher labels must be validated against human labels per task.
- Licenses: corrected on 2026-11-11 in the
  [commercial-use register](../14-licensing-strategy.md#commercial-use-register).
  POLAR's LICENSE file is CC BY-NC-SA 4.0 (its README says CC BY); the Polish
  Cyberbullying authors cannot release tweet text; basal-2.0 models fall under
  Bielik's terms, which forbid processing personal data.
- False positives: quotations and counter-speech are the main documented
  failure; Multilingual HateCheck has 3,815 Polish cases (CC BY 4.0) but no
  political or satire cases.
- Evaluation: per dimension and language, at least 250 adjudicated positives,
  250 hard negatives and 2,000 random items; three annotators plus adjudicator;
  precision, recall, PR-AUC, calibration, abstention, slice false-positive
  rates, party-swap flip rate; same report keyed by model artifact hash with
  p50/p95 latency and peak footprint per device.

## 6. Status

Superseded in part on 2026-11-11 by
[M-2026-11-11](../measurements/2026-11-11-extension-model-load/index.md): the
mobile limit is 188.7 MB; mapped weights cost under 0.5 MB; the macOS peak cap
is 730 MB, not 1,200 MB; pico's measured Mac peak is 248 to 414 MB, not
1,020 to 1,380 MB; `os_proc_available_memory()` works in the extension.
Sections 29 and 30 hold the current values.

Superseded in part on 2026-11-11 by [ADR-0025](../adr/0025-one-training-derived-ios-model.md):
the iOS model is derived from the trained Mac model, so section 4's iOS
prototypes and separately trained heads are replaced by head-only derivation
([section 8.10](../08-ml-architecture.md#810-one-training-derived-ios-model)).

Applied on 2026-11-11: two profiles (section 30, ADR-0022); device coverage and
caps (section 29, ADR-0023, superseding ADR-0021); performance as a core
principle (ADR-0024, gates MODEL-01 to MODEL-03 and PERF-01 to PERF-07);
evaluation plan (section 8.9). Verified by the coordinator against Apple's
iOS 27 release notes: background Neural Engine restriction, Neural Engine
memory attribution, MetricKit memory diagnostics for app extensions.
