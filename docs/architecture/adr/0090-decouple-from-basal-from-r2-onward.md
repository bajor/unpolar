---
type: ADR
status: Accepted
amends: "0032 (scopes basal lineage to R1-R4 project bundled defaults and basal CLI tools to R1 plus optional starting-model compatibility; decouples R2+ engine, R4+ user imports/decision contracts, and R5+ project releases/open/personal training from basal), 0081 (R5 open model tuning trains any LIC-01-approved dense starting model with an open-source permissive-OSI LoRA/GGUF/calibration toolchain and measures through unpolar-inference rather than requiring basal-finetune/basal-serve)"
amended_by: "0091 (shifts post-R3 releases by +1 so basal bundled defaults span R1-R5, user BYOM opens in R5, and open model tuning/project releases open in R6)"
---
# ADR-0090: Decouple R2+ engine, decision contracts, and R5+ training from `basal` (`basal-omni-pico`/`pico-t` remain initial bundled defaults only)

## Context

**[user requirement, 2026-12-26 UTC]** Following [ADR-0075](0075-r2-before-the-talk-and-one-rust-engine.md)
(removing `llama.cpp` and `BasalRuntime` in R2 in favor of unpolar's own
modular Rust engine), [ADR-0071](0071-r2-custom-model-import-and-free-local-collection-export.md)
(opening custom dense model import beyond `basal` in R4), and
[ADR-0089](0089-r3-cross-platform-browser-limits-and-builds-and-release-shift.md)
(adding R3 desktop Chrome builds), the product owner reviewed remaining
architectural ties to the external `basal` project and decided that **from R2
onward unpolar must not be coupled to `basal`** — neither in the inference
engine, nor in runtime prompt/decision contracts, nor in the R5–R7 training
framework (`github.com/bajor/unpolar-post-training`).

Facts verified in this repository before this ADR:

1. In R2, the Rust engine core (`unpolar-core`, `unpolar-admission`,
   `unpolar-arena`, `unpolar-tokenizer`, `unpolar-ffi`) already removes
   `BasalRuntime` (`ENG-05`/`ENG-05b`), operates on standard GGUF v3
   (`Qwen35Hybrid`) and `.uvocab` v1 verified permanently against Hugging Face
   `tokenizers` (`ENG-03`), and isolates prompt rendering behind
   `DecisionContract` (`BasalFormat2` in R2; `declarative-v2` reserved as an
   R4 `decision_adapters` slot in
   [`engine-build-config.example.yaml`](../specs/engine-build-config.example.yaml))
   **[verified in this repository]**.
