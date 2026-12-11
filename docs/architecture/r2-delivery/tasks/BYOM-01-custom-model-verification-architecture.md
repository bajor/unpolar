---
type: Issue
id: "BYOM-01"
trail: BYOM
repository: github.com/bajor/unpolar-architecture
depends_on: ["065-bdd"]
owner_gate: true
status: Deferred
tier: Free
release: R2
---
# BYOM-01. Complete and approve the custom-model (non-basal) verification and import architecture

**[user requirement, 2026-12-11 UTC]** **HARD PRE-IMPLEMENTATION BLOCKER FOR R2.**
No R2 implementation card (`BYOM-02`+, `COL-01`+, `DTI-01`+, `P2-01`+, `L0-01`+)
may start until this design card is completed and explicitly approved by the
owner ([ADR-0071](../../adr/0071-r2-custom-model-import-and-free-local-collection-export.md),
[section 36](../../36-custom-model-verification-and-import.md)).

## Read first

- [ADR-0071](../../adr/0071-r2-custom-model-import-and-free-local-collection-export.md)
- [Section 36: Custom model verification and import](../../36-custom-model-verification-and-import.md)
- [Section 29: Device performance](../../29-device-performance.md) and
  [Section 30: Inference placement](../../30-inference-placement.md)
- [Section 32: Secure delivery](../../32-secure-training-model-delivery.md) and
  [Section 35: Deterministic inference](../../35-deterministic-inference.md)
- [`unpolar-performance`](https://bajor.github.io/unpolar-performance/) limit
  explanations and measured baselines
- `github.com/bajor/unpolar-inference` R2 engine prerequisite document
  (`docs/r2-model-requirements.md`)

## Deliver

1. Complete [section 36](../../36-custom-model-verification-and-import.md) and
   the mirrored `github.com/bajor/unpolar-inference/docs/r2-model-requirements.md`
   engine specification by closing every open design question in
   [section 36.4](../../36-custom-model-verification-and-import.md#364-open-design-questions-blocking-r2-implementation-byom-01):
   - **Generalized declarative decision contract:** exact manifest/adapter
     schema mapping `Question + 2..5 Answers + Post State` to single-token
     option probabilities on arbitrary non-basal models without executable code
     or free-text generation (App Review 2.5.2).
   - **Inference engine adaptation & engine-side capability matrix
     (`unpolar-inference`):** exact decoupling of `DecisionEngine`,
     `DecisionContract`, and `ModelAdmission` from `BasalRuntime` format-2; the
     machine-readable GGUF architecture, GGML operator and quantization
     allowlist determined by the compiled `unpolar-inference` runtime (with
     read-only `mmap`, `use_extra_bufts = false`, zero `mlock`, and
     single-sequence `llama_decode`); the `contract/VERSION` v2+ MAJOR bump
     schema; and custom-model `PreparationStamp` semantics preserving R1's
     5-field invariant (`MODEL-03`).
   - **Admitted runtime scope:** explicit owner decision on `llama.cpp` GGUF
     only vs adding a bundled Core ML adapter for R2.
   - **Latency qualification policy:** exact hard-reject vs user-acknowledged
     warning thresholds under the 5,000 ms p95 budget and handling of models
     without `llama_memory_seq_cp` state reuse.
   - **On-device probe execution parity:** exact iOS/iPadOS protocol accounting
     for app-vs-handler footprint delta and Jetsam-kill `probe_in_progress`
     marker semantics.
   - **Filter compatibility across tokenizer swaps:** exact `PromptFitPort`
     behavior when an imported model's tokenizer overflows an existing saved
     filter or changes supported scripts beyond EN/PL.
   - **Bundle format, archive bounds, trust tiers and DTI reporting:** canonical
     bundle schema, `SEC-02` archive limits, separation of *Project-signed* vs
     *User-imported* provenance, and determinism status rules (`DEC-03`).
2. Add the versioned custom-model bundle JSON schema under `docs/specs/` (and
   the corresponding engine-capability contract draft in `unpolar-inference`)
   and update the [gate catalog](../../20-enforcement.md#203-gate-catalog) with
   exact failure codes and seeded negative tests covering all seven criterion
   classes of [section 36.2](../../36-custom-model-verification-and-import.md#362-hard-qualification-criteria-unpolar-performance-unpolar-inference-unpolar).
3. Record explicit owner approval on every decision in `docs/36` and
   `unpolar-inference/docs/r2-model-requirements.md`, and refresh
   `unpolar-performance` via `refresh-limits`.

## Verification and acceptance

- `verify_architecture.py all`, `next_ticket.py --check` and strict
  `verify_performance_sync.py all` pass with zero errors.
- Every open question in section 36.4 has a written, owner-approved decision
  and a corresponding enforcement gate in section 20.
- R1 constraints (`ADR-0055`) remain untouched.

## Stop conditions

Do not begin implementing `BYOM-02`+, `COL-01`+, `DTI-01`+ or `P2-01`+ while
any section 36.4 decision remains open or unapproved by the owner.
