---
type: Issue
id: "BYOM-04"
trail: BYOM
repository: github.com/bajor/unpolar
depends_on: ["BYOM-03", "077"]
status: Deferred
release: R5
---
# BYOM-04. Custom model import UX, provenance disclosure, filter fit check and atomic rollback

**[user requirement, 2026-12-11 UTC]** Integrates `StaticAdmissionValidator`
(`BYOM-02`) and `OnDeviceQualificationProbe` (`BYOM-03`) into `unpolar`
across iOS/iPadOS, macOS, and every non-Apple host shipped in R4
(`unpolar-host` on Windows/Linux, and the Android companion app when Android
is admitted by `R4-01`, preserving the explicit Android deferral rule) on top
of card [077](../../r1-delivery/tasks/077-model-import-and-rollback.md).

## Read first

- [Task BYOM-01](BYOM-01-custom-model-verification-architecture.md),
  [BYOM-02](BYOM-02-generalized-decision-contract-and-cli.md),
  [BYOM-03](BYOM-03-on-device-qualification-probe.md)
- [Task 077](../../r1-delivery/tasks/077-model-import-and-rollback.md)
- [Section 32 Secure delivery](../../32-secure-training-model-delivery.md) and
  [Section 36](../../36-custom-model-verification-and-import.md)

## Deliver

1. Wire `ModelArtifactSource` in `model-management` to accept both
   project-signed releases (`MODEL-06`) and user-imported compliant non-basal
   models, as files only (file picker, AirDrop or the iCloud Drive file
   picker), offline and with zero payment, account or developer approval
   (`REQ-USER-MODELS`, `REQ-FREE`). There is no URL import: the app downloads
   no model ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).
2. Surface the full qualification report in the app UI before activation:
   - Measured peak memory vs platform cap, artifact size, load time, item
     latency, supported languages/scripts, calibration status (*Uncalibrated*
     badge when `T = 1.0` default is used), and provenance (*Project-signed* vs
     *User-imported*).
   - When rejected, show the exact failed criteria and why (never silently
     relax limits).
   - Run `PromptFitPort` against existing saved domain filters on that device
     and apply the `BYOM-01` compatibility flow before activating.
3. Enforce atomic `ModelTuple` activation (`REQ-MODEL-ATOMIC`), per-platform
   independent selection (Mac, iPhone/iPad, and each R4-shipped desktop/Android
   profile) among the bundled default, imported project releases and imported
   external models (`REQ-MODEL-CHOICE`), one-tap rollback to the previous tuple
   or bundled default, and automatic fail-open + rollback prompt if an
   imported model causes repeated runtime Jetsam/LMK kills or governor pauses.

## Verification and acceptance

- Product integration and UI journeys verify: importing and activating a valid
  non-basal model offline; rejecting an over-cap or malformed bundle with
  actionable reasons while keeping the previous model active; rolling back
  atomically; and recovering automatically after a seeded handler crash loop.
