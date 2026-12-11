---
id: "003-bdd"
trail: A
repository: github.com/bajor/unpolar-architecture
depends_on: []
verifies: "003"
status: Merged
merged_into: "003"
---
# 003-bdd. Behavioral spec for 003: Consent and site-state freshness

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `003` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` documentation/spec checks directly with card `003` in `github.com/bajor/unpolar-architecture` ([ADR-0067](../../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md)).

**[user requirement, 2026-11-29 UTC]** Verify that
[003](003-authoritative-state-freshness.md) gives every lifecycle case a
bounded refresh mechanism, and that no cached browser state can authorize
reading or filtering after durable authorization changes, under the
[inline test protocol](../bdd-follow-ups.md). The task updates architecture
documents only.

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 003](003-authoritative-state-freshness.md) and the sources its Read
  first lists

## Behavior checks

Every behavioral check carries `@task-003`.

- **B1.** Given the lifecycle cases of task 003 (an app-side change while
  Safari stays visible on macOS, a new tab with a cached background, a return
  from another app, and native or background termination), when each is
  looked up in the freshness contract, then it names a bounded mechanism, a
  gate and the task 023 experiment that closes it.
- **B2.** Given disablement or withdrawal before dispatch, during processing
  and before presentation, when each interleaving is looked up, then it names
  the deciding authority and the expected page behavior, and the native check
  immediately before applying a decision or dim decides last.
- **B3.** Given cached browser state, when it is looked up as a source of
  authorization, then it authorizes no reading, inference, or presentation
  after the durable authorization changed.
- **B4.** Given the refresh mechanisms, when each is read, then none relies
  on an app-to-page push, constant polling or an always-running app.
- **B5.** Given stopping page extraction and preventing stale inference or
  dimming, when both are looked up, then each has its own mechanism and its own
  gate.

## Architecture checks

- **A1.** Given the SITE-01, LEGAL-01 and PERF-06 rows of the catalog, when
  their message counts are compared with the counts the contract proposes,
  then they agree.
- **A2.** Given each Safari assumption the contract lists for task 023, when
  it is read, then it is either marked unverified or cites the task 023
  observation that verified it.
- **A3.** Given the commit under test, when `verify-unpolar-architecture` runs,
  then no link, anchor or REQ reference is broken.

## Seeded deviations

On disposable branches:

- Let cached background state authorize reading or dimming after withdrawal: B3 fails.
- Add constant polling as a refresh mechanism: B4 fails.
- Mark a Safari mechanism verified without a task 023 observation: A2 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1 to A3 and the deviations above. Whether a case needed a narrow owner
decision is judgment, listed in the handoff as having no observation point.
