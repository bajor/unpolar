---
type: Issue
id: "CLASS-R2-01"
trail: FV
repository: github.com/bajor/unpolar-inference
depends_on: ["ENG-04b", "ENG-04c", "FV-03", "DEV-REACH-R2-01"]
owner_gate: false
status: Deferred
release: R2
---
# CLASS-R2-01. Formal same-model engine classification parity gate (`CLASS-01`) and `verify-engine-classification` skill for R2 and R3

**[design choice]** Validate the Linux classification reference on
`linux-opt-host` before the R2 cutover, alongside both physical Apple runs.

**[user requirement, 2026-12-28 UTC; Deferred to R2 immediately after writing
the Rust engine (`ENG-04b`, `ENG-04c`, `FV-03`, `DEV-REACH-R2-01`), gating
`ENG-05` and `OPT-GUARD-R2-01`; [ADR-0096](../../adr/0096-r2-r3-formal-engine-classification-parity-verification.md)]**
Install blocking gate **`CLASS-01`** and repo-local verification skill
**`verify-engine-classification`** in `github.com/bajor/unpolar-inference` so
that immediately after the R2 Rust engine is written (before `ENG-05` removes
`llama.cpp`) and across every R2 `O12` and R3 `R3-02`..`R3-08` optimization
(plus R4 cross-backend checks), the engine is formally verified to work
end-to-end and classify real EN+PL posts at least as well as the R1
`llama.cpp b12110` runtime on the exact same bundled models (`basal-omni-pico`
and `pico-t`).

## Read first

- [ADR-0096](../../adr/0096-r2-r3-formal-engine-classification-parity-verification.md),
  [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md),
  and [ADR-0095](../../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md)
- [`engine-classification-parity.example.yaml`](../../specs/engine-classification-parity.example.yaml)
- [`picot-benchmark-golden.schema.json`](../../specs/picot-benchmark-golden.schema.json)
- Draft skill [`verify-engine-classification`](../../../agents/unpolar-inference/.agents/skills/verify-engine-classification/SKILL.md)
- [ENG-04b](ENG-04b-qwen35-hybrid-graph-and-sliced-lm-head.md),
  [ENG-04c](ENG-04c-debug-tap-layer-by-layer-parity-verification.md),
  [FV-03](FV-03-uvocab-kani-fuzz-dti-tla-tcb01-and-engine-skill.md),
  [DEV-REACH-R2-01](DEV-REACH-R2-01-cross-host-device-reachability-preflight.md),
  [ENG-05](ENG-05-replace-llama-cpp-with-the-rust-engine.md), and
  [OPT-GUARD-R2-01](OPT-GUARD-R2-01-autonomous-perf-hillclimbing-guardrails.md)
