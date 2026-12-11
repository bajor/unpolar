---
id: "022-bdd"
trail: C
repository: github.com/bajor/unpolar
depends_on: []
verifies: "022"
status: Merged
merged_into: "022"
---
# 022-bdd. Behavioral spec for 022: Apple build and smoke jobs

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `022` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `022`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that the
merged task [022](022-apple-build-and-smoke-jobs.md) runs real target
behavior on declared destinations and reports correct failures, never a
successful wrapper command, under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 022](022-apple-build-and-smoke-jobs.md) and the sources its Read
  first lists

## Behavior checks

Every behavioral check carries `@task-022`; B4 also carries `@REQ-INFORMED-CONSENT`.

- **B1.** Given a seeded compiler warning, when the APL-01 job builds the iOS
  simulator and native macOS destinations, then the build of each
  destination fails naming the file.
- **B2.** Given a failing smoke assertion, when the SMK-01 job runs, then it
  fails, and its exit status, raw output and `.xcresult` identity name the
  exact commit.
- **B3.** Given an empty test selector, and a job whose destination is
  missing, when each runs, then it fails instead of passing.
- **B4.** Given the inert app with no consent, when the smoke journey
  launches it, then it shows the absent-consent state, the typed bridge
  response arrives, and nothing is collected.
- **B5.** Given a change outside the Apple dependency closure, when jobs are
  selected, then no Apple job runs; given a change inside it, then the Apple
  jobs run.

## Architecture checks

- **A1.** Given the build and test targets, when they run, then each names
  its destination explicitly, and the iPad destination coverage the matrix
  requires is recorded.
- **A2.** Given the generated steps, when GEN-01 runs, then APL-01 and
  SMK-01 each have a step whose label names them.

## Seeded deviations

On disposable branches:

- Turn warnings as errors off for one destination: B1 fails.
- Drop the `.xcresult` identity from the job output: B2 fails.
- Let a job with an empty selector pass: B3 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1, A2 and the deviations above. The official schema validation of the
changed pipeline runs on the GitHub Actions runner, so the handoff records it.
