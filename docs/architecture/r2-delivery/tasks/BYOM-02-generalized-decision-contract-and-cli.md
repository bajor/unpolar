---
type: Issue
id: "BYOM-02"
trail: BYOM
repository: github.com/bajor/unpolar-inference
depends_on: ["BYOM-01", "ENG-03", "ENG-05", "065-bdd"]
status: Deferred
tier: Free
release: R2
---
# BYOM-02. Generalized non-basal decision contract, static validator and `decisions qualify` CLI

**[user requirement, 2026-12-11 UTC; amended 2026-12-18 UTC by ADR-0074; design choice for split]** Implements
layers (1) and (2) of
[section 36.3](../../36-custom-model-verification-and-import.md#363-high-level-4-layer-verification-and-import-system)
using the owner-approved specification from
[BYOM-01](BYOM-01-custom-model-verification-architecture.md) over the shared
Rust core and independent tokenizer delivered by [ENG-02](ENG-02-rust-core-and-declarative-build-configurator.md)
and [ENG-03](ENG-03-independent-tokenizer-and-deterministic-checks.md).

## Read first

- [ENG-05](ENG-05-replace-llama-cpp-with-the-rust-engine.md): BYOM qualifies on
  the Rust engine, not llama.cpp
  ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md))
- [Task BYOM-01](BYOM-01-custom-model-verification-architecture.md) and its
  approved specs in [section 36](../../36-custom-model-verification-and-import.md)
  and `github.com/bajor/unpolar-inference` (`docs/r2-model-requirements.md`)
- [ADR-0037](../../adr/0037-inference-repository.md),
  [ADR-0071](../../adr/0071-r2-custom-model-import-and-free-local-collection-export.md), and
  [ADR-0074](../../adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md)
- [ENG-02](ENG-02-rust-core-and-declarative-build-configurator.md) and
  [ENG-03](ENG-03-independent-tokenizer-and-deterministic-checks.md)
- [MODEL, DEC, TOK, BUILD and PERF gates](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Adapt the `unpolar-inference` engine (`unpolar-core` / `DecisionKit` wrapper
   and `contract/`, raising `contract/VERSION` MAJOR per `MODEL-08` / `REL-02`)
   to generalize the Rust core's `DecisionEngine` beyond `basal-format-2`
   (`BasalRuntime` is gone after ENG-05) and execute both
   `basal-format-2` and the approved generalized declarative decision adapters
   for non-basal models across the configured pluggable backend adapters,
   enforcing the engine-determined GGUF architecture, GGML operator and
   quantization allowlist with zero executable code in model bundles.
2. Implement `StaticAdmissionValidator` in `unpolar-admission` (exposed through
   `DecisionKit`) checking all static criteria without allocating model weights:
   SHA-256 digests, archive bounds (no path traversal, zip-bomb or executable
   files), file caps (`<= 572 MiB` iOS / `<= 858 MiB` macOS, `ADR-0072`),
   `mmap`/no-`mlock`/no-repack envelope flags, declarative prompt schema and
   single-token option codes, `TOK-02` Tier 1 and Tier 2 deterministic
   tokenizer-model compatibility checks, Single Vocab Ownership compatibility,
   `PromptFitPort` context fit, optional calibration schema, and provenance tier
   (*Project-signed* vs *User-imported*), and wire containing-app
   `ModelPreparation` to invoke `unpolar-tokenizer`'s `<= 16 MiB` bounded-RAM
   streaming compiler (`GGUF` / `tokenizer.json` -> read-only `mmap` `.uvocab`
   v1 with `canonical_sha256` verification) before on-device probing.
3. Add the offline macOS/Linux/Windows CLI command `decisions qualify <bundle>`
   (built from the shared Rust core via `engine-build-config.yaml`) running
   streaming `.uvocab` v1 compilation + `TOK-02` Tiers 1–3 (including
   golden-vector and semantic sanity probe) and emitting a structured machine-
   and human-readable diagnostic report for model authors, while documenting
   that CLI output never substitutes for on-device qualification.

## Verification and acceptance

- Native Swift Testing (`@Test`) and CLI tests verify every passing fixture
  (basal and non-basal) and seeded negative fixtures violating each static
  criterion class (over-cap file, executable entry, missing single-token option
  code, `n_ctx` overflow, a ggml `CPU_REPACK` buffer, bad digest, invalid
  calibration).
- `REQ-USER-MODELS` and `REQ-MODEL-ATOMIC` tests stay tagged for `TRACE-01`.
- Existing R1 `basal` bundled defaults keep passing without regression.
