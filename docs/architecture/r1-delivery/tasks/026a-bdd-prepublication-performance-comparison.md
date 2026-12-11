---
id: "026a-bdd"
trail: C
repository: github.com/bajor/unpolar
depends_on: []
verifies: "026a"
status: Merged
merged_into: "026a"
---
# 026a-bdd. Behavioral spec for 026a: Pre-publication performance comparison

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `026a` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `026a`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC; amended 2026-12-09 by ADR-0064 and 2026-12-10 by ADR-0065]**
Verify with behavioral tests that [026a](026a-prepublication-performance-comparison.md)
enforces `PERF-09` on `main`, nightly, release, and `perf/*` GitHub Actions
`device-lab` runs (`floor-mobile` + `floor-mac`, never blocking local ordinary
`pre-push` or docs-only changes) and fails reproducibly on named defects,
under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 026a](026a-prepublication-performance-comparison.md) and the sources
  its Read first lists

## Behavior checks

Every behavioral check carries `@task-026a`; B1 and B2 also carry `@REQ-EFFICIENCY`.

- **B1.** Given pinned main and candidate builds, when
  `make check-r1-performance` compares them on each floor device, then each
  delivered case reports its delta against its device baseline under the
  noise handling of section 29.8 (`@device`).
- **B2.** Given a candidate with a seeded slowdown that stays under its hard
  cap, when the comparison runs, then it fails naming the case and the
  device (`@device`).
- **B3.** Given a stale baseline, an omitted device and a missing exploratory
  record, when the check runs, then each makes it nonpassing, naming the
  missing input.
- **B4.** Given repeated lifecycle transitions of the inert extension, when
  the indirect-risk exploration runs, then retained memory and message
  counts are recorded with the candidate's identities (`@device`).
- **B5.** Given a measurement that cannot be taken, when the record is
  written, then it is recorded as blocked, never as a zero-cost result.

## Architecture checks

- **A1.** Given an app-affecting change on `main`, nightly, release, or a
  `perf/*` branch, when `make check-r1-performance` runs via `perf-check` or
  the GitHub Actions `device-lab` step (`017b`), then both compare on the same
  identities and reach the same outcome (while ordinary local `pre-push` and
  docs-only changes stay unblocked per ADR-0064, `@device`).
- **A2.** Given a comparison whose candidate record comes from a simulator,
  when the check runs, then it rejects that record as a device row.
- **A3.** Given the launch/idle and inert-extension comparison cases this task
  delivers, when they are listed, then none loads unscheduled collection or
  training dependencies (`REL-01`).

## Seeded deviations

On disposable branches:

- Widen the regression tolerance in the check: B2 fails.
- Accept a stale baseline: B3 fails.
- Let a simulator record fill a device row: A2 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1 to A3 and the deviations above. The official schema validation of
the generated CI runs on the GitHub Actions runner, so the handoff records it.
