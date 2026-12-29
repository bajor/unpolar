---
id: "L0-08"
trail: L0
repository: github.com/bajor/unpolar-post-training
depends_on: ["L0-07"]
status: Deferred
release: R6
---
# L0-08. Run ledger and run publication

**Moved to R6, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): the project's open model tuning and the publication of its models ship in R6; this card does not run in R1, R2, R3, R4 or R5.

**[design choice]** Every run leaves one ledger row and one folder of
outputs in the project's private Hugging Face repositories, published from
the Mac, so any two runs can be found and compared later
([ADR-0050](../../adr/0050-runpod-training-and-device-tests.md), decision 6).
A run is not a release: from L2, every project release is published in
the project's public Hugging Face repositories with its framework tag,
recipe and constants, dataset revisions and digests, run report,
measurement record, datasheet and model card (REQ-OPEN-TRAINING, OPEN-01,
[task D-01](D-01-publish-bundled-models.md)).

## Read first

- [How to execute R2–R8 cards](../README.md#how-to-execute)
- [ADR-0050](../../adr/0050-runpod-training-and-device-tests.md)
- HYG-01, HIST-01 and RUN-01 in the
  [gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. `ops/publish-run <run>` on the Mac: check every output's digest, upload
   the outputs (GGUFs, calibration file, records and run report) to the
   private model repository under `runs/<run-id>/`, and append one row to the
   private dataset repository that holds the ledger. The owner creates both
   repositories.
2. The ledger row's JSON schema, one row per run in every outcome, so a
   failed or lost run is recorded too: run ID, outcome, UTC times,
   framework commit, image digest, toolchain lock digest (zero mandatory
   `basal` tag per [ADR-0090](../../adr/0090-decouple-from-basal-from-r2-onward.md)),
   constants file digest, study manifest digest, input digests, GPU type,
   cloud type, GPU-hours, hourly price, cost, output digests with the
   repository revision, the run report's digest and, when there are any,
   device results. It has no text field, and `ops/publish-run` refuses a run
   whose row does not validate (RUN-01's ledger cases).
3. The Hugging Face write token stays on the Mac in the Keychain; it is
   never in a manifest and never on a pod (RUN-01).
4. The ledger holds quality numbers only through the run report's digest.
   Nothing from it enters `docs/measurements/history/` (HIST-01).

## Verification and evidence

A fixture run published to a test repository, and its row validated against
the schema. Seeded: an output whose digest does not match refuses the
upload, and a row with a text field fails the schema.

## Stop conditions

Never write weights to git (HYG-01), never publish from a pod and never
change a repository's visibility; that is the owner's choice.

## Acceptance

- A fixture run is published and its ledger row validates.
- Each seeded case fails.
