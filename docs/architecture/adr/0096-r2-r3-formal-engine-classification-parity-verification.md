---
type: ADR
status: Accepted
amends: "0075 (adds formal blocking classification-parity gate CLASS-01 and verify-engine-classification skill before ENG-05 removes llama.cpp), 0080 (extends R2 pragmatic formal verification beyond memory/session safety to end-to-end real-model classification equivalence), 0084 (adds CLASS-R2-01 and CLASS-01 to R2 before ENG-05 and REL-R2-01), 0085 (extends frozen b12110 parity references with per-language ground-truth classification metrics, Linux x86_64 reference, and seeded classification defect checks), 0091 (wires CLASS-01 into R3 Apple-first optimization trials and release sign-off), 0094 (adds CLASS-01 to OPT-GUARD-01 Tier 2 fast canary and Tier 4 full models and protects formal/engine-classification-parity.yaml and bench/fixtures/class-probes-pl-en.jsonl from opt/* tampering while keeping docs/measurements/classification-parity/** append-only), 0095 (enforces CLASS-01 across Linux screening and authoritative Apple Mac + iPad promotion in R3-07b and R3-08, with DEV-REACH-R2-01 gating CLASS-R2-01)"
---
# ADR-0096. Formal same-model classification parity gate (`CLASS-01`) and `verify-engine-classification` skill for R2 and R3

## Context

In R2, `github.com/bajor/unpolar-inference` replaces `llama.cpp`'s model layer
and `BasalRuntime` with the project's own modular Rust engine (`ENG-01`..`ENG-05`,
[ADR-0075](0075-r2-before-the-talk-and-one-rust-engine.md)), and in R3 the
engine undergoes intensive optimization across CPU GEMM, 18-layer Gated DeltaNet
prefill, memory layout / KV-GDN compression, threadpool/prefix reuse, and macOS
Metal kernels (`R3-02`..`R3-08`,
[ADR-0091](0091-r4-engine-optimization-from-open-source-catalog-and-release-shift.md),
[ADR-0095](0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md)).

Existing R2 formal verification (`verify-engine-formal`, `FORM-01`, `FORM-02`,
`TCB-01`, [ADR-0080](0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md))
proves Static Arena bounds, zero Rust hot-path heap allocation, FFI/ABI safety,
`.uvocab` v1 parsing, and session state-machine isolation. However, a memory-safe,
UB-free, fast engine can still silently misclassify real posts on the same
bundled models that worked in R1 (`basal-omni-pico` Q8_0 248k on macOS and
`pico-t` 40k on iOS/iPadOS) due to subtle defects: swapped option-code
indexing, broken NFC/BPE tokenization, Polish-only regressions masked by an
English-heavy average, collapsed or saturated softmax outputs, KV/GDN state
bleed across sequential posts, or accumulated numerical drift across R2/R3
optimization steps.

**[user requirement, 2026-12-28 UTC]** Add a formal verification check and
verification skill in R2 and R3, activated immediately after writing the Rust
engine, to verify that the engine actually works end-to-end and classifies
correctly on the exact same models that worked equally well previously (the
R1 `llama.cpp b12110` baseline, frozen in R2 before `ENG-05` removes
`llama.cpp`).

## Decision

1. **Introduce blocking gate `CLASS-01` (Formal Same-Model Engine
   Classification Parity) in R2 and R3 (inherited for declared models in R4):**
   - Defined in [section 20.3](../20-enforcement.md#203-gate-catalog) (Stage
     `P B R I`) and governed by machine-readable contract
     [`docs/specs/engine-classification-parity.example.yaml`](../specs/engine-classification-parity.example.yaml)
     (pinned in `github.com/bajor/unpolar-inference` at `POL-01`-protected
     `formal/engine-classification-parity.yaml`, outside `contract/` so
     reference metadata updates do not force a `MODEL-08` MAJOR bump).
   - Delivered in R2 by card
     [`CLASS-R2-01`](../r2-delivery/tasks/CLASS-R2-01-formal-engine-classification-parity-skill-and-gate.md)
     (`trail: FV`, `depends_on: ["ENG-04b", "ENG-04c", "FV-03", "DEV-REACH-R2-01"]`),
     which performs the single `POL-01`-approved freeze of the three immutable
     `llama.cpp b12110` parity references (`floor-mac`, `floor-mobile`, and
     `linux-x86_64`) BEFORE `ENG-05` removes `llama.cpp`, and gates both
     **`ENG-05`** (prohibiting removal of `llama.cpp` until the Rust engine
     passes `CLASS-01` on the exact same models) and **`OPT-GUARD-R2-01`**
     (wiring `CLASS-01` into `cargo xtask opt-trial` Tier 2 fast canary and
     Tier 4 full models for R2 `O12`, R3 `R3-02`..`R3-08`, and R4 `R4-05`).
   - **Explicit scope boundary:** `CLASS-01` governs explicitly declared
     `(model_id, quantization, reference_file)` tuples whose `llama.cpp b12110`
     baseline was frozen in `CLASS-R2-01` (`basal-omni-pico Q8_0` and
     `pico-t Q8_0`, plus any `071`-selected `pico-t` quantization frozen before
     `ENG-05`). R4 platforms (`floor-windows`, `floor-linux`, `floor-android`)
     verify those same tuples in `cross_backend` mode with the `0.01` threshold
     band; new models added in R5+ (BYOM) or R6+ (`L0`/`L2` fine-tuning) are
     governed by `MODEL-03`/`MODEL-05`/`BYOM-01`/`MEAS-01`.
