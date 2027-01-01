---
id: "066c-bdd"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: []
verifies: "066c"
status: Merged
merged_into: "066c"
---
# 066c-bdd. Behavioral spec for 066c: Inference repository and its pipeline

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `066c` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16) and [ADR-0067](../../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md). Implement the `B*`/`A*` behavioral tests directly using native Swift Testing (`@Test`) inside card `066c`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC; amended 2026-12-10]** Verify that
[066c](066c-inference-repository.md) creates `github.com/bajor/unpolar-inference`
whose gates (`LINT-01` suppression bans, `SIZE-01`, `PURE-01`, `HYG-01`,
`LIC-01`, `SKL-01`, `SKL-02`, `OSS-01`) hold from the first merge, which depends on neither the
product nor the training repository, which qualifies SwiftPM/Xcode resolution
via the public HTTPS release mirror `github.com/bajor/unpolar-inference`
(as primary SwiftPM source, alongside `entire://`), and which can tag a
contract version on its own, under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 066c](066c-inference-repository.md) and the sources its Read first
  lists

## Behavior checks

Every behavioral check carries `@task-066c`, and A3 carries
`@REQ-COMMERCIAL-USE` and `@REQ-OPEN-SOURCE`.

- **B1.** Given a staged inline lint suppression (`swiftlint:disable`) and a
  1,001-line Swift file, when `make check-fast` / `pre-commit` runs, then
  `LINT-01` and `SIZE-01` fail naming each file (while docstrings and FFI
  safety comments pass).
- **B2.** Given a `Date()` call added to `DecisionContract`, and in a
  separate fixture to `ModelAdmission`, when `make check-fast` runs, then
  PURE-01 fails naming the file and the call.
- **B3.** Given a committed model weight file, when the hygiene check runs,
  then HYG-01 fails naming the file.
- **B4.** Given the package at the commit under test, when built and resolved
  via `swift package resolve` / `xcodebuild -resolvePackageDependencies`, then
  it provides `DecisionContract`, `ModelAdmission`, `BasalRuntime`,
  `ModelPreparation` (plus `DecisionKit`'s `PrivacyInfo.xcprivacy` resource
  bundle declaring `C617.1`, `35F9.1`, `NSPrivacyTracking = false`), and the
  `decisions` / `bench` targets, and its observed
  resolution route over `github.com/bajor/unpolar-inference` (primary
  HTTPS mirror) and `entire://` (local dev, ADR-0067) is recorded.
- **B5.** Given a fixture history in which a merge to `main` raises
  `contract/VERSION`, when the pipeline's tagging step runs on it, then it
  tags a MAJOR version with no step that waits for an app release; given a
  docs-only merge that touches no shipped path, then it tags nothing
  (reconciled with task 078b's MINOR release on shipped-path merges,
  [ADR-0064](../../adr/0064-architecture-review-hardening.md)).

## Architecture checks

- **A1.** Given the package manifest and its lock file, when the
  dependencies are listed, then neither the product nor the training
  repository is among them
  ([ADR-0037](../../adr/0037-inference-repository.md)).
- **A2.** Given a violation of each local stage-I gate section 20.8 says holds
  there (`LINT-01`, `SIZE-01`, `PURE-01`, `HYG-01`, `LIC-01`, `SKL-01`, `OSS-01`),
  when `pre-commit`, `make check-skills`, and `make check` run on it, then each
  fails naming the gate and file; and given an edit under `.agents/skills/**`
  (`SKL-02`), when GitHub Actions `policy-gate` (`POL-01`) runs, then it blocks for
  maintainer approval without blocking local `pre-commit`.
- **A3.** Given the repository root, when OSS-01 and LIC-01 run over it,
  then `LICENSE` is Apache-2.0 and the register they read is this
  repository's own `licenses.yaml` (REQ-OPEN-SOURCE). (Device-lab cross-repo
  lock contention tests belong to card `078-bdd`, once `bench/` exercises
  hardware in `device-lab`.)

## Seeded deviations

On disposable branches:

- Remove `DecisionContract` from PURE-01's scope: B2 fails.
- Tag on a docs-only merge to `main`: B5 fails.
- Allow `swiftlint:disable` without failing `LINT-01`: B1 fails.
- Add a dependency on `github.com/bajor/unpolar` to the package manifest: A1 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1 to A3 and the deviations above, executed directly via Swift Testing
(`@Test`) with zero third-party Gherkin runner ceremony.
