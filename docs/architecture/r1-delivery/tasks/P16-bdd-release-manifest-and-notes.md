---
id: "P16-bdd"
trail: P
repository: github.com/bajor/unpolar
depends_on: []
verifies: "P16"
status: Merged
merged_into: "P16"
---
# P16-bdd. Behavioral spec for P16: Release manifest and notes

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `P16` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `P16`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that
[P16](P16-release-manifest-and-notes.md) writes one deterministic manifest
per release with every component, artifact digest, pin and model source, and
notes from exactly the changed components' new entries, under the
[inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task P16](P16-release-manifest-and-notes.md) and the sources its Read
  first lists

## Behavior checks

Every behavioral check carries `@task-P16`.

- **B1.** Given a fixture release with three components of which two
  changed, when `tools/repo release-manifest` and `tools/repo release-notes`
  run, then the manifest lists all three with versions and source commits
  and marks exactly the two changed, and the notes hold exactly their new
  entries, grouped by component.
- **B2.** Given a second release in which one component did not change,
  when both commands run, then that component keeps its version and adds no
  notes.
- **B3.** Given an artifact without a SHA-256, and one without its pinned
  `DecisionKit` / `@unpolar/sites` tag, contract `VERSION` or model artifact
  source, when the manifest command runs, then each fails naming the artifact
  and the missing field.
- **B4.** Given the same inputs, when both commands run twice, then the two
  manifests and the two notes are byte-identical.
- **B5.** Given a fixture derived artifact (`pico-t`) and a fixture model used
  as published (stock `pico`), when the manifest is written, then the first
  names the `github.com/bajor/unpolar-inference` release tag that produced it
  ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)), and the second
  its upstream repository, revision and digest.

## Architecture checks

- **A1.** Given the imported architecture, when it is searched for the
  component version rule, then it is stated once, next to the changelog
  format in section 11.
- **A2.** Given a fixture environment without a build toolchain, when
  `tools/repo release-manifest`, `tools/repo release-notes`, and
  `tools/repo release-cut` run, then they succeed, because they read inputs and
  build nothing.
- **B6.** Given a component `CHANGELOG.md` with an `## Unreleased` section,
  when `tools/repo release-cut` runs for a new SemVer heading, then the
  `## Unreleased` entries move under the new version heading and `## Unreleased`
  remains empty for subsequent PRs.

## Seeded deviations

On disposable branches:

- Mark an unchanged component as changed: B2 fails.
- Write the current time into the manifest: B4 fails.
- Accept an artifact without a digest: B3 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B6, A1, A2 and the deviations above.