2. **Enforce six formal classification-equivalence invariants on the exact
   same bundled R1 models (`basal-omni-pico` and `pico-t`):**
   - **Invariant 1 — Same-model & exact post-NFC tokenization identity:** run
     the exact R1 bundled GGUF models (`basal-omni-pico Q8_0` 248k on
     `macos-decision` Metal, `macos-cpu-ref`, and `linux-cpu-screen`;
     `pico-t` 40k on `ios-decision` ARM64 CPU `floor-mobile`, `macos-cpu-ref`,
     and `linux-cpu-screen`) with their compiled `.uvocab` v1
     (`canonical_vocab_sha256` verified) and require `100%` identical post-NFC
     `token_ids`, `state_end`, and option `code_ids` against the pinned
     `llama.cpp b12110` reference on every corpus post (EN and PL).
   - **Invariant 2 — End-to-end functional sanity ("actually works") with
     reference-admission guarantee:** every readout is finite and sums to
     `1.0 ± 1e-4`; probabilities across distinct corpus posts are
     non-degenerate (`stddev >= 0.05`, verified against the frozen reference at
     freeze time); and dedicated unambiguous EN + PL golden discrimination
     probes (`bench/fixtures/class-probes-pl-en.jsonl`, admitted at
     `CLASS-R2-01` freeze ONLY when the frozen `b12110` reference itself
     classifies them with `100%` accuracy and `>= 0.30` pos-vs-neg margin) pass
     with `100%` accuracy and `>= 0.30` separation.
   - **Invariant 3 — Non-chaining per-model, per-language (`en` AND `pl`), and
     per-threshold (`0.5`, `0.7`, `0.85`) classification parity & quality
     non-inferiority (with `MODEL-05` threshold-band exception):** compare
     EVERY R2, R3, and R4 engine build directly against the immutable
     `POL-01`-protected `llama.cpp b12110` reference pinned by
     `frozen_reference_sha256` (`perf/parity-ref-b12110-{floor-mac,floor-mobile,linux-x86_64}.jsonl`,
     never chaining against a prior R2/R3 commit) on `bench/fixtures/picot-golden-pl-en.jsonl`
     (200–300 real EN+PL posts) plus `DEC-01` golden vectors and
     `n_ubatch`/`n_batch` chunk boundaries (`63/64/65/511/512/513`):
     - **Hard decision-parity rule aligned with `MODEL-05`:** **`0` flips
       outside the `0.01` threshold band (`|p_ref - threshold| > 0.01`)** on
       every slice (`overall`, `en`, `pl`) and every threshold (`0.5`, `0.7`,
       `0.85`), preventing borderline cross-backend float noise (`Metal` vs CPU)
       from causing non-deterministic false failures while rejecting every clear
       decision flip; raw total flip rate (including borderline items) stays
       `<= 0.5%` on `same_device_same_kernel` (target `0%`) and `<= 1.0%`
       diagnostic on `cross_backend`;
     - **Ground-truth non-inferiority (`min_labeled_items_per_slice >= 50`):**
       on items carrying ground-truth `reference_label`, evaluated per model and
       per language slice (`en` and `pl` separately): **`0` additional errors
       outside the `0.01` threshold band**, `Delta Accuracy >= -0.01`,
       `Delta F1 >= -0.01`, `Delta Brier <= +0.005`, and
       `Delta ECE (10-bin) <= 0.005` vs the frozen `b12110` baseline;
     - **Numerical & logit bounds (preventing softmax saturation from hiding
       broken logits):** centered option-logit
       `|(z_i - mean(z))_rust - (z_i - mean(z))_ref| <= 1e-2`, calibrated
       probability diff `<= 0.01`, and top-16 last-position logit cosine
       similarity `>= 0.9999` (same-device/same-kernel) / `>= 0.999`
       (cross-backend).
   - **Invariant 4 — Multi-question `seq_copy` & sequential order invariance
     (zero cross-post bleed):** 1-, 3-, and 9-question `seq_copy` evaluations
     match independent full decode within `<= 0.01` probability and `0` flips
     outside the `0.01` threshold band; running the bilingual corpus
     sequentially in `forward`, `reversed`, and `seeded_shuffle_with_lang_switch`
     order (including EN↔PL `LangSwitchReprefill` without unloading the model)
     yields identical classifications (`<= 0.01` probability diff, `0`
     unexpected flips outside the `0.01` threshold band).
   - **Invariant 5 — Automatic `DebugTap` fault localization on frozen probes
     & `DEC-01` prompts:** when any `CLASS-01` check fails,
     `verify-engine-classification` runs two-process `decisions debug-tap-compare`
     (`ENG-04c`) against frozen `perf/debug-tap-ref-b12110-*.jsonl` (extended
     in `CLASS-R2-01` before `ENG-05` to cover both `DEC-01` prompts and the
     bounded `bench/fixtures/class-probes-pl-en.jsonl` diagnostic probes) to
     pinpoint the exact first diverging layer and operator, while also logging
     the exact failing corpus post ID, `token_ids`, option logits, and
     calibrated probabilities.
   - **Invariant 6 — Evidence-bound `code_tree_hash` anti-drift, 7 seeded
     negative proofs, and `OPT-GUARD-01` anti-tamper:** coverage hashes
     (`code_tree_hash` plus per-module `module_tree_sha256` across all 10
     engine crates, `Sources/DecisionKit/**`, `engine-build-config.yaml`,
     `formal/engine-classification-parity.yaml`, `contract/basal-format2/**`,
     `bench/fixtures/{picot-golden-pl-en,class-probes-pl-en}.jsonl`, and
     `perf/parity-ref-b12110-*.jsonl`) are stored inside **append-only**
     evidence reports under `docs/measurements/classification-parity/` (NEVER
     inside `POL-01`-protected `SKILL.md`, eliminating any deadlock with `opt/*`
     anti-tamper or routine engine PRs). `formal/engine-classification-parity.yaml`,
     `perf/parity-ref-b12110-*.jsonl`, `bench/fixtures/picot-golden-pl-en.jsonl`,
     `bench/fixtures/class-probes-pl-en.jsonl`, and
     `.agents/skills/verify-engine-classification/**` are `POL-01`-protected and
     forbidden on `opt/*` branches; `docs/measurements/classification-parity/**`
     is append-only (`opt/*` may append, never edit or delete). All 7 seeded
     negative defects (`SEED-CLASS-01`..`SEED-CLASS-07`) fail deterministically.
