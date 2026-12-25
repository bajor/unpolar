---
type: Architecture View
status: Withdrawn
---
# 35. Deterministic inference pipeline (Withdrawn)

**Withdrawn on 2026-12-24 UTC by
[ADR-0083](adr/0083-withdraw-deterministic-inference.md).** The owner removed
the deterministic-inference assumption (`REQ-DETERMINISTIC-INFERENCE`, gate
`DEC-03`, and R2 track `DTI`: `DTI-01`..`DTI-03`) from the architecture because
bit-identical repeatability across repeated runs of a model is not critical to
the product or to the R2 Rust engine.

What remains in force:

- **`MODEL-05`** ([section 20.3](20-enforcement.md#203-gate-catalog)): finite
  option probabilities within `0.01` of the reference engine / frozen
  `llama.cpp b12110` fixtures, with zero text sampling.
- **Cross-item state isolation** (`EngineSessionIsolation.tla`, `FORM-01`,
  [FV-03](r2-delivery/tasks/FV-03-uvocab-kani-fuzz-dti-tla-tcb01-and-engine-skill.md)):
  KV and Gated DeltaNet state never leaks between items (`A, B, A`) and a
  canceled generation never overwrites results.
- **Deterministic non-inference invariants:** `TOK-02` tokenizer checks,
  `Static Arena` `verify_plan` (`ADR-0080`), `PromptFit` capping (`BUDGET-04`),
  and deterministic test suites.

Earlier research notes ([`0001-inference-nondeterminism.md`](research/0001-inference-nondeterminism.md))
and superseded [ADR-0061](adr/0061-deterministic-inference-in-r2.md) remain
archived as historical records.