2. However, several living requirements, gates, and R5 cards still hard-bound
   post-R1 releases to `basal`:
   - `REQ-RUNTIME-PROMPTS` ([section 2](../02-product-business-architecture.md#stable-requirement-references))
     and gate `DEC-02` ([section 20.3](../20-enforcement.md#203-gate-catalog))
     unconditionally required `basal`'s prompt format 2 and `basal.json`
     `"prompt": 2`.
   - Gate `DEC-01` ([section 20.3](../20-enforcement.md#203-gate-catalog))
     still named the removed `BasalRuntime` and required live `basal/prompt.py`
     + `basal-selfcheck` without clarifying R2+ standalone golden fixtures.
   - `REQ-BASAL-MODELS` ([section 2](../02-product-business-architecture.md#stable-requirement-references)),
     [section 8.11](../08-ml-architecture.md#811-open-source-training-framework),
     gate `TOOL-01`, and R5 cards `L0-03`..`L0-08` and `D-03` hard-bound
     `github.com/bajor/unpolar-post-training` (`local-training train/measure`)
     to `basal` starting models and external `basal` CLI binaries
     (`basal-finetune`, `basal-export-gguf`, `basal-calibrate`,
     `basal-serve --mode gguf`).

**R1 is strictly unchanged ([ADR-0055](0055-inference-only-until-dss-2027.md)).**
R1 keeps its bundled `basal-omni-pico` and `pico-t` models, `BasalRuntime`,
and R1 `DEC-01`/`DEC-02`/`TOK-01` checks with zero edits to R1 cards and R1
gate semantics strictly preserved (existing R1 gate clauses are only
explicitly scoped when appending R2+/R4+ clauses).

## Decision

**[user requirement, 2026-12-26 UTC; design choice where marked]**

1. **`basal-omni-pico` and `pico-t` are initial bundled defaults, not an
   architectural dependency from R2 onward.**
   - R1 remains unchanged (`BasalRuntime`, `REQ-BASAL-MODELS`, `basal-format-2`).
   - From **R2** onward (`ENG-05`), `github.com/bajor/unpolar-inference` has
     **zero runtime or build dependency on `basal`** (`BasalRuntime` is
     removed; `unpolar-core` runs standard GGUF v3 dense architectures behind
     `ModelFamily` and declarative prompt/readout adapters behind
     `DecisionContract`; `unpolar-tokenizer` uses `.uvocab` v1 verified against
     Hugging Face `tokenizers`). Shipping `basal-omni-pico` / `pico-t` with
     the `BasalFormat2` adapter in R2–R4 is strictly a bundled-model choice:
     the engine core and FFI ABI hold zero `basal` coupling; user-imported
     models open to any compliant dense model in R4 (`BYOM-01`/`BYOM-04`), and
     project-shipped bundled defaults and trained project releases can be
     swapped to any other `LIC-01`-approved dense model from **R5** onward (or
     earlier via an explicit owner ADR amending the project-default clauses of
     `MODEL-03`, `MODEL-04`, `MODEL-06`, and `DEC-02`) without changing the
     engine core or FFI ABI.
2. **Generalize `REQ-RUNTIME-PROMPTS`, `DEC-01`, and `DEC-02` for R2+ and R4+
   [design choice].**
   - **`REQ-BASAL-MODELS`:** scoped to **R1–R4 project bundled defaults** (and
     optional compatibility whenever a user-selected starting model uses
     `basal` format). R1 keeps `BasalRuntime` verified against the `basal`
     engine; from R2 onward, `unpolar-inference` removes `BasalRuntime` and
     keeps zero engine/build coupling to `basal`; from R4, user model import
     (`REQ-USER-MODELS`) opens to any compliant dense model; and from R5,
     project-shipped defaults/releases and project/user training require
     neither `basal` lineage nor `basal` tools.
   - **`REQ-RUNTIME-PROMPTS`:** keeps its core invariant (no baked tasks, no
     shortening posts/questions for speed, full `PromptFitPort` compliance),
     executed via any admitted **declarative decision contract**
     (`basal-format-2` for R1–R4 project defaults and `basal`-format models;
     `declarative-v2` or any `BYOM-01`-approved declarative adapter from R4+).
   - **`DEC-01` (from R2 `ENG-05` onward):** before `ENG-05` removes
     `BasalRuntime`, it freezes `basal/prompt.py` golden renderings (expected
     prompt string, exact post-NFC `token_ids`, `state_end`, and option
     `code_ids`) keyed by `(decision_contract, canonical_vocab_sha256,
     render_config_sha256)` (defined in
     [`uvocab-v1-format.md` §3.1](../specs/uvocab-v1-format.md#31-render_config_sha256-framing-dec-01--tool-01-golden-fixture-key)) —
     covering every distinct bundled tokenizer+render-config tuple (e.g.,
     macOS `basal-omni-pico` and late-R1 `071d`/`071g` vocab-trimmed `pico-t`,
     and automatically covering any fused, quantized, or fine-tuned derivative
     that shares that vocab and render config) into `contract/basal-format2/`.
     Thereafter, `unpolar-core`'s `BasalFormat2` adapter is verified strictly
     against those frozen Apache-2.0 golden fixtures (alongside `TOK-02`
     Hugging Face `tokenizers` parity) with zero runtime or CI dependency on
     `BasalRuntime` or live `basal` Python packages (live `basal-selfcheck` on
     `device-lab` is R1-only and optional thereafter solely when qualifying an
     upstream `basal` model release).
   - **`DEC-02` (from R4 `BYOM-02` onward):** accepts any admitted declarative
     decision-contract manifest (`basal-format-2` with `basal.json` OR
     `declarative-v2`, whose golden conformance fixture oracle is defined by
     `BYOM-01` and produced in `contract/declarative-v2/` by `BYOM-02`),
     continuing to reject baked category heads, baked question lists,
     free-text generation, or missing single-token option codes.
3. **Decouple R5–R7 `github.com/bajor/unpolar-post-training` (`local-training`
   and `TOOL-01`) from `basal` tools and `basal`-only bases [user requirement;
   design choice for mechanism].**
   - From **R5** onward, `local-training` trains and derives **any**
     `LIC-01`-approved dense starting model admitted by `unpolar-inference`
     (such as `Qwen3.5`, `basal-omni-pico`, or another qualified dense model —
     still dense-only per [ADR-0082](0082-dense-models-only-no-moe.md)), not
     only `basal` bases.
   - **`local-training train` (`L0-05`):** uses a pinned, open-source
     (`LIC-01`-approved permissive OSI) LoRA fine-tuning, adapter-merge, GGUF
     export, and temperature calibration pipeline (e.g., PyTorch
     [BSD-3-Clause], Hugging Face `transformers`/`PEFT`/`TRL` [Apache-2.0],
     `llama.cpp`'s off-device Python GGUF converter [MIT], and a standalone
     calibration script fitting temperatures against `unpolar-inference`'s
     `decisions eval --raw-logits` uncalibrated readout mode delivered in
     `ENG-R5-01`, pinned in the training repo's lockfile/constants), with
     **zero mandatory dependency on `basal-finetune`, `basal-export-gguf`,
     or `basal-calibrate`**. Using `llama.cpp`'s off-device Python GGUF
     converter inside `unpolar-post-training` does not contradict
     [ADR-0075](0075-r2-before-the-talk-and-one-rust-engine.md), which removes
     `llama.cpp` solely from on-device R2+ runtime artifacts. The declarative
     decision JSONL schema is specified when `L0-03` executes in R5 **[design
     choice]** (if a run targets a `basal` starting model, it renders the
     pinned format-2 prompt template from that schema). To prevent train/serve
     skew after removing `basal-finetune`, `TOOL-01` (`L0-03`/`L0-05`) gates
     `local-training`'s prompt renderer to reproduce (a) the pinned
     `unpolar-inference` frozen golden fixtures (`contract/basal-format2/` and
     `contract/declarative-v2/` defined by `BYOM-01` and produced by
     `BYOM-02`, keyed by `(decision_contract, canonical_vocab_sha256,
     render_config_sha256)` per
     [`uvocab-v1-format.md` §3.1](../specs/uvocab-v1-format.md#31-render_config_sha256-framing-dec-01--tool-01-golden-fixture-key))
     and (b) for synthetic tiny fixture models, the pinned `unpolar-inference`
     `decisions render-prompt` CLI output (`ENG-R5-01`), byte- and
     token-exactly.
   - **`local-training measure` (`L0-07`, `L0-06`, `R6-06`):** evaluates
     candidate and baseline GGUF + calibration tuples through **`unpolar-inference`'s
     own `decisions` runtime CLI** (`macos-decision` on macOS, `R3-02`
     `linux-decision` on Linux CPU/Vulkan, and `ENG-R5-01` `linux-cuda` CLI on
     RunPod CUDA pods, pinned in `model-import.lock.json`) rather than
     `basal-serve --mode gguf`, so offline measurement exercises the **exact
     same Rust inference engine** that runs on user devices. Release
     qualification `measure` continues to run on macOS per
     [ADR-0050](0050-runpod-training-and-device-tests.md) and `RUN-01`; `L0-04`
     and `L0-05` explicitly depend on `ENG-R5-01` so the `linux-cuda`
     `decisions` CLI exists before RunPod pod runs start.
   - **`L0-04`, `L0-08`, `TOOL-01`, `D-03`:** pin the training framework tag
     and dependency lock / container image digest (never requiring a `basal`
     engine tag in pod images, run ledgers, or `D-03` AI instructions).

## Rejected alternatives

- **Keeping `basal-finetune`/`basal-serve` mandatory in R5–R7:** creates a
  single-vendor external dependency on an upstream Python CLI that may drift,
  break on CUDA, or restrict unpolar to `basal`-only bases even after R2
  builds its own Rust engine and R4 opens BYOM to any dense model.
- **Removing `basal-omni-pico`/`pico-t` or `BasalFormat2` from R1 or R2:**
  breaks [ADR-0055](0055-inference-only-until-dss-2027.md) and forces
  re-qualifying new default weights before the June 2027 DSS talk. Keeping
  them strictly as initial bundled defaults preserves schedule while removing
  all architectural lock-in.

## Consequences and verification

- [ADR-0032](0032-basal-runtime-prompts.md) and
  [ADR-0081](0081-no-premium-no-collection-open-model-tuning-in-r3.md) receive
  `amended_by: "0090 ..."` annotations (historical bodies preserved).
- [AGENTS.md](../../AGENTS.md),
  [section 1](../01-executive-summary.md),
  [section 2](../02-product-business-architecture.md#stable-requirement-references)
  (`REQ-RUNTIME-PROMPTS`, `REQ-BASAL-MODELS`),
  [section 7](../07-module-catalog-contracts.md),
  [section 8](../08-ml-architecture.md) (§8.1, §8.2, §8.7–§8.11),
  [section 9](../09-data-architecture.md),
  [section 10](../10-critical-data-flows.md),
  [section 11](../11-versioning-architecture.md),
  [section 12](../12-technology-decisions.md),
  [section 14](../14-licensing-strategy.md) +
  [`licenses.example.yaml`](../specs/licenses.example.yaml),
  [`uvocab-v1-format.md` §3.1](../specs/uvocab-v1-format.md#31-render_config_sha256-framing-dec-01--tool-01-golden-fixture-key),
  [section 18](../18-risks-and-unknowns.md),
  [section 20.3](../20-enforcement.md#203-gate-catalog) (`DEC-01`, `DEC-02`,
  `MODEL-03`, `MODEL-04`, `MODEL-06`, `MODEL-08`, `MEAS-01`, `TOOL-01`),
  [section 27](../27-functional-core-verification.md),
  [section 30](../30-inference-placement.md),
  [section 32](../32-secure-training-model-delivery.md),
  [`agents/unpolar/AGENTS.md`](../../agents/unpolar/AGENTS.md),
  [`agents/unpolar/.agents/skills/model-artifact-check/SKILL.md`](../../agents/unpolar/.agents/skills/model-artifact-check/SKILL.md),
  [`agents/unpolar-inference/AGENTS.md`](../../agents/unpolar-inference/AGENTS.md),
  [`agents/unpolar-training/AGENTS.md`](../../agents/unpolar-training/AGENTS.md),
  [glossary](../context/glossary.md),
  [R2–R7 delivery README](../r2-delivery/README.md), and cards `ENG-05`,
  `BYOM-01`, `BYOM-02`, `ENG-R5-01`, `L0-03`..`L0-08`, and `D-03` reflect the
  `basal`-independent R2+ engine and R5+ open training toolchain.
- R1 cards and R1 bundled model assets (`basal-omni-pico-Q8_0`, `pico-t`)
  remain strictly untouched, and R1 gate semantics remain unchanged.

Acceptance: `verify_architecture.py all`, `next_ticket.py --check`, unit tests,
and strict `verify_performance_sync.py all` pass with zero errors; no R2+
engine crate or R5+ `local-training` card requires `basal-finetune`,
`basal-export-gguf`, `basal-calibrate`, or `basal-serve`.
