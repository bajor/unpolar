---
id: "L0-01"
trail: L0
repository: github.com/bajor/unpolar-post-training
depends_on: ["066e-bdd", "066f-bdd", "071-bdd", "BYOM-01", "PERF-R2-01", "POL-R2-01", "CI-R2-01"]
status: Deferred
release: R4
---
# L0-01. Name RunPod and Hugging Face in the corpus processing record

**Moved to R4, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): the project's open model tuning and the publication of its models ship in R4; this card does not run in R1, R2 or R3.

**[design choice]** No corpus is processed until its processing record
covers every place it and what is derived from it will be held, the Mac
included
([ADR-0050](../../adr/0050-runpod-training-and-device-tests.md),
[section 31.3](../../31-privacy-consent-and-legal-notices.md#313-project-training-corpora)).
This is the owner's decision card.

## Read first

- [How to execute R2, R3 and R4 cards](../README.md#how-to-execute) and the
  [agent protocol](../../r1-delivery/agent-protocol.md)
- [Section 31.3](../../31-privacy-consent-and-legal-notices.md#313-project-training-corpora)
  and [section 31.9](../../31-privacy-consent-and-legal-notices.md#319-processing-authority-and-external-admission)
- DATA-01, LIC-01 and RUN-01 in the
  [gate catalog](../../20-enforcement.md#203-gate-catalog)
- The Civil Comments row of the
  [register](../../14-licensing-strategy.md#commercial-use-register)

## Deliver

1. The privacy owner writes the 31.9 record for the project's processing of
   the Civil Comments corpus, from the scrub on the Mac onwards: the project
   as controller; RunPod as the processor of the corpus on pods and on any
   RunPod storage the runner uses; Hugging Face as the processor of the run
   outputs, which derive from the corpus, and as the public host of every
   release trained on it (OPEN-01, D-01); the subjects, purpose, fields, the
   Article 6 basis that 31.3 proposes, substantiated, the Article 9
   assessment, each processor's Article 28 terms with their version and
   date, international access, and retention. Pod storage ends when the
   runner terminates the pod; a stopped pod would keep its volume disk.
   Run outputs stay until the owner deletes them.
2. Bind the approved record to the corpus. The corpus policy in the training
   repository names the record's revision digest and the processors it
   lists, and DATA-01's corpus half fails a corpus manifest that names no
   record or a stale revision. The runner reads the same binding before a
   pod starts (L0-04, RUN-01).

## Verification and evidence

Seeded manifests: one without a record and one with the previous revision.
Each fails DATA-01 and names the field. Record the approval with the privacy
owner's role and the date; keep contract text outside git.

## Stop conditions

The agent prepares the record's facts and does not decide. If the basis
cannot be substantiated, stop: the corpus is not processed at all, on the
Mac or on a pod, and the affected processing is postponed (31.9). If only a
processor's terms cannot be obtained, nothing goes to that processor.

## Acceptance

- The record is approved, and its revision digest and processors are bound
  to the corpus policy.
- Each seeded manifest fails DATA-01 naming the field.