3. **Add repo-local verification skill `verify-engine-classification` in
   `github.com/bajor/unpolar-inference`:**
   - Draft stored at
     [`agents/unpolar-inference/.agents/skills/verify-engine-classification/SKILL.md`](../../agents/unpolar-inference/.agents/skills/verify-engine-classification/SKILL.md)
     and qualified in `CLASS-R2-01` via `create-formal-verification-skill` /
     `maintain-formal-verification-skill`.
   - Runs in four explicit execution modes aligned with
     [ADR-0092](0092-local-only-device-testing-and-withdraw-self-hosted-runners.md)
     (zero self-hosted GitHub Actions runners) and
     [ADR-0095](0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md)
     (`DEV-REACH-01`):
     1. `--mode ci-synthetic` (GitHub Actions `ubuntu-latest` PR Stage `B` job
        `linux-classification-parity`): validates
        `formal/engine-classification-parity.yaml`, runs the synthetic fixture
        model + all 7 seeded negative proofs, checks append-only evidence
        integrity, and on `main` and `promote/r<3|4>-*` enforces that the
        latest archived physical `floor-mac` and `floor-mobile` reports match
        the current `code_tree_hash` (on `opt/*` and feature PRs, validates
        schema and seeded proofs without requiring premature physical reports);
     2. `--mode fast-canary` (`OPT-GUARD-01` Tier 2 on `linux-opt-host` or
        `floor-mac` CPU ref, fitting the `~3 min` target without requiring
        `tools/device-lock`): runs all unambiguous EN+PL probes + a 64-post
        stratified EN/PL canary + order-invariance subset on real models + the
        7 seeded proofs;
     3. `--mode linux-screening` (`OPT-GUARD-01` Tier 4 on `linux-opt-host`
        under `bench-lock` for R3 `R3-02`..`R3-05`, calibrated against
        `REL-R2-01` in `R3-00a`): runs the full real `basal-omni-pico` and
        `pico-t` models on Linux `x86_64` CPU against frozen
        `perf/parity-ref-b12110-linux-x86_64.jsonl` before merging onto
        `opt/linux-frontier`;
     4. `--mode full-models --device <floor-mac|floor-mobile>` (local physical
        Apple hardware under `DEV-REACH-01` + `tools/device-lock` for R2
        `CLASS-R2-01`, `ENG-05`, `O12`, `REL-R2-01`, and R3 `R3-06`, `R3-07b`,
        `R3-08`): authoritatively qualifies `basal-omni-pico` (`macos-decision`
        Metal + `macos-cpu-ref`) and `pico-t` (`ios-decision` ARM64 CPU on
        `iPad Air M3` + `macos-cpu-ref`), archiving append-only JSON + Markdown
        reports under
        `docs/measurements/classification-parity/<YYYY-MM-DD>-<code_tree_hash_prefix>-<device>.{json,md}`.

