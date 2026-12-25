---
type: ADR
status: Accepted
amends: "ADR-0036 (names the standalone repository github.com/bajor/unpolar-post-training and starts it in late R1 for weight-preserving post-training), ADR-0050 (uses ops/runpod/ in late R1 for deterministic BF16->Q4_K_M/Q5_K_M/Q8_0 quantization and vocab trimming on RunPod), ADR-0055 (permits weight-preserving post-training — vocab trim and BF16->4-bit quantization — in late R1 while keeping fine-tuning/training in R2/R3), ADR-0067 (permits public Hugging Face publication in R1 for derived pico-t Q4_K_M/trimmed-vocab artifacts), ADR-0072 (adds a late-R1 BF16->Q4_K_M single-step quantization, RunPod, 4-bit iOS qualification, and Hugging Face publication track 071c–071g)"
---
# ADR-0077: Late-R1 `unpolar-post-training` repository, single-step BF16-to-`Q4_K_M` quantization on RunPod, 4-bit iOS inference, and R1 Hugging Face publication

## Context

On 2026-12-19 UTC, following the iPad review of the `071b` benchmark and
quantization analysis, the owner made four linked architectural decisions for
late R1:

1. **Avoid double quantization and target 4-bit iOS inference (`Q4_K_M`).**
   Stock `basal-omni-pico` (`Remek/basal-omni-pico-GGUF` `f13a8cd5`) ships as a
   `Q8_0` GGUF (`774.23 MiB`, `248,320` tokens). Trimming its vocabulary to
   `40,000` tokens in `Q8_0` (`pico-t Q8_0`, `548.95 MiB`) fits the `572 MiB`
   iOS artifact cap with `23.05 MiB` headroom, while requantizing `Q8_0` down to
   `Q4_K_M` introduces a second rounding error (*double quantization*). Starting
   instead from upstream full-precision **BF16 safetensors**
   (`Remek/basal-omni-pico` `f5984597`, Apache-2.0), trimming the vocabulary to
   `40,000` balanced EN+PL tokens, and quantizing once to `Q4_K_M` (alongside
   `Q5_K_M` and `Q8_0` references) removes double quantization and shrinks the
   iOS GGUF to roughly `~300–350 MiB` **[assumption: exact byte count to be
   measured in `071d`]** — cutting app bundle size and `mmap` page-cache
   pressure (`ru_majflt`) on admitted >= 8 GB mobile floor devices if `Q4_K_M` passes all quality and
   device gates.
2. **Create the standalone post-training repository in R1 (`github.com/bajor/unpolar-post-training`).**
   Earlier decisions ([ADR-0036](0036-separate-training-repository.md),
   [ADR-0055](0055-inference-only-until-dss-2027.md)) deferred creation of the
   separate training repository (previously named `unpolar-training`) to R2+.
   Because BF16 safetensors conversion, BPE vocabulary surgery, single-step
   16-to-4-bit quantization on RunPod, and Hugging Face model publication are
   all **post-training** operations (and share the exact Python/RunPod/HF
   toolchain that R2/R3 fine-tuning will use), keeping them out of Swift-only
   `unpolar-inference` prevents Python/PyTorch/GGUF-conversion sprawl inside
   `DecisionKit`.
3. **Run the BF16-to-`Q4_K_M` conversion and vocabulary trim on `runpod.com`.**
   Executing the deterministic pipeline under the `ops/runpod/` runner rules of
   [ADR-0050](0050-runpod-training-and-device-tests.md) (`RUN-01`: locked image
   digest, allowlisted env, zero write credentials on pods, strict GPU/CPU-hour
   budget, mandatory pod termination in every outcome, ledger row) exercises the
   reproducible Linux workflow in late R1 without waiting for R2 training.
4. **Publish the derived R1 `pico-t` (`Q4_K_M` + trimmed vocabulary) on Hugging Face.**
   [ADR-0067](0067-live-architecture-orchestrator-and-pre-r1-hardening.md)
   earlier prohibited Hugging Face uploads in R1 because R1 trained no weights.
   The owner reversed that restriction on 2026-12-19 UTC for the derived R1
   `pico-t` artifacts (`Q4_K_M` + trimmed vocabulary): publishing them openly on
   Hugging Face (from the Mac, with Apache-2.0 license, upstream attribution,
   derivation record, and benchmark numbers) lets the R1 iOS app pin public
   reproducible artifacts directly and lets the project website link them.

## Decision

