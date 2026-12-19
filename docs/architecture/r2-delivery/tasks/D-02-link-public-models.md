---
id: "D-02"
trail: D
repository: github.com/bajor/unpolar
depends_on: ["D-01"]
status: Deferred
tier: Free
release: R2
---
# D-02. Link the public models from the release and the website

**[user requirement, 2026-12-01 UTC]** The project website links every
model the app ships on Hugging Face. **[design choice]** The link is
recorded once, in the release manifest, and the release stops when a
bundled model is not public with the same bytes, so a new default, such as
a dataset-tuned one from L2, cannot ship unpublished.

## Read first

- [How to execute R2 cards](../README.md#how-to-execute)
- [Task D-01](D-01-publish-bundled-models.md) and its handoff
- [Task P16](../../r1-delivery/tasks/P16-release-manifest-and-notes.md) and
  [task 061a](../../r1-delivery/tasks/061a-project-website.md), the website
- MODEL-09 and WEB-01 in the [gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Add `public_copy` to each bundled model artifact in the release
   manifest: the Hugging Face repository URL, the revision and the path of
   each file. `tools/repo release-manifest` refuses a bundled model without
   one.
2. Show the link and revision next to each model on the website's licenses
   page, read from the manifest (WEB-01).
3. Add `tools/repo check-published-models` and run it in the release
   pipeline as MODEL-09.

## Verification and evidence

MODEL-09 on fixtures with a fake Hugging Face host: a private or missing
repository, one changed byte, a model card without the license or
attribution, and a licenses page without the link each fail. Run it once on
the R1 manifest against the real repositories of task D-01 and record the
result in the handoff.

## Stop conditions

Do not upload anything here; task D-01's command on the Mac does. Do not
create or change a repository or its visibility.

## Acceptance

- The release manifest and the website link both R1 defaults to their
  public copies, and MODEL-09 passes on the R1 manifest.
- Each seeded case fails MODEL-09.
