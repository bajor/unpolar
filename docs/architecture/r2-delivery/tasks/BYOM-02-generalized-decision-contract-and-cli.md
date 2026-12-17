---
type: Issue
id: "BYOM-02"
trail: BYOM
repository: github.com/bajor/unpolar-inference
depends_on: ["BYOM-01", "065-bdd"]
status: Deferred
tier: Free
release: R2
---
# BYOM-02. Generalized non-basal decision contract, static validator and `decisions qualify` CLI

**[user requirement, 2026-12-11 UTC; design choice for split]** Implements
layers (1) and (2) of
[section 36.3](../../36-custom-model-verification-and-import.md#363-high-level-4-layer-verification-and-import-system)
using the owner-approved specification from
[BYOM-01](BYOM-01-custom-model-verification-architecture.md).

## Read first

- [Task BYOM-01](BYOM-01-custom-model-verification-architecture.md) and its
  approved specs in [section 36](../../36-custom-model-verification-and-import.md)
  and `github.com/bajor/unpolar-inference` (`docs/r2-model-requirements.md`)
- [ADR-0037](../../adr/0037-inference-repository.md) and
  [ADR-0071](../../adr/0071-r2-custom-model-import-and-free-local-collection-export.md)
- [MODEL, DEC, TOK and PERF gates](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Adapt the `unpolar-inference` engine (`DecisionKit` and `contract/`, raising
   `contract/VERSION` MAJOR per `MODEL-08` / `REL-02`) to decouple
   `DecisionEngine` from `BasalRuntime` format-2 and execute both
   `basal-format-2` and the approved generalized declarative decision adapters
   for non-basal models, enforcing the engine-determined GGUF architecture,
   GGML operator and quantization allowlist with zero executable code in model
   bundles.
2. Implement `StaticAdmissionValidator` in `DecisionKit` checking all static
   criteria without allocating model weights: SHA-256 digests, archive bounds
   (no path traversal, zip-bomb or executable files), file caps (`<= 572 MiB`
   iOS / `<= 858 MiB` macOS, `ADR-0072`), `mmap`/no-`mlock`/no-repack envelope flags,
   declarative prompt schema and single-token option codes, `PromptFitPort`
   context fit, optional calibration schema, and provenance tier
   (*Project-signed* vs *User-imported*).
3. Add the offline macOS/Linux CLI command `decisions qualify <bundle>`
   emitting a structured machine- and human-readable diagnostic report for
   model authors, while documenting that CLI output never substitutes for
   on-device qualification.

## Verification and acceptance

- Native Swift Testing (`@Test`) and CLI tests verify every passing fixture
  (basal and non-basal) and seeded negative fixtures violating each static
  criterion class (over-cap file, executable entry, missing single-token option
  code, `n_ctx` overflow, `use_extra_bufts = true`, bad digest, invalid
  calibration).
- `REQ-USER-MODELS` and `REQ-MODEL-ATOMIC` tests stay tagged for `TRACE-01`.
- Existing R1 `basal` bundled defaults keep passing without regression.
