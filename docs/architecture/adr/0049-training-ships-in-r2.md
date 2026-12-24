---
type: ADR
status: Proposed
amends: "0034 (decision 2 and its rejected renumbering)"
amended_by: "0058 (Premium collection and training scope), 0071 (moves opt-in collection/sync/self-export to R2 Free and moves all Premium features to R3), 0081 (training ships in R3)"
---
# ADR-0049: Export and training ship in R2

**Amended on 2026-12-06 UTC by [ADR-0058](0058-premium-collection-and-training.md):**
collection and fine-tuning are Premium-only product features in R2 or later.
Earlier free collection/self-hosted product scope and Premium-after-R2 timing
below are historical; other decisions stand.

## Context

[ADR-0034](0034-inference-ships-in-r1.md) moved the scope of R2 (inference,
user filters and model management) into R1 on 2026-11-24. It retired R2 as a
stage and kept the number of R3, the release with the export and the
training framework. It rejected renumbering R3 to R2, because that would
change the meaning of "R3" in merged ADRs, trails and reviews for a tidier
sequence.

Since then the plan has had two free releases called R1 and R3. Every
document that lists the releases carries a row for one that does not exist,
and the registry rejects `R2`, the value a reader expects for the next
milestone.

**[user requirement, 2026-12-01]** The product owner asked to merge R2 and
R3 into R2.

## Decision

1. **The release after R1 is R2.** It holds exactly the scope that the
   [release matrix](../25-roadmap.md#254-releases-after-bootstrap) listed
   under R3 until 2026-12-01: `training-export`; the framework's `scrub`,
   `cluster`, `train`, `derive`, `measure`, `check` and `package` with the
   app guide; dataset-tuned starting models; self-hosted personal training;
   the measurement against the original
   ([ADR-0047](0047-measured-training-and-premium-model-history.md)); the
   comparison with earlier releases
   ([ADR-0048](0048-compare-with-earlier-releases.md)); and suggested
   filters. No requirement, gate case or module moves between releases. Only
   the name changes.
2. **R3 is no longer a release name [design choice].** The registry's
   `target_release` and each module's `release` take `R1` or `R2`
   ([section 5.4](../05-monorepo.md#54-module-registry)), and REL-01 rejects
   `R3` like any other value that names no release. Premium still starts
   only after R1 and R2 are complete.
3. **Live documents use the new name, and dated records keep their text
   [design choice].** The numbered sections, `docs/specs/`, the agent
   templates, the R1 backlog, the README and the undated device protocol in
   `docs/research/` say R2 where they said R3. ADRs, dated research notes and
   measurements record what was decided or measured on their date, and they
   are not rewritten, as ADR-0034 did for the records before it. The roadmap
   states how to read them: in ADR-0001 to ADR-0048, apart from amendment
   notes dated 2026-12-01 or later, and in a record or trail dated before
   2026-12-01, "R2" means scope now listed under R1, and
   "R3" means scope now listed under R2, except iCloud sync, which
   [ADR-0043](0043-icloud-sync-ships-in-r1.md) moved into R1 on 2026-11-29.

## Consequences

1. The risk that ADR-0034 named now applies. "R3" in an older ADR, trail or
   review means R2, and "R2" in those records means part of R1. One rule
   resolves both, and it has one home, the roadmap.
2. The renaming edits release names only. Two references were already wrong
   and are corrected rather than renamed: the configuration history in
   section 7 and the sync in the README's reading list have been R1 since
   ADR-0043.
3. Task cards, gate scopes and registry examples name R2. A trail created
   before 2026-12-01 keeps its title; the date rule resolves it.

## Alternatives

- **Keep R1 and R3 (ADR-0034).** Rejected by the owner on 2026-12-01.
- **Rename inside the dated records too.** Rejected: an ADR or a measurement
  is evidence of what was decided or measured on its date, and renaming
  inside it would make it use a name that did not mean that scope then.