- Gate `CLASS-01` in [section 20.3](../../20-enforcement.md#203-gate-catalog)
  and [`inference-ci.example.yml`](../../specs/inference-ci.example.yml)

## Deliver

1. **Authoritative pre-cutover freeze of `llama.cpp b12110` references &
   `POL-01`-protected contract (`formal/engine-classification-parity.yaml`):**
   - While `llama.cpp b12110` is still linked in `unpolar-inference` (BEFORE
     `ENG-05` removes it), perform the single `POL-01`-approved freeze of all
     three immutable parity reference files covering `basal-omni-pico Q8_0` and
     `pico-t Q8_0` (plus any `071`-selected `pico-t` quantization):
     - `perf/parity-ref-b12110-floor-mac.jsonl` (`floor-mac` `Mac16,12`:
       `macos-decision` Metal and `macos-cpu-ref`);
     - `perf/parity-ref-b12110-floor-mobile.jsonl` (`floor-mobile`
       `iPad Air M3`: `ios-decision` ARM64 CPU);
     - `perf/parity-ref-b12110-linux-x86_64.jsonl` (`x86_64-unknown-linux-gnu`
       CPU recorded on `ubuntu-latest` / `linux-opt-host` so R3 `R3-02`..`R3-05`
       Linux screening has an exact same-ISA `b12110` anchor even after `ENG-05`
       removes `llama.cpp`).
     Each reference records exact post-NFC `token_ids`, `state_end`, option
     `code_ids`, pre-temperature option logits, top-16 last-position logits,
     calibrated probabilities, `FilterGate.covers` decisions at `0.5`/`0.7`/`0.85`,
     and per-language (`overall`, `en`, `pl`) ground-truth baseline metrics
     (`Accuracy`, `F1`, `Precision`, `Recall`, `Brier`, `10-bin ECE`) across
     `DEC-01` golden vectors, `n_ubatch`/`n_batch` chunk boundaries
     (`63/64/65/511/512/513`), multi-question `seq_copy` (1/3/9) + EN↔PL
     `LangSwitchReprefill`, `bench/fixtures/picot-golden-pl-en.jsonl`, and
     unambiguous EN+PL discrimination probes (`bench/fixtures/class-probes-pl-en.jsonl`).
   - **Probe & reference self-check at freeze time:** admit a probe into
     `bench/fixtures/class-probes-pl-en.jsonl` ONLY when the frozen `b12110`
     reference itself classifies it with `100%` accuracy and `>= 0.30`
     pos-vs-neg margin, and confirm the frozen reference itself meets
     `min_probability_stddev_across_corpus >= 0.05` and
     `min_labeled_items_per_slice >= 50`. Also append `DebugTap` layer-summary
     snapshots for `bench/fixtures/class-probes-pl-en.jsonl` to
     `perf/debug-tap-ref-b12110-{floor-mac,floor-mobile}.jsonl` (`ENG-04c`)
     before `ENG-05` removes `llama.cpp`.
   - Copy and pin [`engine-classification-parity.example.yaml`](../../specs/engine-classification-parity.example.yaml)
     into `formal/engine-classification-parity.yaml` (filling exact
     `frozen_reference_sha256` and `recorded_with` fields for all 3 frozen
     references) and add `formal/engine-classification-parity.yaml`,
     `perf/parity-ref-b12110-*.jsonl`, `bench/fixtures/class-probes-pl-en.jsonl`,
     and `.agents/skills/verify-engine-classification/**` to
     `tools/protected-paths.yaml` (`POL-01`). Keep
     `docs/measurements/classification-parity/**` **append-only** (never under
     `POL-01` manual-approval blocking so routine R2/R3 evidence commits never
     deadlock `R3-07b` or `opt/*`).
2. **Implement `cargo xtask verify-classification` (`CLASS-01`):**
   - Implement all four modes governed by `formal/engine-classification-parity.yaml`:
     - **`--mode ci-synthetic`** (`ubuntu-latest` PR Stage `B` job
       `linux-classification-parity`): validates
       `formal/engine-classification-parity.yaml`, runs synthetic-model parity +
       all 7 seeded negative proofs (`SEED-CLASS-01`..`SEED-CLASS-07`), checks
       append-only evidence integrity under
       `docs/measurements/classification-parity/`, and on `main` and
       `promote/r<3|4>-*` enforces that latest archived `floor-mac` and
       `floor-mobile` reports match the current deterministic `code_tree_hash`
       (on `opt/*` and feature PRs, validates schema/seeded proofs without
       requiring premature physical evidence).
     - **`--mode fast-canary`** (`OPT-GUARD-01` Tier 2 on `linux-opt-host` or
       `floor-mac` CPU ref, `~3 min` target): runs all unambiguous EN+PL probes,
       a 64-post stratified EN/PL canary, order-invariance subset, and the 7
       seeded proofs on real models without requiring `tools/device-lock`.
     - **`--mode linux-screening`** (`OPT-GUARD-01` Tier 4 on `linux-opt-host`
       under `bench-lock` in R3 `R3-02`..`R3-05`): runs the full real
       `basal-omni-pico` and `pico-t` corpus against pinned
       `perf/parity-ref-b12110-linux-x86_64.jsonl`.
     - **`--mode full-models --device <floor-mac|floor-mobile>`** (local
       physical Apple hardware under `DEV-REACH-01`
       `device_reachability_check.py --ticket <id>` + `tools/device-lock`, zero
       simulator substitution): authoritatively qualifies `basal-omni-pico`
       (`macos-decision` Metal + `macos-cpu-ref`) and `pico-t` (`ios-decision`
       ARM64 CPU on `iPad Air M3` + `macos-cpu-ref`) against all 6 `CLASS-01`
       invariants:
       1. `100%` exact post-NFC `token_ids`, `state_end`, and option `code_ids`
          (`canonical_vocab_sha256` verified);
       2. finite probabilities summing to `1.0 ± 1e-4`, corpus stddev `>= 0.05`,
          and `100%` accuracy (`>= 0.30` margin) on `bench/fixtures/class-probes-pl-en.jsonl`;
       3. non-chaining comparison against pinned `frozen_reference_sha256`:
          **`0` `FilterGate.covers` flips outside the `0.01` threshold band
          (`|p_ref - t| > 0.01`)** on `overall`, `en`, AND `pl` at thresholds
          `0.5`/`0.7`/`0.85` (raw flip rate `<= 0.5%` on same-device, `<= 1.0%`
          diagnostic on cross-backend), ground-truth non-inferiority
          (`min_labeled_items_per_slice >= 50`, `0` additional errors outside
          the `0.01` band, `Delta Accuracy >= -0.01`, `Delta F1 >= -0.01`,
          `Delta Brier <= +0.005`, `Delta ECE <= 0.005`), centered option-logit
          diff `<= 1e-2`, calibrated prob diff `<= 0.01`, and top-16 logit
          cosine `>= 0.9999` (same-device) / `>= 0.999` (cross-backend);
       4. 1/3/9-question `seq_copy` parity (`<= 0.01` prob diff, `0` flips
          outside `0.01` band) + chunk boundaries (`63/64/65/511/512/513`) +
          sequential order-invariance (`forward`, `reversed`,
          `seeded_shuffle_with_lang_switch` without unloading, `<= 0.01` prob
          diff, `0` unexpected flips outside `0.01` band);
       5. automatic invocation of `decisions debug-tap-compare` (`ENG-04c`) on
          the frozen `DEC-01` + `class-probes-pl-en.jsonl` references on any
          parity breach (plus logging failing corpus post IDs, `token_ids`,
          logits, and probabilities);
       6. append-only JSON + Markdown report archived at
          `docs/measurements/classification-parity/<YYYY-MM-DD>-<code_tree_hash_prefix>-<device>.{json,md}`
          containing `code_tree_hash`, per-module `module_tree_sha256` across
          all covered paths, model SHA-256s, `.uvocab` `canonical_vocab_sha256`,
          and `frozen_reference_sha256`.
3. **Generate and qualify `.agents/skills/verify-engine-classification/SKILL.md`:**
   - Generate from the draft via `create-formal-verification-skill` and wire
     evidence-freshness & schema checks into `verify_inference_contract.py`
     (flagging drift whenever covered engine paths changed past the latest
     archived `code_tree_hash` — NEVER requiring edits to `SKILL.md` on `opt/*`
     or routine engine PRs).
4. **Wire into CI (`inference-ci.example.yml`) and run initial post-engine
   qualification:**
   - Add `linux-classification-parity` to `.github/workflows/ci.yml` and
     require it in `ci-gate`.
   - Run `device_reachability_check.py --ticket CLASS-R2-01 --json` and
     `cargo xtask verify-classification --mode full-models` on the newly
     written `ENG-04b` Rust engine on owned `floor-mac` and `floor-mobile`
     (`iPad Air M3`) against the frozen `b12110` baseline and commit the
     passing append-only qualification report under
     `docs/measurements/classification-parity/` ahead of `ENG-05`.
5. **7 seeded negative tests (`@task-CLASS-R2-01`):**
   - Prove every seeded defect (`SEED-CLASS-01`..`SEED-CLASS-07`) fails closed
     with an explicit `CLASS-01` error code:
     1. swapped answer option index;
     2. centered option-logit bias `+0.05` even under saturated softmax;
     3. Polish-only NFC/tokenization corruption while English passes;
     4. stale GDN state bleed across sequential posts;
     5. collapsed constant `0.5/0.5` probabilities;
     6. chained-reference drift bypass (`frozen_reference_sha256` mismatch);
     7. outside-band (`|p_ref - 0.7| > 0.01`) score perturbation causing
        `>= 1` `FilterGate.covers` flip on `pl` or `en`.

## Verification and acceptance

- After the approved freeze and before `ENG-05`, run
  `cargo xtask verify-classification --mode linux-screening` locally on
  `linux-opt-host` for both bundled models. Record the CPU instruction set,
  commit, reference digest and parity result. Investigate any divergence
  against the immutable reference without regenerating it. This correctness
  check grants no Apple performance or release approval.
- Frozen `b12110` references (`floor-mac`, `floor-mobile`, `linux-x86_64`) pass
  the probe-admission self-check and are pinned by `frozen_reference_sha256` in
  `POL-01`-protected `formal/engine-classification-parity.yaml`.
- `cargo xtask verify-classification --mode ci-synthetic` and CI job
  `linux-classification-parity` pass with all 7 seeded negative defects
  failing deterministically.
- `device_reachability_check.py --ticket CLASS-R2-01 --json` and
  `cargo xtask verify-classification --mode full-models` pass on owned
  `floor-mac` (`basal-omni-pico` Metal + CPU, `pico-t` CPU) and `floor-mobile`
  (`pico-t` ARM64 CPU on `iPad Air M3`) across `overall`, `en`, and `pl` slices
  with `0` outside-band flips and append-only reports matching `code_tree_hash`
  committed under `docs/measurements/classification-parity/`.
- Editing any covered engine crate without refreshing the physical evidence
  report fails `ci-synthetic` freshness check on `main`/`promote/*` while
  leaving `SKILL.md` untouched (zero conflict with `opt/*` anti-tamper).

## Stop conditions

Do not start before `ENG-04b`, `ENG-04c`, `FV-03`, and `DEV-REACH-R2-01` are
`Done`. Never allow `ENG-05` to remove `llama.cpp` if `CLASS-01` fails on
either `basal-omni-pico` or `pico-t` or on either language (`en` or `pl`), and
never substitute a simulator or chained non-frozen reference to pass `CLASS-01`.