**[user requirement, 2026-12-19 UTC; design choice where marked]**

1. **Canonical repository name and R1 activation: `github.com/bajor/unpolar-post-training`.**
   - The standalone repository previously referenced as `unpolar-training` is
     canonically named **`github.com/bajor/unpolar-post-training`** (public,
     Apache-2.0, Entire Trails on `gh/bajor`). Historical ADRs and deferred R2
     cards keep their existing text for provenance while referring operationally
     to `github.com/bajor/unpolar-post-training`.
   - Creation moves into **late R1** (card
     [071c](../r1-delivery/tasks/071c-post-training-repository-and-runpod-runner.md),
     `owner_gate: true`) so it never blocks core R1 app/engine bring-up
     (`069`–`079`).
   - **Strict R1 scope boundary preserved (`ADR-0055`, `ADR-0071`):** in R1,
     `unpolar-post-training` performs **weight-preserving post-training only**
     (deterministic BPE vocabulary trimming and single-step BF16 ->
     `Q4_K_M`/`Q5_K_M`/`Q8_0` quantization, plus public Hugging Face upload from
     the Mac). Zero fine-tuning, zero gradient updates, zero LoRA/SFT training,
     zero user-data collection, and zero `scrub`/`cluster`/`train`/`measure`
     commands enter R1; those remain in R2 Free / R3 Premium.
   - The author-written Apache-2.0 bilingual PL+EN evaluation corpus
     (`200–300` realistic posts, `LIC-01`-clean) has its canonical home in
     `github.com/bajor/unpolar-post-training` once `071c` lands (consumed by
     `unpolar-inference` `decisions benchmark-quant` at a pinned digest so the
     single-source rule holds without duplicating divergent copies).
