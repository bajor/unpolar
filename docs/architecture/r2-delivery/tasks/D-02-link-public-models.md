---
id: "D-02"
trail: D
repository: github.com/bajor/unpolar
depends_on: ["D-01"]
status: Deferred
release: R4
---
# D-02. Link the public models from the release and the website

**Moved to R4, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): the project's open model tuning and the publication of its models ship in R4; this card does not run in R1, R2 or R3.

**[user requirement, 2026-12-01 UTC]** The project website links every
model the app ships on Hugging Face. **[user requirement, 2026-12-21 UTC]**
It also links every project release, so a user can download the release
file and import it into the app
([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).
**[design choice]** The link is recorded once, in the release manifest for
a bundled model and in the release's own record for a project release, and
the release stops when a bundled model or a project release is not public
with the same bytes and OPEN-01's files, so a new default, such as a
dataset-tuned one from L2, cannot ship unpublished.

## Read first

- [How to execute R2, R3 and R4 cards](../README.md#how-to-execute)
- [Task D-01](D-01-publish-bundled-models.md) and its handoff
- [Task P16](../../r1-delivery/tasks/P16-release-manifest-and-notes.md) and
  [task 061a](../../r1-delivery/tasks/061a-project-website.md), the website
- MODEL-09, OPEN-01 and WEB-01 in the [gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Add `public_copy` to each bundled model artifact in the release
   manifest: the Hugging Face repository URL, the revision and the path of
   each file. `tools/repo release-manifest` refuses a bundled model without
   one.
2. Show the link and revision next to each bundled model on the website's
   licenses page, read from the manifest (WEB-01).
3. Add a models page to the website that lists every project release with
   its release file, model card, datasheet, run report and measurement
   record links and the steps to import it (task 077), read from the
   releases' records (WEB-01).
4. Add `tools/repo check-published-models` and run it in the release
   pipeline as MODEL-09, including OPEN-01's check that a project release's
   public copy holds every file.

## Verification and evidence

MODEL-09 on fixtures with a fake Hugging Face host: a private or missing
repository, one changed byte, a model card without the license or
attribution, a licenses page without the link, and a project release whose
public copy lacks one of OPEN-01's files each fail. Run it once on the
released manifest against the real repositories of task D-01 and record the
result in the handoff.

## Stop conditions

Do not upload anything here; task D-01's commands on the Mac do. Do not
create or change a repository or its visibility.

## Acceptance

- The release manifest and the website link every bundled model to its
  public copy, the website lists every project release, and MODEL-09 passes
  on the released manifest.
- Each seeded case fails MODEL-09.
