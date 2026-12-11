---
id: "077"
trail: I
repository: github.com/bajor/unpolar
depends_on: ["076"]
status: Deferred
---
# 077. Import a user's model, choose per platform and roll back

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card ships in R2 Free after the owner's June 2027 talk ([ADR-0059](../../adr/0059-r2-capture-sync-and-free-model-import.md), [ADR-0071](../../adr/0071-r2-custom-model-import-and-free-local-collection-export.md)).
**Amended, 2026-12-11** ([ADR-0071](../../adr/0071-r2-custom-model-import-and-free-local-collection-export.md)): R2 model import is expanded beyond basal-only models to admit **any custom model** satisfying the hard criteria of [section 36](../../36-custom-model-verification-and-import.md), gated by the hard pre-implementation design blocker [BYOM-01](../../r2-delivery/tasks/BYOM-01-custom-model-verification-architecture.md) and extended by [BYOM-02](../../r2-delivery/tasks/BYOM-02-generalized-decision-contract-and-cli.md)–[BYOM-05](../../r2-delivery/tasks/BYOM-05-qualify-reference-non-basal-models.md).

**[design choice]** A user's model and data are theirs; the app runs the same device qualification checks it runs on its own artifacts.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Release scope](../../25-roadmap.md#254-releases-after-bootstrap) and [ADR-0034](../../adr/0034-inference-ships-in-r1.md)
- [ADR-0071](../../adr/0071-r2-custom-model-import-and-free-local-collection-export.md) and [Section 36: Custom model verification and import](../../36-custom-model-verification-and-import.md)
- [Model contract and user imports](../../30-inference-placement.md#decision-contract-and-user-imported-models)
- [Secure delivery](../../32-secure-training-model-delivery.md)
- [MODEL and SEC gates](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Implement `ModelArtifactSource` import of project-signed releases (`MODEL-06`)
   and user-imported compliant models (basal-derived or non-basal per `BYOM-01`
   / `BYOM-02`), using the pinned DecisionKit's `ArtifactValidation` /
   `StaticAdmissionValidator` and `OnDeviceQualificationProbe` (`BYOM-03`),
   with no training CLI or producer report required. Sections 8.5 and 36 define
   the admission specification. Signer trust and key enrollment stay in this
   repository (section 32.4).
2. Let the user choose each platform's model independently, activate atomically
   and roll back to the previous tuple or the starting model per device.
3. Apply the download and trust rules of section 32 to a fetched release.

## Verification and evidence

MODEL-03's import journey activates a valid fixture model from a file; SEC-02 covers the download path; FORM-01's model activation case and the rollback journey pass. An oversized, wrong-profile, non-compliant or corrupted release is refused with its reason (and a project-signed release with an invalid signature is refused under MODEL-06).

## Stop conditions

Do not relax the import contract to admit a fixture, and do not let an import start training or require a project account.

## Acceptance

A user can import, choose, activate and roll back a model that passes the project's own checks, offline.
