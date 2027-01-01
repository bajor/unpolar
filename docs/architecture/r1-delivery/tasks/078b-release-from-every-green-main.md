---
id: "078b"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: ["078a"]
owner_gate: true
status: Done
completed_at: 2027-01-01
completed_commit: "3fa0dc3330182da69f47e007a0a4f72dc930c78f"
completed_ref: "https://entire.com/gh/bajor/-/trails/360/changes/unpolar-inference/50"
---
# 078b. Publish a DecisionKit release from every green main

**[design choice]** An engine change that keeps the contract is a release
too, so the app and the training repository can take it without waiting for
a contract change
([ADR-0052](../../adr/0052-engine-releases-flow-into-the-app.md) decision 1).

## Read first

- [Agent protocol](../agent-protocol.md)
- [ADR-0052](../../adr/0052-engine-releases-flow-into-the-app.md) and [ADR-0037](../../adr/0037-inference-repository.md)
- [Task 066a](066a-published-model-import-contract.md), whose tag step this task replaces
- [The inference repository's gates](../../20-enforcement.md#208-the-inference-repository)

## Deliver

1. Replace task 066a's tag step with a `release` job in
   `.github/workflows/ci.yml` (`permissions: contents: write`, using native
   `GITHUB_TOKEN`, zero external mirror per
   [ADR-0070](../../adr/0070-github-hosting-and-github-actions-cicd.md)).
   On each merge to `main` that changes a shipped path (`Sources/**`,
   `contract/**`, `Package.swift`, the pinned llama.cpp source or its build
   flags), it requires `ci-gate`, `decisions check` on the fixtures, `DEC-01`,
   and a passing live `PERF-11` measurement artifact from every floor device
   for the merged tree (task 078a, avoiding any pre-committed history deadlock
   on `C1`). Then it verifies that every `.binaryTarget(url:, checksum:)` entry
   already committed on that green `main` tree resolves to an existing
   `llamacpp-<upstream-tag>-<flags-hash>` asset on
   `github.com/bajor/unpolar-inference` GitHub Releases (uploaded by task 069
   whenever `llama.cpp` or its build flags changed — never mutating
   `Package.swift` after tagging), tags `vMAJOR.MINOR.0` directly on that
   measured `main` commit (`MAJOR` rises when `contract/VERSION` rose since the
   previous release, `MINOR` otherwise), and publishes the immutable native
   GitHub Release directly on `github.com/bajor/unpolar-inference` without
   committing binaries to git (`HYG-01`).
2. Add `decisions release-info <tag>`, which prints the release's facts as
   `release.json` from the tagged commit plus the verified `PERF-11` GitHub
   Actions artifact / evidence ref (rather than requiring a pre-committed
   history entry inside `C1`): the tag, the source commit, the contract
   `VERSION`, the binary digests, the measurement entry for the release commit
   and the chart index. Upload `release.json` as both a workflow artifact and
   release asset on `github.com/bajor/unpolar-inference`.
3. Update both `@task-066a` scenario B3 and `@task-066c` scenario B5 under
   the [follow-up protocol](../bdd-follow-ups.md)
   ([ADR-0064](../../adr/0064-architecture-review-hardening.md)), because a
   merge that keeps the contract and changes a shipped path now makes a
   MINOR release (docs-only merges still tag nothing).
4. Add REL-02 to the pipeline: a release without a passing entry from each
   floor device for its tree, a MINOR release whose `contract/VERSION`
   differs from the previous release's, a moved or deleted `vMAJOR.MINOR.0`
   release tag (distinct from monotonic asset tags `llamacpp-*`/`picot-*`), and
   a release tag on a commit outside `main` each fail.

## Verification and evidence

Seed: a merge that changes only `docs/` makes no tag; a merge whose
`floor-mobile` entry fails PERF-11 makes no tag, and the next green merge does;
a merge that raises `contract/VERSION` makes a MAJOR; a decode change that
keeps the contract makes a MINOR; `release-info` run twice on one tag prints
identical bytes. Record the first release's tag and build URL.

## Stop conditions

No release from a branch, from a red build or without device entries. Never
move, delete or reuse a tag. The release step names no consumer of the
release.

## Acceptance

Each green merge to `main` that changes a shipped path has a release tag that
Swift Package Manager resolves, its facts come from the tagged commit, and
its MAJOR rises exactly when the contract does.
