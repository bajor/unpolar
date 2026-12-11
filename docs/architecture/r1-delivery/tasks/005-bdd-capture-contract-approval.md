---
id: "005-bdd"
trail: A
repository: github.com/bajor/unpolar-architecture
depends_on: []
verifies: "005"
status: Merged
merged_into: "005"
---
# 005-bdd. Behavioral spec for 005: Inference scope and architecture approval

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `005` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16) and updated per [ADR-0055](../../adr/0055-inference-only-until-dss-2027.md) and [ADR-0067](../../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md). Implement these verification checks directly inside card `005` in `github.com/bajor/unpolar-architecture`.

**[user requirement, 2026-11-29 UTC; amended 2026-12-10]** Verify that
[005](005-capture-contract-approval.md) separates decided R1 inference behavior
from deferred R2 Free opt-in collection measurements (steps 1 and 2 deferred to
R2 with `027`–`029`, `ADR-0071`), keeps R1 notices truthful about local inference only,
and records owner architecture approval in `github.com/bajor/unpolar-architecture`.

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 005](005-capture-contract-approval.md) and the sources its Read first
  lists

## Behavior checks

Every check carries `@task-005`.

- **B1.** Given the R1 contracts, when the bounded storage profile is read,
  then it is model-independent and tied to R1 local inference (steps 1–2
  redaction/capture hashing remain explicitly deferred to R2 Free, `ADR-0071`).
- **B2.** Given the R1 statuses and notices, when they are compared with the
  release matrix of section 25.4, then none claims collection, sync, export, or
  any capability the matrix does not give R1.

## Architecture checks

- **A1.** Given each R1 contract rule, when it is looked up, then one section
  states it and the others link to that section.
- **A2.** Given the commit under test, when `verify-unpolar-architecture` runs,
  then no link, anchor, or REQ reference is broken.

## Seeded deviations

On disposable branches:

- Claim R1 captures user browsing history in notices: B2 fails.
- Break a relative link or anchor in an updated R1 doc: A2 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1, B2,
A1, A2 and the deviations above. The owner's architecture approval is recorded
on the change.
