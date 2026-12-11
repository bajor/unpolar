---
id: "L0-02"
trail: L0
repository: github.com/bajor/unpolar-training
depends_on: ["L0-01-bdd", "027-bdd", "P2-01-bdd"]
status: Deferred
tier: Premium
release: R2-or-later
---
# L0-02. Scrub the Civil Comments corpus on the Mac

**[design choice]** `scrub` is the first R2 command. Every later run reads a
corpus that the app's own redaction configuration scrubbed on the Mac and
that carries its scrub record
([section 31.3](../../31-privacy-consent-and-legal-notices.md#313-project-training-corpora),
PRIV-01, LIC-01).

## Read first

- [How to execute R2 cards](../README.md#how-to-execute)
- [Section 31.2](../../31-privacy-consent-and-legal-notices.md#312-redaction-on-the-device-before-storage),
  step 2, and [section 31.3](../../31-privacy-consent-and-legal-notices.md#313-project-training-corpora)
- The `scrub` row of the
  [framework table](../../08-ml-architecture.md#811-open-source-training-framework)
  and its rule 4
- PRIV-01 and LIC-01 in the [gate catalog](../../20-enforcement.md#203-gate-catalog)
- [Task 066b](../../r1-delivery/tasks/066b-training-repository-and-pin.md) for
  `product.lock.json`

## Deliver

1. `local-training scrub`: build the Swift helper from the product commit
   that `product.lock.json` pins, with the app's redaction configuration
   (`NSDataDetector`, the handle pattern and `NLTagger` names), run it on
   macOS over a corpus, and write the scrubbed corpus and its scrub record:
   input and output digests, the product commit, the macOS build, tool
   versions and the count of each kind of finding, never text. The macOS
   build is recorded because the name tagger's model comes with it.
2. The Civil Comments corpus manifest: the pinned source revision and its
   digest, the `approved` register entry, the scrub record's digest and the
   processing record revision of L0-01. The scrubbed corpus can be rebuilt
   from the pinned source, the product commit and the same macOS build, so
   it is kept on the Mac and rebuilt when lost; another build gives a new
   corpus revision. It never enters git (HYG-01).
3. PRIV-01's `scrub` fixtures and LIC-01 over the manifest, in stage T: each
   kind of finding in a synthetic row is replaced, and a manifest without its
   scrub record fails. Apple-only tests carry the `apple` marker (8.11
   rule 4).
4. Add `scrub`'s fixture wall time and peak memory to the HIST-01 entry
   ([task 066f](../../r1-delivery/tasks/066f-training-metrics-history.md)).
5. Adding `scrub` makes two R1 scenarios fail: B4 of
   [066b-bdd](../../r1-delivery/tasks/066b-bdd-training-repository-and-pin.md),
   which lists the R1 command set, and B4 of
   [066e-bdd](../../r1-delivery/tasks/066e-bdd-training-architecture-diagram-skill.md),
   which finds no `scrub` command in the diagram. The owner amends both
   first, under item 4 of
   [when a scenario fails](../../r1-delivery/bdd-follow-ups.md#when-a-behavioral-test-fails),
   so that they name the commands R2 cards have added.

## Verification and evidence

Fixture runs on the `macos` queue with their seeded failures; one full run
on the corpus with its record's counts; two runs give the same output
digest.

## Stop conditions

Never reimplement redaction in Python: the app's redactor is the one
implementation (31.3). If the pinned product commit has no redactor yet
([task 027](../../r1-delivery/tasks/027-native-redaction.md)), stop.

## Acceptance

- The scrubbed corpus, its scrub record and its manifest exist, and two runs
  give one output digest.
- PRIV-01 and LIC-01 fail each seeded fixture.