```text
Legend: --> gates / invokes; [ ] artifact or gate.

[ENG-04b + ENG-04c + FV-03 + DEV-REACH-R2-01] (Rust engine & preflight ready)
   |
   v
[CLASS-R2-01] (freezes floor-mac/floor-mobile/linux-x86_64 b12110 refs,
               installs CLASS-01 + verify-engine-classification + 7 seeded)
   |
   +--> [ENG-05] (cannot remove llama.cpp until CLASS-01 passes on same models)
   |       |
   |       v
   |    [ENG-05b] --> [REL-R2-01] (CLASS-01 mandatory R2 exit gate)
   |
   +--> [OPT-GUARD-R2-01] (wires CLASS-01 fast-canary Tier 2 & full Tier 4)
           |
           v
        [R2 O12] & [R3-02..R3-06] (every trial screened against frozen b12110)
           |
           v
        [R3-07b + R3-08] (authoritative Mac+iPad CLASS-01 before main & R4)
```

## Consequences

- **Positive:**
  - Closes the gap between low-level memory/session formal proofs (`FORM-01`,
    `FORM-02`, `TCB-01`) and actual end-to-end post classification correctness
    on the exact R1 models (`basal-omni-pico`, `pico-t`).
  - Aligning flip counting with `MODEL-05`'s `0.01` threshold band (`0` flips
    outside band) and freezing `perf/parity-ref-b12110-linux-x86_64.jsonl`
    before `ENG-05` makes `CLASS-01` deterministically passable on same-device
    AND cross-backend (`Metal` vs CPU, Linux `x86_64`, R4) runs while catching
    every real classification regression.
  - Separating `en` and `pl` classification metrics (`0` outside-band flips,
    `0` outside-band ground-truth errors, `Delta Accuracy`, `Delta F1`,
    `Delta Brier`, `Delta ECE`) prevents an English-only win from hiding a
    Polish classification drop.
  - Storing coverage hashes in append-only evidence reports bound to
    `code_tree_hash` avoids any conflict with `POL-01`-protected `SKILL.md` or
    `opt/*` anti-tamper rules.
- **Trade-offs:**
  - Adds one focused R2 card (`CLASS-R2-01`, bringing active R2 cards in
    `docs/r2-delivery/tasks/` from `24` to `25`), one `ubuntu-latest` CI job
    (`linux-classification-parity`), and one extra frozen `x86_64` reference
    file before `ENG-05`.
  - Splitting `--mode fast-canary` (Tier 2) from `--mode linux-screening` /
    `--mode full-models` (Tier 4) keeps Tier 2 inside its `~3 min` budget while
    preserving full-corpus verification before any merge.
