---
type: Issue
id: "BYOM-03"
trail: BYOM
repository: github.com/bajor/unpolar-inference
depends_on: ["BYOM-02"]
status: Deferred
release: R5
---
# BYOM-03. Isolated crash-safe on-device qualification probe

**[design choice]** Implements layer (3) of
[section 36.3](../../36-custom-model-verification-and-import.md#363-high-level-4-layer-verification-and-import-system):
measuring a candidate custom model on the user's actual device (iPhone, iPad,
Mac, and every R4-shipped non-Apple platform: Windows 11, Linux, and
non-deferred Android) before atomic activation, without risking the working
active model.

## Read first

- [Task BYOM-01](BYOM-01-custom-model-verification-architecture.md) and
  [Task BYOM-02](BYOM-02-generalized-decision-contract-and-cli.md)
- [Section 36.2 and 36.3](../../36-custom-model-verification-and-import.md#362-hard-qualification-criteria-unpolar-performance-unpolar-inference-unpolar)
- [Section 29.9 Runtime governor](../../29-device-performance.md#299-runtime-governor)

## Deliver

1. Implement `OnDeviceQualificationProbe` in `DecisionKit` with atomic
   `probe_in_progress` marker persistence:
   - Writes the candidate digest marker before loading weights and clears it
     only after clean unload; if the OS kills the process via Jetsam (or the
     user force-quits) mid-probe, the next launch detects the marker, records
     `InterruptedProbe` and **refuses automatic resume** (`NoAutoResumeCrashLoop`,
     matching [FV-04](FV-04-product-tla-jetsam-probe-activation-sync-and-skill.md))
     while preserving the previously active tuple. An explicit user-initiated
     retry remains allowed only after a clear warning explaining that the
     previous qualification attempt was terminated for memory/crash pressure;
     never auto-resume a crashed candidate.
   - Measures the platform's authoritative peak-memory metric during `mmap`
     load, context allocation and fixture decode against the profile's locked
     cap: on Apple profiles, `ledger_phys_footprint_peak` (`<= 124 MiB` iOS /
     `<= 730 MiB` macOS XPC service, `ADR-0072`, accounting for the approved
     BYOM-01 app-vs-handler parity rule and governor headroom); on non-Apple
     R4 profiles, the profile-specific memory metric and refusal cap locked by
     [`R4-01`](R4-01-r4-cross-platform-browser-limits-and-hardware-floor-study.md)
     (peak RSS/PSS and Android LMK headroom on non-deferred `android-decision`;
     peak RSS and Vulkan VRAM/host budget on `windows-decision` and
     `linux-decision`).
   - Verifies numerical validity (`MODEL-05`: finite logits, probabilities sum
     to `1.0` across 2–5 options, plus standalone `BYOM-01` forward-pass
     semantic sanity probes catching severely broken weight mappings on
     parentless imports), `TOK-02` Tier 3 tokenizer-only golden-vector and
     `PromptFitPort` checks (verifying trimmed and untrimmed vocabularies
     preserve `PromptFitPort` context fit on the bundle's declared languages
     without a model forward pass per
     [section 36.2.1](../../36-custom-model-verification-and-import.md#3621-vocabulary-size-constraints-and-vocabulary-trimming-ios-and-other-platforms)), Single Vocab Ownership memory compliance
     (mapping the pre-compiled `.uvocab` v1 read-only via `mmap` with zero JSON
     DOM parse and zero duplicate in-RAM vocabulary), cold-load time
     (`< 15,000 ms`), per-item prefill + N-question latency, and clean post-free
     memory release (`<= 20 MiB` fragmentation gate **[design choice, ADR-0064,
     ADR-0072]** against the `5.70 MiB` **[verified, M-2026-12-09]** measured
     baseline).
2. Return a structured `QualificationVerdict` (`Admitted`, `AdmittedWithWarnings`,
   or `Rejected(reasons)`) with measured numbers and clear user-facing
   explanations for every criterion.

## Verification and acceptance

- Automated unit and device-lab tests confirm: a valid non-basal candidate
  returns `Admitted` with recorded peak memory and latency; a seeded memory
  overflow, `NaN` logit, or slow timeout failure returns `Rejected` and never
  modifies the active `ModelTuple`; a simulated mid-probe Jetsam termination
  yields `InterruptedProbe` on next launch, refuses automatic resume
  (`NoAutoResumeCrashLoop`), preserves the previously active `ModelTuple`, and
  permits retry only on explicit user action after warning.
