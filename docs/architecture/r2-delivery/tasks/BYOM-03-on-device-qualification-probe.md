---
type: Issue
id: "BYOM-03"
trail: BYOM
repository: github.com/bajor/unpolar-inference
depends_on: ["BYOM-02"]
status: Deferred
tier: Free
release: R2
---
# BYOM-03. Isolated crash-safe on-device qualification probe

**[design choice]** Implements layer (3) of
[section 36.3](../../36-custom-model-verification-and-import.md#363-high-level-4-layer-verification-and-import-system):
measuring a candidate custom model on the user's actual iPhone, iPad or Mac
before atomic activation, without risking the working active model.

## Read first

- [Task BYOM-01](BYOM-01-custom-model-verification-architecture.md) and
  [Task BYOM-02](BYOM-02-generalized-decision-contract-and-cli.md)
- [Section 36.2 and 36.3](../../36-custom-model-verification-and-import.md#362-hard-qualification-criteria-unpolar-performance-unpolar-inference-unpolar)
- [Section 29.9 Runtime governor](../../29-device-performance.md#299-runtime-governor)
- [Section 35 Deterministic inference](../../35-deterministic-inference.md)

## Deliver

1. Implement `OnDeviceQualificationProbe` in `DecisionKit` with atomic
   `probe_in_progress` marker persistence:
   - Writes the candidate digest marker before loading weights and clears it
     only after clean unload; if the OS kills the process via Jetsam mid-probe,
     the next launch detects the marker, permanently rejects that candidate
     digest for exceeding memory and preserves the previously active tuple.
   - Measures real `ledger_phys_footprint_peak` during `mmap` load, context
     allocation and fixture decode against the profile cap (`<= 124 MiB` iOS /
     `<= 730 MiB` macOS XPC service, `ADR-0072`, accounting for the approved BYOM-01 app-vs-handler
     parity rule and governor headroom).
   - Verifies numerical validity (`MODEL-05`: finite logits, probabilities sum
     to `1.0` across 2–5 options), `TOK-02` Tier 3 golden-vector and semantic
     sanity probe (catching mismatched same-`vocab_size` tokenizers on
     metadata-free weight files), Single Vocab Ownership memory compliance
     (mapping the pre-compiled `.uvocab` v1 read-only via `mmap` with zero JSON
     DOM parse and zero duplicate in-RAM vocabulary), cold-load time
     (`< 15,000 ms`), per-item prefill + N-question latency, same-device
     repeatability (`DEC-03` status), and clean post-free memory release
     (`<= 20 MiB` fragmentation gate **[design choice, ADR-0064, ADR-0072]**
     against the `5.70 MiB` **[verified, M-2026-12-09]** measured baseline).
2. Return a structured `QualificationVerdict` (`Admitted`, `AdmittedWithWarnings`,
   or `Rejected(reasons)`) with measured numbers and clear user-facing
   explanations for every criterion.

## Verification and acceptance

- Automated unit and device-lab tests confirm: a valid non-basal candidate
  returns `Admitted` with recorded peak memory and latency; a seeded memory
  overflow, `NaN` logit, slow timeout failure, or simulated mid-probe Jetsam
  termination returns `Rejected` and never modifies the active `ModelTuple`.
