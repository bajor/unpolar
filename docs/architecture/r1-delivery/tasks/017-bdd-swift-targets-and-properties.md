---
id: "017-bdd"
trail: C
repository: github.com/bajor/unpolar
depends_on: []
verifies: "017"
status: Merged
merged_into: "017"
---
# 017-bdd. Behavioral spec for 017: Swift targets and property testing

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `017` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `017`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that the
merged task [017](017-swift-targets-and-properties.md) runs real Swift tests
and properties under strict settings, and mechanically rejects the named
dependency and purity violations, under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 017](017-swift-targets-and-properties.md) and the sources its Read
  first lists

## Behavior checks

Every behavioral check carries `@task-017` and runs the maintained native check on a
fixture target.

- **B1.** Given a fixture target with one compiler warning, when the native
  check runs, then it fails naming the file (TYPE-01).
- **B2.** Given a Domain target that reads the clock, and another that
  re-exports an IO dependency, when the native check runs, then PURE-01 fails
  naming the file and the API.
- **B3.** Given a Domain function that mutates an aliased input, when the
  native check runs, then the function does not pass the declared pure
  subset.
- **B4.** Given the property library's small value invariant with a seeded
  failure, when it runs twice with the recorded seed, then it fails both
  times with the same shrunk counterexample (PROP-01).
- **B5.** Given a target whose test selection is empty, when `swift test`
  runs through the native check, then the check fails instead of reporting
  success.

## Architecture checks

- **A1.** Given the root Swift package, when its targets are listed, then
  each target belongs to a module in `modules.yaml`, and none is a
  training, export or CloudKit sync target (REL-01).
- **A2.** Given task 018's app and extension targets with the package
  integrated, when they are built, then they build under Swift 6 strict
  concurrency with warnings as errors.
- **A3.** Given the lock change that pins the property library, when the
  protected-path policy check runs on it, then it reports
  `Package.resolved`, so the build waits for a maintainer (PKG-01).

## Seeded deviations

On disposable branches:

- Turn warnings as errors off: B1 fails.
- Allow `Date()` in a Domain target: B2 fails.
- Drop the recorded seed from property failures: B4 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1 to A3 and the deviations above.
