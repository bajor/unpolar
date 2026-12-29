---
id: "077"
trail: I
repository: github.com/bajor/unpolar
depends_on: ["076", "BYOM-01", "R4-08"]
status: Deferred
release: R5
---
# 077. Import a user's model, choose per platform and roll back

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md), amended by [ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md) and [ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): this card ships in R5 (gated by `BYOM-01`, after R2 and the owner's June 2027 talk, or earlier if R2 finishes ahead of schedule; ADR-0084), and does not run in R1, R2 or R3.
**Amended, 2026-12-11** ([ADR-0071](../../adr/0071-r2-custom-model-import-and-free-local-collection-export.md)): R5 model import is expanded beyond basal-only models to admit **any custom model** satisfying the hard criteria of [section 36](../../36-custom-model-verification-and-import.md), gated by the hard pre-implementation design blocker [BYOM-01](../../r2-delivery/tasks/BYOM-01-custom-model-verification-architecture.md) and extended by [BYOM-02](../../r2-delivery/tasks/BYOM-02-generalized-decision-contract-and-cli.md)–[BYOM-05](../../r2-delivery/tasks/BYOM-05-qualify-reference-non-basal-models.md).

**[design choice]** A user's model and data are theirs; the app runs the same device qualification checks it runs on its own artifacts.

**[user requirement, 2026-12-21]** The app downloads no model. A project
release or an external model reaches it only as a file the user imports, and
the user chooses on each device which model runs
([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
REQ-MODEL-CHOICE).

## Read first

- [Agent protocol](../agent-protocol.md)
- [Release scope](../../25-roadmap.md#254-releases-after-bootstrap) and [ADR-0034](../../adr/0034-inference-ships-in-r1.md)
- [ADR-0071](../../adr/0071-r2-custom-model-import-and-free-local-collection-export.md), [ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md) and [Section 36: Custom model verification and import](../../36-custom-model-verification-and-import.md)
- [How models reach the app](../../02-product-business-architecture.md#22-how-models-reach-the-app)
- [Model contract and user imports](../../30-inference-placement.md#decision-contract-and-user-imported-models)
- [Signed release and trust](../../32-secure-training-model-delivery.md#324-signed-release-and-trust)
- [MODEL gates](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Implement `ModelArtifactSource` import of project-signed releases (`MODEL-06`)
   and user-imported compliant models (basal-derived or non-basal per `BYOM-01`
   / `BYOM-02`), using the pinned DecisionKit's `ArtifactValidation` /
   `StaticAdmissionValidator` and `OnDeviceQualificationProbe` (`BYOM-03`),
   with no training CLI or producer report required. Sections 8.5 and 36 define
   the admission specification. Signer trust and key enrollment stay in this
   repository (section 32.4).
2. Take files only: the system file picker, AirDrop and the iCloud Drive file
   picker. There is no URL field and no download path; picking a file from
   iCloud Drive is not sync (REQ-CONFIG-SYNC).
3. Let the user choose each platform's model independently among the bundled
   default, every imported project release and every imported external model,
   activate atomically and roll back to the previous tuple or the bundled
   default per device.

## Verification and evidence

MODEL-03's import journey activates a valid fixture model from a file; SEC-01's journey observes no model download; FORM-01's model activation case and the rollback journey pass. An oversized, wrong-profile, non-compliant or corrupted release is refused with its reason (and a project-signed release with an invalid signature is refused under MODEL-06).

## Stop conditions

Do not relax the import contract to admit a fixture, do not add a download or URL import path, and do not let an import start training or require a project account.

## Acceptance

A user can import from a file, choose, activate and roll back a model that passes the project's own checks, offline, separately on each device.
