---
id: "071b"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: ["071"]
owner_gate: true
status: Done
completed_at: 2026-12-29
completed_commit: "b516d552157f7f1cc7dab420c40be731fe468769"
completed_ref: "https://entire.com/gh/bajor/-/trails/304/changes/unpolar-inference/39"
---
# 071b. Add `pico-t` quantization and Polish vocabulary benchmark harness (`Q8_0` vs `Q5_K_M` vs `Q4_K_M`) and publish winning release

**[design choice; amended 2026-12-19 UTC — owner decisions 1A, 2A, 3B; amended 2026-12-24 UTC — owner decision after `unpolar-models-metrics` benchmark]**
Quantify vocab-trim drift (`pico-t Q8_0` vs macOS `basal-omni-pico Q8_0`) and
pure quantization drift (`Q5_K_M`/`Q4_K_M` vs `pico-t Q8_0`) separately on a
committed Apache-2.0 bilingual PL+EN golden set, enforce authoritative
tokenizer and quantization gates, and publish the single winning `pico-t`
GitHub Release asset before device qualification (`078`)
([ADR-0072](../../adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)).

## Read first

- [Agent protocol](../agent-protocol.md)
- [ADR-0072](../../adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)
- [One training, derived iOS model](../../08-ml-architecture.md#810-one-training-derived-ios-model)
- [MODEL-05 in the gate catalog](../../20-enforcement.md#203-gate-catalog)
- [Golden benchmark schema](../../specs/picot-benchmark-golden.schema.json)
- [Task 071](071-ios-default-derivation.md)

## Deliver

1. Build a reproducible CLI subcommand and test harness in `DecisionKit`
   (`decisions benchmark-quant`, backed by pure metric calculators in a
   non-training benchmark module and wired into `bench/` / `Tests/DecisionKitTests`)
   implementing the **split-reference contract** of
   [picot-benchmark-golden.schema.json](../../specs/picot-benchmark-golden.schema.json)
   (**Option A, 2026-12-19 UTC**):
   - **Reference 1 — Vocab-trim drift (`pico-t Q8_0` 40k vs macOS
     `basal-omni-pico Q8_0` 248k):** measures tokenizer impact
     (`pl_token_inflation_ratio`, `pl_byte_fallback_rate`) and calibration /
     policy drift (`ece_10_bin`, `delta_ece`, `brier_score`, `FilterGate.covers`
     flip rate at `0.5`/`0.7`/`0.85`, `p95_abs_prob_drift`). Hard tokenizer
     gates apply here (`071b` is the single authoritative owner of the
     `<= 1.25x` and `<= 1.0%` gates, updated 2026-12-24 UTC after the corpus-free
     balanced trim measured `1.21x` / `0.00%` within iOS `n_ctx = 1,024` and
     `min_post_token_allowance = 600`), while vocab-trim Flip Rate and `delta_ece`
     are **reported** to the owner for the post-measurement `071`/`071b`
     acceptance decision (never pre-gated at `<= 2.0%` / `<= 0.02`).
   - **Reference 2 — Quantization drift (`pico-t Q5_K_M` / `pico-t Q4_K_M` 40k
     vs `pico-t Q8_0` 40k on the identical 40k tokenizer):** isolates pure weight
     quantization impact and enforces the hard quantization gates (`flip_rate_0_7 <= 2.0%`,
     `delta_ece <= 0.02`). Diagnostic combined drift vs 248k `pico` may be
     included for visibility only and never drives `quantization_gates_passed`.
2. **[user requirement, 2026-12-19 UTC, Option B]** Author and commit directly
   in `github.com/bajor/unpolar-inference` at
   `bench/fixtures/picot-golden-pl-en.jsonl` an original, Apache-2.0-licensed
   dataset of **200–300 realistic PL+EN posts** (with full Polish diacritics
   `ąćęłńóśźż`, informal phrasing/slang, punctuation, and realistic 2–5 answer
   filter questions, `dataset_kind: "author-apache2-200-300"`, 100% reproducible
   in CI and `LIC-01`-clean — zero scraped social posts, zero private user
   data), alongside a compact deterministic synthetic fixture scaffold at
   `bench/fixtures/picot-golden-synthetic-pl-en.jsonl` (`dataset_kind:
   "synthetic-scaffold"`) for fast unit tests. Document both fixtures and the
   exact `decisions benchmark-quant` workflow in `bench/README.md` (never
   committing model weights, `HYG-01`).
3. Compute and export both structured **JSON** (matching
   `picot-benchmark-golden.schema.json`) and a **Markdown summary table** with
   two distinct sections — **Vocab-Trim Drift (`pico-t Q8_0` vs `pico Q8_0` 248k)**
   and **Quantization Drift (`Q5_K_M`/`Q4_K_M` vs `pico-t Q8_0` 40k)** —
   reporting:
   - **Calibration:** 10-bin Expected Calibration Error (`ece_10_bin`,
     `delta_ece` against each section's own reference) and Brier score
     (`brier_score`).
   - **Policy impact:** `FilterGate.covers` Decision Flip Rate
     (`sum(hiding) > threshold`) at thresholds **`0.5`**, **`0.7`**, and
     **`0.85`**, plus **`p95` absolute probability drift**
     (`p95_abs_prob_drift`).
   - **Polish vocabulary trimming impact (Reference 1):** Token Inflation Ratio
     (`tokens(pico-t) / tokens(pico)`) and UTF-8 byte-fallback rate on Polish
     samples (`pl_token_inflation_ratio`, `pl_byte_fallback_rate`).
4. Enforce hard pass/fail gate thresholds in code (non-zero exit on any breach
   of the applicable section):
   - **Vocab-trim tokenizer gates (`pico-t Q8_0` vs `pico Q8_0` 248k):**
     - `pl_token_inflation_ratio <= 1.25` (`<= 1.25x`, keeping 1,200-char Polish posts within `min_post_token_allowance = 600` and `n_ctx = 1,024`)
     - `pl_byte_fallback_rate <= 0.01` (`<= 1.0%`)
     - (`drift_vs_pico_248k.flip_rate_0_7` and `drift_vs_pico_248k.delta_ece`
       are reported for owner review and never cause a pre-measurement hard fail.)
   - **Quantization gates (`Q5_K_M` / `Q4_K_M` vs `pico-t Q8_0` 40k):**
     - `drift_vs_picot_q8.flip_rate_0_7 <= 0.02` (`<= 2.0%` at threshold `0.7`)
     - `drift_vs_picot_q8.delta_ece <= 0.02`
5. **[user requirement, 2026-12-19 UTC, Option A; amended 2026-12-24 UTC — post-benchmark publication]**
   After `decisions benchmark-quant` passes on
   `bench/fixtures/picot-golden-pl-en.jsonl` and the owner confirms the reported
   vocab-trim drift and winning `pico-t` variant — defaulting to **`pico-t
   balanced Q8_0`** (`548.96 MiB <= 572 MiB` cap, zero quantization drift,
   fastest ARM64 CPU prefill via `dotprod`/`i8mm`), treating `Q5_K_M` (`375 MiB`)
   strictly as an optional app-bundle trade-off only if slower CPU latency stays
   within `5,000 ms`, and excluding double-quantized `Q8_0 -> Q4_K_M` (4-bit
   waits for single-step `BF16 -> Q4_K_M` in `071d`/`071e`, [ADR-0077](../../adr/0077-r1-post-training-repo-bf16-q4-quantization-and-hf-publication.md)) — publish **that single winning variant** (`pico-t-<quant>.gguf`,
   `pico-t-tokenizer.json`, `pico-t-derivation-record.prequal.json`, and
   canonical `CALIBRATION.gguf.json` from `Remek/basal-omni-pico-GGUF` `f13a8cd5`
   alongside upstream `basal.json`, `chat_template.jinja`, `CALIBRATION.json`
   from `Remek/basal-omni-pico` `f5984597`) as an immutable GitHub Release asset
   (`<= 2 GB`) in `github.com/bajor/unpolar-inference` under tag
   `picot-<base-rev>-<recipe-short-sha>-r1` (zero Hugging Face upload in R1,
   [ADR-0067](../../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md))
   for downstream `078` and `071a`.
6. Keep `DecisionEngine`, `InferencePort`, and `ModelAdmission` unchanged and
   strictly policy-free (`PURE-01`, `DEP-01`), and keep R1 strictly
   inference-only (`ADR-0055` — zero fine-tuning or training code).

## Verification and evidence

- Host unit/behavioral tests: `make check` (`swift test -Xswiftc -warnings-as-errors`)
  covering inline spec [071b-bdd](071b-bdd-picot-quantization-and-vocab-benchmark.md).
- Real-model benchmark run on `floor-mac` against the committed Apache-2.0
  200–300 post dataset:
  `swift run decisions benchmark-quant --pico-reference <pico-q8.gguf> --picot-q8 <pico-t-q8.gguf> --quant-variants Q5_K_M=<...>,Q4_K_M=<...> --dataset bench/fixtures/picot-golden-pl-en.jsonl --out-json <dir>/report.json --out-md <dir>/report.md`.
- Immutable GitHub Release asset URL (`picot-<base-rev>-<recipe-short-sha>-r1`)
  and verified SHA-256 digests recorded in the handoff after owner sign-off.

## Stop conditions

Do not relax any of the four hard thresholds (`<= 1.25x` PL token inflation and
`<= 1.0%` PL byte-fallback on vocab trim; `<= 2.0%` flip at `0.7` and `<= 0.02`
Delta ECE on quantization vs `pico-t Q8_0`), and do not publish a GitHub
Release tag before the benchmark passes and the owner confirms the winning
variant and vocab-trim drift. If `pico-t Q8_0` fails the `<= 1.25x` / `<= 1.0%`
tokenizer gates on `bench/fixtures/picot-golden-pl-en.jsonl`, record the full
evidence and `STOP` for an owner decision before publishing or advancing to
`078`. If `Q5_K_M` and `Q4_K_M` fail quantization gates while `pico-t Q8_0`
passes tokenizer gates and owner review, proceed with `pico-t Q8_0` (no `STOP`
needed for rejected lower quants).

## Acceptance

`decisions benchmark-quant` reproducibly evaluates vocab-trim drift
(`pico-t Q8_0` vs `pico Q8_0` 248k) separately from quantization drift
(`Q5_K_M`/`Q4_K_M` vs `pico-t Q8_0` 40k) on the committed Apache-2.0 200–300
post PL+EN dataset (`bench/fixtures/picot-golden-pl-en.jsonl`), exports valid
JSON + Markdown tables, enforces the split gates in code, and publishes the
single owner-confirmed winning `pico-t` GitHub Release asset for `078`/`071a`.
