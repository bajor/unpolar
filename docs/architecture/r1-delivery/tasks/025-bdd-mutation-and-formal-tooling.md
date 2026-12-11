---
id: "025-bdd"
trail: C
repository: github.com/bajor/unpolar
depends_on: []
verifies: "025"
status: Merged
merged_into: "025"
---
# 025-bdd. Behavioral spec for 025: Mutation and formal tooling

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `025` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `025`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC; amended 2026-12-09 by ADR-0064]** Verify with
behavioral tests that [025](025-mutation-and-formal-tooling.md) gives the
selected mutation and formal tools reproducible success and failure evidence,
wired into `unpolar-nightly` (nightly stage `N`, removed from R1 PR blocking
per ADR-0064) with real failure propagation, under the
[inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 025](025-mutation-and-formal-tooling.md) and the sources its Read
  first lists

## Behavior checks

Every behavioral check carries `@task-025` and runs on the small nonempty fixture
targets and the bounded state-machine fixture.

- **B1.** Given a TypeScript and a Swift fixture target, each with a
  behavioral mutant that its assertion detects, when MUT-01 runs, then the
  TypeScript mutant is killed (`stryker`) and the Swift mutant runs under
  task `025`'s `muter` qualification (`continue-on-error: true` until qualified
  against Swift 6.3.3 `@Test` per ADR-0064).
- **B2.** Given a compile-invalid mutant, when MUT-01 runs, then it is not
  counted as killed.
- **B3.** Given a mutation run that times out, when the required validation
  runs, then it does not pass.
- **B4.** Given the state-machine fixture with an invariant violation, when
  FORM-01 runs, then it reports a counterexample; given a model that explores
  zero states, then FORM-01 fails.
- **B5.** Given the generated `unpolar-nightly` selection, when the committed
  `nightly.yml` drops the nightly `MUT-01` or `FORM-01` (`make check-formal-canary`
  in R1) step of a registered canary, then GEN-01 fails naming the step a
  fresh generation writes (while PR builds remain unblocked per ADR-0064).

## Architecture checks

- **A1.** Given the recorded qualification, when its tool versions are
  compared with the pins the bootstrap installs, then they are the same
  versions.
- **A2.** Given the recorded qualification, when it is compared with
  [section 27.4](../../27-functional-core-verification.md#274-mutation-testing-nightly--r2)
  and the MUT-01 and FORM-01 rows of the catalog, then the tools, bounds and
  stages agree.

## Seeded deviations

On disposable branches:

- Count a compile error as a kill: B2 fails.
- Let a run with zero explored states pass: B4 fails.
- Make GEN-01 skip comparing the committed `nightly.yml` with a fresh
  generation: B5 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1, A2 and the deviations above. These canaries prove the tools, not
the R2+ local-capture model (deferred task `033`) or R1 activation states (`072a`).
