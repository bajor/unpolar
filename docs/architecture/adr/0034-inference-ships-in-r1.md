---
type: ADR
status: Proposed
amends: "0025, 0029, 0032 (release timing only, not their design decisions)"
amended_by: "0043 (iCloud sync ships in R1), 0049 (export and training ship in R2), 0055 (R1 inference-only until DSS 2027), 0063 (no iCloud sync in R1), 0064 (macOS-only fallback if pico-t fails qualification, replacing consequence 3)"
---
# ADR-0034: Inference, user filters and model management ship in R1

**Amended on 2026-11-29 by [ADR-0043](0043-icloud-sync-ships-in-r1.md):** iCloud sync and the configuration history ship in R1, and R3 keeps the export and the training framework; REL-01 rejects an R1 export or training dependency instead of a sync one. The text below is kept as decided then.

**Amended on 2026-12-01 by [ADR-0049](0049-training-ships-in-r2.md):** the owner merged R2 and R3 into R2, so the release this record calls R3 is now R2, and decision 2's choice to keep the number R3 no longer holds. The text below is kept as decided then.

## Context

The [release matrix](../25-roadmap.md#254-releases-after-bootstrap) of
2026-11-17 split the free product into three releases: R1 collected and
showed the user's own data with no model, R2 added inference, the filter
editor and `model-management`, and R3 added sync, export and training. R2 was
separated because its central question was open: no basal model was known to
fit the iOS extension handler, and the architecture carried the gap as a
release blocker in [section 03](../03-system-context.md) and
[section 18](../18-risks-and-unknowns.md).

The feasibility tier of the decision-runtime spike closed that question on
2026-11-24
([M-2026-11-24](../measurements/2026-11-24-decision-runtime-spike/index.md)).
`pico-t` exists, is 575,619,136 bytes, and peaked at 118.3 MB on the floor
iPad against the 130 MB cap over three fresh processes; the footprint that had
been unexplained turned out to be the Metal backend and the vocabulary, both
of which the architecture now controls; one decoded state serves every filter
of an item; and the cost of an item is the state prefill once plus about
170 ms per filter. Stock pico remains the Mac model and fits no iOS
configuration measured.

With the open question answered, the product owner asked on 2026-11-24 to
deliver inference in the first release rather than after it.

## Decision

**[user requirement, 2026-11-24]**

1. **R1 ships what R1 and R2 held.** The first release adds
   `content-filtering` inference and dim or reveal, `filter-settings` user
   filters with the editor, "Try it" and the starter library, and
   `model-management` with `BasalRuntime`, the bundled prebuilt platform
   defaults, provenance, validated user imports, independent platform choice,
   atomic activation and rollback. Collection keeps every rule it had.
2. **R2 retires as a stage.** It is not renumbered into R3, and R3 keeps its
   number and its scope: sync, export and the training framework. The
   roadmap records the mapping so that an earlier document, ADR or trail
   saying "R2" still resolves. No requirement moves into R1 that was not
   already scheduled for R1 or R2.
3. **Nothing moves earlier than its evidence.** The qualifying tier of the
   decision-runtime spike
   ([section 30.10](../30-inference-placement.md#3010-the-decision-runtime-spike))
   still gates both profiles, now inside R1. Every inference gate that was
   scheduled for R2 is scheduled for R1 at the same strength: MODEL-01 to
   MODEL-07, DEC-01, DEC-02, FILTER-01, TOK-01, inference PERF-01 and
   PERF-08, BUDGET-03, the model schema of CON-02, SEC-02 and the model
   activation case of FORM-01. A release with a `null` applicable budget
   still fails (section 29.8).
4. **Training stays out of R1 [design choice].** Distillation, dataset
   tuning, personal training, clustering, sync and export remain R3. The one
   exception is the exception R2 already had: the project's one-time
   vocabulary trim that produces the iOS default is a conversion of published
   weights, not training, and it runs outside the app
   ([section 8.10](../08-ml-architecture.md#810-one-training-derived-ios-model)).
   If `pico-t` fails the qualifying tier, the fallback is a distilled student,
   which is an early training step and needs its own product-owner decision;
   until then iPhone and iPad ship without inference rather than with an
   unqualified model.
5. **REL-01 changes direction, not strength.** It no longer proves that R1
   carries no model assets or runtime. It proves that R1 carries no training,
   sync or export code, that the model assets it carries are the scheduled
   prebuilt defaults, and that each release retains the protections of the
   ones before it ([section 20](../20-enforcement.md#203-gate-catalog)).

## Consequences

1. The first submission now depends on the qualifying device run, the
   production `BasalRuntime` and DEC-01's conformance against the basal
   engine. The feasibility tier set no budget value and qualifies nothing, so
   R1 cannot ship on it.
2. Two risks that were R2 blockers become R1 blockers: compatible prebuilt
   defaults for both profiles, and the inference runtime and its envelope
   ([section 18](../18-risks-and-unknowns.md)).
3. iPhone and iPad can ship collection without inference if `pico-t` does not
   qualify. That is a smaller first release on those platforms, not a delay of
   the whole release, and the governor already keeps items visible when no
   model is available (section 29.9).
4. The R1 backlog grows by one group for the inference, filter and model work.
   Its collection groups keep their order and their contents.
5. Documents that said "before R2" now say "before R1". The ADRs that
   predate this one keep their text; this record amends their release timing
   only, and the roadmap is the authority on scope.

## Alternatives

- **Keep R2 separate.** Rejected by the owner: the reason for the split was
  the open iOS question, and it is answered.
- **Renumber R3 to R2.** Rejected: it would silently change the meaning of
  "R3" in merged ADRs, trails, the 2026-11-14 review and 92 references, for a
  tidier sequence and no product benefit.
- **Move training into R1 as well.** Rejected: it is unrelated to the spike,
  it needs a Polish corpus the register does not admit
  ([section 18](../18-risks-and-unknowns.md)), and the owner asked only for the
  R2 scope.
