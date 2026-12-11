---
id: "D-01"
trail: D
repository: github.com/bajor/unpolar-training
depends_on: ["BYOM-01", "065-bdd", "L0-08"]
status: Deferred
tier: Free
release: R2
---
# D-01. Publish every bundled model on Hugging Face

**[user requirement, 2026-12-01 UTC]** Every default model the app ships is
published on Hugging Face. **[owner decision, 2026-12-10]** Public GitHub
Releases (`github.com/bajor/unpolar-inference`) host R1 `pico-t` and
engine releases, upstream stock models (`Remek/basal-omni-pico-GGUF`) are used
read-only from Hugging Face, and **no models are published to Hugging Face in
R1** because the project trains no own models in R1
([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md),
[ADR-0067](../../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md));
Hugging Face publication in this card applies starting in R2+ once
`unpolar-training` builds and releases project-trained models.
**[design choice]** Each project-trained release is published byte
for byte as the app bundles it, in a public repository of the project, so
anyone can download, check and reuse the exact model a release runs. Run
outputs and other releases stay private
([ADR-0050](../../adr/0050-runpod-training-and-device-tests.md), decision 6).

## Read first

- [How to execute R2 cards](../README.md#how-to-execute)
- [Task L0-08](L0-08-ledger-and-run-publication.md), whose upload and
  Keychain token handling this card reuses
- [Task P16](../../r1-delivery/tasks/P16-release-manifest-and-notes.md), the
  release manifest, and [task 071](../../r1-delivery/tasks/071-ios-default-derivation.md),
  which derives `pico-t`
- The model rows of the [license register](../../14-licensing-strategy.md#models-and-tools)
- MODEL-09 and HYG-01 in the [gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. `ops/publish-bundled <release-manifest>` on the Mac: for each model
   artifact the manifest lists as bundled, check every file of its tuple
   that the app bundles against the manifest's SHA-256, upload the files to
   that model's public repository, and tag the new revision with the app
   version. A later app release adds a revision; an earlier one is never
   overwritten, so every shipped app's model stays downloadable.
2. Write each model card from the manifest and the records: license,
   NOTICE and the Qwen attribution section 14 requires; the lineage; the
   SHA-256 and size of every file; the app versions that bundle it; and:
   - for stock pico, that the files are an unmodified copy of the upstream
     repository at the revision the manifest records, with a link to it;
   - for `pico-t`, the derivation record and both MODEL-05 numbers of
     task 071, the corpus divergence stated as reported, not as within
     tolerance;
   - for a model trained by the pipeline (from L2), its measurement record
     (REQ-MEASURED-RELEASE).
3. Once `unpolar-training` ships project-trained bundled models in R2+ (R1
   uses stock `pico` read-only from upstream Hugging Face and distributes
   `pico-t` via GitHub Releases on `github.com/bajor/unpolar-inference`
   with zero Hugging Face upload), publish the R2+ bundled defaults at the
   revision of the released manifest and record each repository URL and revision
   in the handoff for task D-02.

## Verification and evidence

`ops` tests against a fake Hugging Face API: a file whose digest differs
from the manifest, a model the manifest does not list as bundled, and a
card missing the license or attribution are each refused before any
upload. For the R1 defaults, download every published file without a token
and compare its SHA-256 and size with the manifest; record the commands and
results in the handoff.

## Stop conditions

The owner creates the public repositories and their organization; never
create a repository, change a visibility or use a token from a pod. Publish
nothing the app does not bundle. A model trained on a corpus is published
only when the processing record of
[section 31.9](../../31-privacy-consent-and-legal-notices.md#319-processing-authority-and-external-admission)
covers its public release; stock pico and `pico-t` read no corpus.

## Acceptance

- Every project-trained bundled model from the released R2+ manifest is public
  on Hugging Face with the manifest bytes and digests, each with its model
  card (R1 publishes nothing to Hugging Face per ADR-0067).
- Each seeded case is refused before any upload.
