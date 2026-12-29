---
id: "D-01"
trail: D
repository: github.com/bajor/unpolar-post-training
depends_on: ["BYOM-01", "065a", "L0-08"]
status: Deferred
release: R6
---
# D-01. Publish every bundled model and every project release on Hugging Face

**Moved to R6, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): the project's open model tuning and the publication of its models ship in R6; this card does not run in R1, R2, R3, R4 or R5.

**[user requirement, 2026-12-01 UTC]** Every default model the app ships is
published on Hugging Face. **[owner decision, 2026-12-10]** Public GitHub
Releases (`github.com/bajor/unpolar-inference`) host R1 `pico-t` and
engine releases, upstream stock models (`Remek/basal-omni-pico-GGUF`) are used
read-only from Hugging Face, and **no models are published to Hugging Face in
R1** because the project trains no own models in R1
([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md),
[ADR-0067](../../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md));
**amended on 2026-12-19 UTC by [ADR-0077](../../adr/0077-r1-post-training-repo-bf16-q4-quantization-and-hf-publication.md):**
late-R1 card [071f](../../r1-delivery/tasks/071f-publish-r1-picot-q4-huggingface.md)
publishes the weight-preserving R1 `pico-t` (`Q4_K_M` + 40k trimmed vocabulary)
on public Hugging Face from the Mac via `github.com/bajor/unpolar-post-training`,
while this card extends Hugging Face publication and `MODEL-09` in R6 to
project-trained models.
**[user requirement, 2026-12-21 UTC]** Every project release is public,
with what is needed to repeat it: the signed release file, the framework
tag, the recipe and constants, the dataset revisions and digests, the run
report, the measurement record, the datasheet and the model card
(REQ-OPEN-TRAINING, OPEN-01,
[ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).
The user downloads the release file and imports it; the app downloads
nothing (task 077).
**[design choice]** Each bundled model is published byte for byte as the
app bundles it, in a public repository of the project, so anyone can
download, check and reuse the exact model a release runs.

## Read first

- [How to execute R2–R8 cards](../README.md#how-to-execute)
- [Task L0-08](L0-08-ledger-and-run-publication.md), whose upload and
  Keychain token handling this card reuses
- [Task P16](../../r1-delivery/tasks/P16-release-manifest-and-notes.md), the
  release manifest, and [task 071](../../r1-delivery/tasks/071-ios-default-derivation.md),
  which derives `pico-t`
- [Section 8.7](../../08-ml-architecture.md#87-model-release-record) and
  [section 8.8](../../08-ml-architecture.md#88-open-model-tuning-on-public-datasets)
- The model and dataset rows of the [license register](../../14-licensing-strategy.md#models-and-tools)
- MODEL-09, OPEN-01 and HYG-01 in the [gate catalog](../../20-enforcement.md#203-gate-catalog)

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
3. For each project release (from L2), the publication step of `ops/publish-run`
   uploads, beside the signed release file, the framework tag, the recipe and
   constants file with its digest, each dataset's source revision and
   digest, the run report, the measurement record, a datasheet for each
   dataset it read and the model card, and refuses a release missing one of
   them (OPEN-01). Each published revision is tagged with the release's
   version and never overwritten.
4. Once `unpolar-post-training` ships project-trained bundled models (late R1
   card [071f](../../r1-delivery/tasks/071f-publish-r1-picot-q4-huggingface.md)
   already publishes quantized 4-bit `pico-t` to public Hugging Face from the
   Mac per [ADR-0077](../../adr/0077-r1-post-training-repo-bf16-q4-quantization-and-hf-publication.md),
   while R1 uses stock `pico` read-only from upstream Hugging Face), publish
   the remaining R6 bundled defaults and project-trained releases at the
   revision of the released manifest and record each repository URL and
   revision in the handoff for task D-02 (`SG-10`).

## Verification and evidence

`ops` tests against a fake Hugging Face API: a file whose digest differs
from the manifest, a model the manifest does not list as bundled, a card
missing the license or attribution, a project release missing one of
OPEN-01's files, and a private target repository are each refused before any
upload. For the bundled defaults, download every published file without a
token and compare its SHA-256 and size with the manifest; record the
commands and results in the handoff.

## Stop conditions

The owner creates the public repositories and their organization; never
create a repository, change a visibility or use a token from a pod. A model
trained on a corpus is published only when the processing record of
[section 31.9](../../31-privacy-consent-and-legal-notices.md#319-processing-authority-and-external-admission)
covers its public release; stock pico and `pico-t` read no corpus.

## Acceptance

- Every bundled model from the released manifest is public on Hugging Face
  with the manifest bytes and digests, each with its model card (extending
  late-R1 `071f`'s public 4-bit `pico-t` publication per
  [ADR-0077](../../adr/0077-r1-post-training-repo-bf16-q4-quantization-and-hf-publication.md)
  to all remaining R6 tuned releases and links).
- Every project release is public with all of OPEN-01's files.
- Each seeded case is refused before any upload.
