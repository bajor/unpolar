---
id: "007-bdd"
trail: P
repository: github.com/bajor/unpolar
depends_on: []
verifies: "007"
status: Merged
merged_into: "007"
---
# 007-bdd. Behavioral spec for 007: Reproducible bootstrap

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `007` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `007`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that the
merged task [007](007-reproducible-bootstrap.md) prepares a supported
environment repeatably with only the tools R1 needs, and stops with an
actionable error before any check passes when a prerequisite is missing,
under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 007](007-reproducible-bootstrap.md) and the sources its Read first
  lists

## Behavior checks

Every behavioral check carries `@task-007`.

- **B1.** Given a supported clean environment, when `make bootstrap` runs
  twice, then the second run changes nothing, and both report the same tool
  versions.
- **B2.** Given a missing required tool, and separately one at an
  incompatible version, when the bootstrap preflight runs, then it fails
  with a message that names the tool and the expected version, before any
  validation is reported as passing.
- **B3.** Given a Linux environment without Xcode, when the preflight runs,
  then it runs the portable checks and lists the Apple-only checks as not
  available on this platform, never as passed.
- **B4.** Given a clean environment, when `make bootstrap` runs, then it
  installs no training, model-conversion or Premium package (REL-01), and
  the global Git configuration, the selected Xcode and the personal harness
  configuration are unchanged.

## Architecture checks

- **A1.** Given the tooling lock, when its YAML parsers are listed, then
  there is exactly one, the parser that task P01 approved (section 5.3).
- **A2.** Given each pinned dependency, when the repository's sources and
  `make` targets are searched for it, then a current check uses it.
- **A3.** Given each current CI step under `.github/workflows/`, when its command
  is read, then it calls a `make` target that the documentation lists as
  its local equivalent, is a shared-check plugin step at the pinned tag
  whose local equivalent the documentation names, or is the `policy-gate`
  step, which uploads the protected-path block and runs only in GitHub Actions
  ([section 24.4](../../24-github-actions-automation.md#244-protected-path-gate)).

## Seeded deviations

On disposable branches:

- Report validation before the preflight checks tool versions: B2 fails.
- Pin a model-conversion package: B4 fails.
- Add a second YAML parser dependency: A1 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B4, A1 to A3 and the deviations above.
