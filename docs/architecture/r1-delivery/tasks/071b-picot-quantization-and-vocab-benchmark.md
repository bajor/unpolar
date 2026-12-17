---
id: "071b"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: ["071"]
owner_gate: true
status: Planned
---
# 071b. Add `pico-t` quantization and Polish vocabulary benchmark harness (`Q8_0` vs `Q5_K_M` vs `Q4_K_M`)

**[design choice]** Quantify calibration drift, `FilterGate.covers` policy flip
rate, and Polish vocabulary trimming impact across `pico-t` quantization
variants before committing the iOS default to device qualification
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
   evaluating `pico-t` quantized variants (**`Q8_0`**, **`Q5_K_M`**,
   **`Q4_K_M`**) against the macOS `basal-omni-pico` (`Q8_0`) reference on a
   bilingual PL/EN golden evaluation set conforming to
   [picot-benchmark-golden.schema.json](../../specs/picot-benchmark-golden.schema.json).
2. Scaffold a deterministic synthetic PL+EN golden fixture dataset in
   `bench/fixtures/picot-golden-synthetic-pl-en.jsonl` for offline/CI tests,
   and document in `bench/README.md` the exact drop-in path
   `bench/fixtures/picot-golden-pl-en.jsonl` (gitignored if private/licensed
   outside `LIC-01`, never committing weights) for the real 200–300 post PL+EN
   evaluation set.
3. Compute and export both structured **JSON** (matching
   `picot-benchmark-golden.schema.json`) and a **Markdown summary table** with:
   - **Calibration:** 10-bin Expected Calibration Error (`ece_10_bin`,
     `delta_ece` vs. macOS `Q8_0` reference) and Brier score (`brier_score`).
   - **Policy impact:** `FilterGate.covers` Decision Flip Rate (`sum(hiding) > threshold`)
     at thresholds **`0.5`**, **`0.7`**, and **`0.85`**, plus **`p95` absolute
     probability drift** (`p95_abs_prob_drift`).
   - **Polish vocabulary trimming impact:** Token Inflation Ratio
     (`tokens(pico-t) / tokens(pico)`) and UTF-8 byte-fallback rate on Polish
     samples (`pl_token_inflation_ratio`, `pl_byte_fallback_rate`).
4. Enforce hard pass/fail gate thresholds in code (non-zero exit on any breach):
   - `flip_rate_0_7 <= 0.02` (`<= 2.0%` at threshold `0.7`)
   - `delta_ece <= 0.02`
   - `pl_token_inflation_ratio <= 1.15` (`<= 1.15x`)
   - `pl_byte_fallback_rate <= 0.05` (`<= 5.0%`)
5. Keep `DecisionEngine`, `InferencePort`, and `ModelAdmission` unchanged and
   strictly policy-free (`PURE-01`, `DEP-01`), and keep R1 strictly
   inference-only (`ADR-0055` — zero fine-tuning or training code).

## Verification and evidence

- Host unit/behavioral tests: `make check` (`swift test -Xswiftc -warnings-as-errors`)
  covering inline spec [071b-bdd](071b-bdd-picot-quantization-and-vocab-benchmark.md).
- Real-model benchmark run on `floor-mac`:
  `swift run decisions benchmark-quant --reference <pico-q8.gguf> --variants Q8_0=<...>,Q5_K_M=<...>,Q4_K_M=<...> --dataset bench/fixtures/picot-golden-pl-en.jsonl --out-json <dir>/report.json --out-md <dir>/report.md`.

## Stop conditions

Do not relax any of the four pass/fail thresholds (`2.0%` flip at `0.7`,
`0.02` Delta ECE, `1.15x` PL token inflation, `5%` byte-fallback) to make a
variant pass. If `Q5_K_M` or `Q4_K_M` fails while `Q8_0` passes (or if balanced
trim exceeds `1.15x` PL inflation), record the full Markdown/JSON evidence for
owner review before advancing to `078`.

## Acceptance

`decisions benchmark-quant` reproducibly evaluates `Q8_0`/`Q5_K_M`/`Q4_K_M`
against macOS `basal-omni-pico` (`Q8_0`), exports valid JSON + Markdown tables,
enforces all four gates in code, and ships with a deterministic synthetic PL+EN
fixture scaffold plus documented 200–300 post drop-in instructions.
