---
id: "002-bdd"
trail: A
repository: github.com/bajor/unpolar
depends_on: ["002"]
verifies: "002"
status: Withdrawn
release: R2
---
# 002-bdd. Gherkin scenarios for 002: Undo, removal and statistics

**Withdrawn, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): unpolar has no Premium and collects no data in any release, so this card does not run. The following material records the earlier design.

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R2, which ships after R1 and before the owner's talk in June 2027 ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and does not run in R1.

**[user requirement, 2026-11-29 UTC]** Show with Gherkin scenarios that the
merged task [002](002-undo-and-removal-semantics.md) left one set of undo,
removal and statistics rules that every document states the same way, under
the [follow-up protocol](../bdd-follow-ups.md). The task changed documents
only, so every scenario reads `docs/architecture/` at the commit under
test.

## Read first

- [Follow-up protocol](../bdd-follow-ups.md)
- [Task 002](002-undo-and-removal-semantics.md) and the sources its Read
  first lists

## Behavior scenarios

Every scenario carries `@task-002`.

- **B1.** Given the trace of task 002 (mark, sample fill, undo, replay, new
  mark, remove one row, remove-all), when each step's payload, pair and
  counter state is looked up in the data rules, section 31.7 and the PAIR-01
  and VIEW-01 cases, then every document names the same state, including for
  a late sample after deletion.
- **B2.** Given the undo rule, when it is looked up in the data rules, the
  flows and the gate cases, then each says that undo removes the mark and its
  OK sample, and none keeps a payload as an exclusion.
- **B3.** Given single-row removal, pair incompleteness, remove-all and the
  tombstone, when each is looked up, then one section defines it and the
  others link to that section, and the tombstone's listed fields hold no
  stored text.
- **B4.** Given the statistics of section 31.7, when its counters are read,
  then each has a label and a meaning, the weekly time buckets are specified,
  and policy expiry is counted apart from manual removal.
- **B5.** Given a user whose acceptance is missing, outdated or withdrawn,
  when erasure is looked up for that user, then erasure and the retention
  controls stay available without a new acceptance.
- **B6.** Given the retention policy, when its default is read, then
  automatic expiry is off by default and is described as removal the user
  authorized.

## Architecture scenarios

- **A1.** Given the PAIR-01 and VIEW-01 rows of the catalog, when their undo
  and removal cases are compared with the data rules, then they link to the
  data rules and state no different outcome.
- **A2.** Given finding F01 of the
  [2026-11-14 review](../../research/2026-11-14-architecture-review.md#f01-undo-removal-or-exclusion),
  when it is read, then its historical text is kept and it links to its
  current resolution.
- **A3.** Given the commit under test, when `make check-fast` runs its
  documentation checks, then no link, anchor or REQ reference is broken.

## Seeded deviations

On disposable branches:

- Let one document keep the OK sample after undo: B2 fails.
- Count expired rows together with removed rows: B4 fails.
- Remove the link from F01 to its resolution: A2 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B6, A1 to A3 and the deviations above. Judgment the documents leave to the
owner, such as whether a withdrawal question needed an owner decision, is
listed in the handoff as having no observation point.
