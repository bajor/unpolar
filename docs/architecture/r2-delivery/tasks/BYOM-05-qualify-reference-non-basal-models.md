---
type: Issue
id: "BYOM-05"
trail: BYOM
repository: github.com/bajor/unpolar
depends_on: ["BYOM-04", "BYOM-06"]
status: Deferred
release: R5
---
# BYOM-05. Floor-device qualification of reference non-basal custom models and negative suites

**[design choice]** Proves end-to-end on physical floor devices
(`floor-mobile` + `floor-mac`, [ADR-0065](../../adr/0065-single-mobile-floor-device.md),
plus every R4-shipped non-Apple floor device: `floor-windows`, `floor-linux`,
and `floor-android` unless Android was owner-deferred in `R4-01`)
that the R5 BYOM system admits compliant non-basal models cleanly inside all
budgets and rejects non-compliant models without harming active filtering.

## Read first

- [Task BYOM-01](BYOM-01-custom-model-verification-architecture.md) through
  [BYOM-04](BYOM-04-custom-model-import-ui-and-rollback.md)
- [Section 29.8 Validation protocol](../../29-device-performance.md#298-validation-protocol-and-pass-or-fail)
- [Section 36.2 Hard qualification criteria](../../36-custom-model-verification-and-import.md#362-hard-qualification-criteria-unpolar-performance-unpolar-inference-unpolar)

## Deliver

1. Qualify at least one compliant non-basal reference model bundle per shipped
   platform profile (`ios-decision`, including an offline vocabulary-trimmed
   dense non-basal model per
   [section 36.2.1](../../36-custom-model-verification-and-import.md#3621-vocabulary-size-constraints-and-vocabulary-trimming-ios-and-other-platforms),
   `macos-decision`, and every R4-shipped non-Apple profile: `windows-decision`
   on `floor-windows`, `linux-decision` on `floor-linux`, and
   `android-decision` — including a vocabulary-trimmed dense model — on
   `floor-android` unless Android was owner-deferred in `R4-01`) through the
   real production host (`SafariWebExtensionHandler` / macOS XPC /
   `unpolar-host` / Android companion), recording 3-fresh-process peak memory,
   per-item latency, clean unload, and atomic rollback back to the bundled
   default.
2. Run the seeded negative qualification suite across each shipped profile
   covering all eight criterion classes in section 36.2 (oversized file, dirty
   memory over cap, repack/executable payload, `n_ctx` overflow, unconditional
   over-cap `vocab_size` / `.uvocab` byte size, malformed vocabulary trim
   violating section 36.2.1, `NaN` logits, timeout breach, corrupt digest,
   mixture-of-experts model,
   [ADR-0082](../../adr/0082-dense-models-only-no-moe.md)) and confirm every
   negative candidate is refused while the active tuple keeps filtering
   uninterrupted.
3. Publish the measurement record in `unpolar-architecture` and refresh
   `unpolar-performance`.

## Verification and acceptance

- Physical floor-device records exist for `floor-mobile`, `floor-mac`, and
  every R4-shipped non-Apple floor device (`floor-windows`, `floor-linux`, and
  `floor-android` if not owner-deferred in `R4-01`) with zero unhandled
  Jetsam/LMK kills, passing peak memory (`<= 124 MiB` iOS / `<= 730 MiB` macOS
  per `ADR-0072` and `R4-01`-locked non-Apple caps), and passing activation +
  rollback journeys.
- Every seeded negative candidate fails admission with its expected reason code,
  and the app shows that reason in readable form (for the MoE candidate,
  `model.architecture.moe`).