2. **Single-step BF16 -> `Q4_K_M` quantization and 40k vocab trim on `runpod.com` (`071d`).**
   - Card [071d](../r1-delivery/tasks/071d-bf16-vocab-trim-and-q4-quantization-runpod.md)
     implements the deterministic pipeline starting from upstream BF16
     safetensors (`Remek/basal-omni-pico` `f5984597`, Apache-2.0):
     1. Apply the balanced EN+PL BPE-merge-closed vocabulary trim (`248,320` ->
        `40,000` tokens, [section 8.10](../08-ml-architecture.md#810-one-training-derived-ios-model))
        directly on full-precision BF16/F16 weights (slicing `token_embd.weight`
        and tied/untied output rows cleanly with zero prior quantization loss).
     2. Quantize once from the trimmed BF16/F16 GGUF into **`Q4_K_M`**,
        **`Q5_K_M`**, and **`Q8_0`** via pinned `llama-quantize` (`llama.cpp`
        `b12110`) with optional importance-matrix (`imatrix`) evaluation strictly
        from `LIC-01`-approved public text only (never user data, never private
        corpora).
     3. Run reproducibly through `ops/runpod/` on `runpod.com` under
        [ADR-0050](0050-runpod-training-and-device-tests.md) safeguards: pinned
        container image digest (`ops/runpod/image.lock.json`), allowlisted env
        (zero Hugging Face write tokens on pods), explicit runtime/cost budget,
        automatic pod termination in every outcome, and ledger recording; pull
        resulting GGUFs and SHA-256 digests back to the Mac.
3. **Late-R1 4-bit iOS qualification and selection rule (`071e`).**
   - Card [071e](../r1-delivery/tasks/071e-ios-4bit-quant-and-runtime-qualification.md)
     runs `decisions benchmark-quant` (`071b`) on the Mac against the `071d`
     artifacts and qualifies **4-bit `Q4_K_M` iOS inference** inside
     `BasalRuntime` (`DecisionKit`, `llama.cpp` CPU ARM64, zero Metal `PERF-08`)
     on physical `floor-mobile` (`iPad Air M3`) and the tightest admitted `>= 8 GB` mobile floor (`ADR-0085`)
     real-load gate (`078p`).
   - **Hard selection gate [design choice; amended 2026-12-24 UTC]:**
     `pico-t-Q4_K_M` (produced strictly single-step from `BF16` — never by
     requantizing `Q8_0`, which failed `Flip@0.70 = 2.92% > 2.0%` in the
     2026-12-24 `unpolar-models-metrics` benchmark) becomes the shipped R1 iOS
     default **if and only if** it simultaneously passes:
     - Vocab-trim tokenizer gates (`pico-t Q8_0` 40k vs stock `pico Q8_0` 248k):
       `pl_token_inflation_ratio <= 1.25x` and `pl_byte_fallback_rate <= 1.0%`;
     - Pure quantization gates (`pico-t Q4_K_M` vs `pico-t Q8_0` 40k):
       `flip_rate_0_7 <= 2.0%` and `delta_ece <= 0.02`;
     - Device budgets: file `<= 572 MiB`, peak `phys_footprint <= 124 MiB`
       (`floor-mobile`) and `< 115 MiB` (admitted >= 8 GB mobile floor real-load `078p`, 0 Jetsam
       kills), sustained 3-question `p95 <= 5,000 ms` with explicit ARM64 CPU
       latency comparison against `pico-t Q8_0` (confirming 4-bit CPU prefill
       does not regress noticeably against `Q8_0` `dotprod`/`i8mm` kernels on
       physical `floor-mobile`), and `MODEL-05` runtime parity on the qualified
       `Q4_K_M` artifact.
   - **Deterministic fallback:** if `Q4_K_M` breaches any gate, `071e` evaluates
     `Q5_K_M` under the identical gates, and falls back to `pico-t Q8_0` if both
     4-bit and 5-bit fail — never loosening any gate threshold (`owner_gate`
     confirms the selected winner).
4. **R1 Hugging Face publication from the Mac and iOS bundle switch (`071f`, `071g`).**
   - Card [071f](../r1-delivery/tasks/071f-publish-r1-picot-q4-huggingface.md)
     (`owner_gate: true`) uploads the qualified R1 `pico-t` artifact(s) (`Q4_K_M`
     winner plus any owner-approved comparison files, tokenizer, derivation
     record, calibration bundle, and full Apache-2.0 Model Card with upstream
     `Remek/basal-omni-pico` and `Qwen3.5-0.8B-Base` attribution, SHA-256 table,
     and `071b`/`071e` metrics) to a public Hugging Face repository owned by the
     owner, strictly from the Mac (`ops/publish-hf`, zero write credentials on
     pods), and verifies anonymous HTTPS download parity.
   - Card [071g](../r1-delivery/tasks/071g-bundle-ios-4bit-picot-from-huggingface.md)
     updates `github.com/bajor/unpolar` (`perf/bundled-models.lock.json`,
     `UnpolarBundledModel.framework`, `MODEL-02`, Acknowledgements `LIC-01`, and
     `unpolar-website` license/model links `WEB-01`) to ship the pinned
     Hugging Face 4-bit `pico-t` on iOS/iPadOS (while macOS keeps stock
     `basal-omni-pico-Q8_0`), re-runs app-level `floor-mobile` verification, and
     feeds into final release-scope validation (`063` -> `064` -> `065`).

## Consequences

- Early and mid-R1 (`069` -> `071` -> `071b` -> `078` -> `078p` -> `071a` ->
  `072a` -> `079`) stay unblocked on the baseline `pico-t Q8_0` path; the
  RunPod / BF16->`Q4_K_M` / Hugging Face track (`071c`–`071g`) lands cleanly
  at the end of R1 before sealed release validation (`063`).
- `unpolar-inference` stays focused on the Swift/C++ inference engine
  (`DecisionKit`), while `unpolar-post-training` owns Python model conversion,
  vocabulary surgery, quantization, RunPod orchestration, and Hugging Face
  publication from R1 onward (and seamlessly gains R2/R3 fine-tuning commands
  without creating a second repository).
- Shipping a qualified `Q4_K_M` `pico-t` on iOS is expected to reduce the
  bundled iOS model size by roughly `~200–250 MiB` **[assumption: to be measured
  in `071d`]** and cut `mmap` page-in pressure (`ru_majflt`) on admitted >= 8 GB mobile floor devices,
  while strict `flip_rate_0_7 <= 2.0%` and `delta_ece <= 0.02` gates prevent
  silent quality loss.
- Sibling `github.com/bajor/unpolar-performance` must be refreshed via
  `refresh-limits` to document the late-R1 `Q4_K_M` track, `unpolar-post-training`,
  and Hugging Face publication after merging to `main`.

## Verification

- Architecture DAG, link, spec, and R1-wall gates:
  `verify_architecture.py all` and `next_ticket.py --check`.
- Late-R1 delivery cards: `071c`, `071d`, `071e`, `071f`, `071g` and their
  inline `-bdd` specs, joining `063` before `064` and `065`.
- Performance-page parity: `verify_performance_sync.py all` after updating
  `github.com/bajor/unpolar-performance`.
