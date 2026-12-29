---
id: "071e"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: ["071d", "078p", "078b"]
owner_gate: true
status: Planned
---
# 071e. Qualify 4-bit `pico-t Q4_K_M` quality gates and iOS 4-bit inference on `floor-mobile` & admitted >= 8 GB mobile floor

**[user requirement, 2026-12-19 UTC; ADR-0077]** Measure the single-step
BF16-derived `pico-t-Q4_K_M.gguf` (and `Q5_K_M` fallback) against `pico-t-Q8_0.gguf`
and stock macOS `pico` using `decisions benchmark-quant`, qualify 4-bit CPU
inference in `BasalRuntime` (`DecisionKit`) on iOS/iPadOS within every memory
and latency budget, and update `contract/profiles.yaml` for the selected
winner.

## Read first

- [Agent protocol](../agent-protocol.md)
- [ADR-0077](../../adr/0077-r1-post-training-repo-bf16-q4-quantization-and-hf-publication.md) and [ADR-0072](../../adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)
- [Task 071b](071b-picot-quantization-and-vocab-benchmark.md), [Task 071d](071d-bf16-vocab-trim-and-q4-quantization-runpod.md), and [Task 078p](078p-ios-real-load-jetsam-mmap-qualification.md)
- [Device performance budgets](../../29-device-performance.md#293-budgets-and-hard-caps)

## Deliver

1. Run `decisions benchmark-quant` (`071b`) on the Mac against the `071d`
   single-step BF16 outputs (`pico-t-Q4_K_M.gguf`, `pico-t-Q5_K_M.gguf`,
   `pico-t-Q8_0.gguf`) and upstream stock macOS `basal-omni-pico-Q8_0.gguf` on
   the canonical `200–300` post Apache-2.0 PL+EN dataset:
   - Verify tokenizer gates (`pico-t Q8_0` 40k vs stock `pico` 248k):
     `pl_token_inflation_ratio <= 1.25x` and `pl_byte_fallback_rate <= 1.0%`.
   - Enforce pure quantization gates (`Q4_K_M` / `Q5_K_M` vs `pico-t Q8_0` 40k):
     `flip_rate_0_7 <= 2.0%` and `delta_ece <= 0.02` (confirming single-step
     `BF16 -> Q4_K_M` eliminates the `2.92%` flip breach measured on
     double-quantized `Q8_0 -> Q4_K_M` in `unpolar-models-metrics`).
2. Ensure `DecisionKit` (`ModelAdmission`, `BasalRuntime`, `contract/profiles.yaml`)
   cleanly admits and runs **4-bit `Q4_K_M` (and `Q5_K_M`)** GGUF artifacts on
   `ios-decision` CPU ARM64 (`llama.cpp` `b12110`, `GGML_METAL=OFF`, `PERF-08`
   unchanged, zero repacking or copying of mapped weights):
   - Verify `MODEL-01`/`MODEL-03`/`MODEL-04`/`MODEL-05`/`TOK-01` support the
     `Q4_K_M` quantization identifier and its derivation record (`derived_from`
     BF16 `f5984597`).
   - Run the full physical iOS qualification suite (`078` + `078p`) for
     `pico-t-Q4_K_M` (and `Q5_K_M` if needed) inside the real
     `SafariWebExtensionHandler` on `floor-mobile` (`iPad Air M3`) and the
     mandatory **admitted >= 8 GB mobile floor real-load gate (ADR-0085)** (12–15 active Safari tabs,
     20 posts x 3–5 filters):
     - Peak `phys_footprint <= 124 MiB` (`floor-mobile`) and `< 115 MiB`
       (admitted >= 8 GB mobile floor `078p`, 0 Jetsam kills), reporting
       `cap_headroom_mib` and `jetsam_headroom_mib`;
     - Major page faults (`ru_majflt` / `pageins`) compared directly against
       `pico-t Q8_0`;
     - Prefill `p50`/`p95` and sustained 3-question item latency
       (`p95 <= 5,000 ms`, `ADR-0057`), explicitly comparing `Q4_K_M` against
       `pico-t Q8_0` on ARM64 CPU (because host M4 CPU tests showed `Q8_0`
       `dotprod`/`i8mm` slightly faster than `Q4_K_M`: `1,050 ms` vs `1,118 ms`
       p50, and `Q5_K_M` at `1,349 ms` p50 — confirm on physical `floor-mobile`
       that 4-bit CPU latency stays acceptable before switching the iOS default);
     - `MODEL-05` numerical parity (`<= 0.01` vs host CPU reference on the
       exact `Q4_K_M` tuple).
3. Apply the deterministic selection rule (`ADR-0077`, decision 3) and present
   the full comparison table (`Q4_K_M` vs `Q5_K_M` vs `Q8_0`: file MiB,
   `flip_rate_0_7`, `delta_ece`, peak MiB, `ru_majflt`, prefill ms, 3-question
   `p95` ms) to the owner (`owner_gate: true`):
   - Select **`pico-t-Q4_K_M`** if and only if every quality, memory, latency,
     and parity gate passes;
   - Otherwise fall back to **`pico-t-Q5_K_M`** if it passes every gate;
   - Otherwise keep **`pico-t-Q8_0`**.
4. In a reviewed change after owner sign-off, record the winning `ios-decision`
   artifact metadata, measured `engine_peak_mib`, `engine_load_increment_bytes`,
   and citations in `contract/profiles.yaml`, write the dated measurement record
   in `github.com/bajor/unpolar-inference`, publish the new `DecisionKit`
   release tag via `078b`, and publish the advisory `PERF-12` comparison report
   to `github.com/bajor/unpolar-performance`.

## Verification and evidence

- Inline behavioral tests (`071e-bdd`, `@task-071e`, `@REQ-EFFICIENCY`,
  `@REQ-MODEL-CHOICE`, `@REQ-ONE-TRAINING`, `@REQ-BASAL-MODELS`) under
  `make check`.
- Dated physical measurement record comparing `pico-t-Q4_K_M` vs `Q5_K_M` vs
  `Q8_0` on `floor-mobile` and admitted >= 8 GB mobile floor (`078p`), plus `decisions
  benchmark-quant` JSON/Markdown output and owner sign-off note.

## Stop conditions

Never loosen `flip_rate_0_7 <= 2.0%`, `delta_ece <= 0.02`, `124 MiB` /
`< 115 MiB` RAM caps, `5,000 ms` latency, or `PERF-08` zero-Metal enforcement
to force `Q4_K_M` through. If `Q4_K_M` fails a gate, fall back strictly per the
deterministic rule (`Q5_K_M`, then `Q8_0`) and record the exact failure data.

## Acceptance

4-bit `pico-t-Q4_K_M` (or the deterministic fallback) is measured end-to-end on
`floor-mobile` and admitted >= 8 GB mobile floor, owner-approved, recorded in
`contract/profiles.yaml`, and shipped in a green `DecisionKit` release ready
for Hugging Face publication (`071f`).
