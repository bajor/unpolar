---
id: "L0-02"
trail: L0
repository: github.com/bajor/unpolar-post-training
depends_on: ["L0-01"]
status: Deferred
release: R4
---
# L0-02. Scrub the Civil Comments corpus on the Mac

**Moved to R4, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): the project's open model tuning and the publication of its models ship in R4; this card does not run in R1, R2 or R3.

**[design choice]** `scrub` is the first R4 command. Every later run reads a
corpus that the training repository's own redaction configuration scrubbed
on the Mac and that carries its scrub record
([section 31.3](../../31-privacy-consent-and-legal-notices.md#313-project-training-corpora),
PRIV-01, LIC-01). The app stores no captured content and has no redactor, so
this card waits for no app card
([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
decision 9).

## Read first

- [How to execute R2, R3 and R4 cards](../README.md#how-to-execute)
- [Section 31.3](../../31-privacy-consent-and-legal-notices.md#313-project-training-corpora)
- The `scrub` row of the
  [framework table](../../08-ml-architecture.md#811-open-source-training-framework)
  and its rule 4
- PRIV-01 and LIC-01 in the [gate catalog](../../20-enforcement.md#203-gate-catalog)
- [Task 066b](../../r1-delivery/tasks/066b-training-repository-and-pin.md) for
  the repository and its locks

## Deliver

1. The redaction configuration in the training repository: the
   `NSDataDetector` types, the handle pattern and the `NLTagger` name scheme
   that section 31.3 lists, in one protected file that only `scrub` reads.
2. `local-training scrub`: build the repository's Swift helper, run it on
   macOS over a corpus with that configuration, and write the scrubbed corpus
   and its scrub record: input and output digests, the framework commit, the
   configuration's digest, the macOS build, tool versions and the count of
   each kind of finding, never text. The macOS build is recorded because the
   name tagger's model comes with it.
3. The Civil Comments corpus manifest: the pinned source revision and its
   digest, the `approved` register entry, the scrub record's digest and the
   processing record revision of L0-01. The scrubbed corpus can be rebuilt
   from the pinned source, the framework commit and the same macOS build, so
   it is kept on the Mac and rebuilt when lost; another build gives a new
   corpus revision. It never enters git (HYG-01).
4. PRIV-01's `scrub` fixtures and LIC-01 over the manifest, in stage T: each
   kind of finding in a synthetic row of each language is replaced, recall is
   reported per class and language, redaction is idempotent, and a manifest
   without its scrub record fails. Apple-only tests carry the `apple` marker
   (8.11 rule 4).
5. Add `scrub`'s fixture wall time and peak memory to the HIST-01 entry
   ([task 066f](../../r1-delivery/tasks/066f-training-metrics-history.md)).
6. Adding `scrub` makes two scenarios fail: B4 of
   [066b-bdd](../../r1-delivery/tasks/066b-bdd-training-repository-and-pin.md),
   which lists 066b's command set, and B4 of
   [066e-bdd](../../r1-delivery/tasks/066e-bdd-training-architecture-diagram-skill.md),
   which finds no `scrub` command in the diagram. The owner amends both
   first, under item 4 of
   [when a scenario fails](../../r1-delivery/bdd-follow-ups.md#when-a-behavioral-test-fails),
   so that they name the commands the L0 and L1 cards have added.

## Verification and evidence

Fixture runs on the `macos` queue with their seeded failures; one full run
on the corpus with its record's counts; two runs give the same output
digest.

## Stop conditions

Never implement redaction in Python: the Swift helper with Apple's data
detector and name tagger is the one implementation (31.3). Never call
`NLTagger.requestAssets` (PRIV-01). The scrub does not certify anonymity:
the Polish names the tagger cannot find stay visible in the recall report.

## Acceptance

- The redaction configuration, the scrubbed corpus, its scrub record and its
  manifest exist, and two runs give one output digest.
- PRIV-01 and LIC-01 fail each seeded fixture.
