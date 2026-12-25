---
type: Issue
id: "BYOM-05"
trail: BYOM
repository: github.com/bajor/unpolar
depends_on: ["BYOM-04", "BYOM-06"]
status: Deferred
release: R3
---
# BYOM-05. Floor-device qualification of reference non-basal custom models and negative suites

**[design choice]** Proves end-to-end on physical floor devices
(`floor-mobile` + `floor-mac`, [ADR-0065](../../adr/0065-single-mobile-floor-device.md))
that the R3 BYOM system admits compliant non-basal models cleanly inside all
budgets and rejects non-compliant models without harming Safari filtering.

## Read first

- [Task BYOM-01](BYOM-01-custom-model-verification-architecture.md) through
  [BYOM-04](BYOM-04-custom-model-import-ui-and-rollback.md)
- [Section 29.8 Validation protocol](../../29-device-performance.md#298-validation-protocol-and-pass-or-fail)
- [Section 36.2 Hard qualification criteria](../../36-custom-model-verification-and-import.md#362-hard-qualification-criteria-unpolar-performance-unpolar-inference-unpolar)

## Deliver

1. Qualify at least one compliant non-basal reference model bundle per platform
   profile (`ios-decision` and `macos-decision`) through the real Safari
   extension handler on `floor-mobile` and `floor-mac`, recording 3-fresh-process
   `ledger_phys_footprint_peak`, per-item latency, clean unload, and rollback
   back to the bundled `basal` default.
2. Run the seeded negative qualification suite on device covering all eight
   criterion classes in section 36.2 (oversized file, dirty memory over cap,
   repack/executable payload, `n_ctx` overflow, `NaN` logits, timeout breach,
   corrupt digest, mixture-of-experts model,
   [ADR-0082](../../adr/0082-dense-models-only-no-moe.md)) and confirm every
   negative candidate is refused while the
   active tuple keeps filtering uninterrupted.
3. Publish the measurement record in `unpolar-architecture` and refresh
   `unpolar-performance`.

## Verification and acceptance

- Physical floor-device records exist for both `floor-mobile` and `floor-mac`
  with zero unhandled Jetsam kills, passing peak memory (`<= 124 MiB` /
  `<= 730 MiB`, `ADR-0072`) and passing rollback journeys.
- Every seeded negative candidate fails admission with its expected reason code,
  and the app shows that reason in readable form (for the MoE candidate,
  `model.architecture.moe`).
