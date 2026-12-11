---
id: "P00a"
trail: P
repository: github.com/bajor/skills
depends_on: []
status: Done
completed_at: 2026-12-10
completed_commit: "5dfc34ff266e911534d804a1ae7e084c9d66ac22"
completed_ref: "https://github.com/bajor/agents/pull/13"
---
# P00a. Migrate the four generic Apple verification skills into `bajor/skills`

**[design choice, [ADR-0067](../../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md)]**
Task P03 vendors `apple-build-verify`, `apple-debug`, `apple-smoke-test` and
`apple-performance` from `github.com/bajor/skills`. Moving those four generic
Apple drafts from `bajor/tools-configs` (PRs #86, #91 and #92) into
`bajor/skills` unblocks P03 cleanly on Day 1.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Selected generic skills](../../21-skills.md#214-selected-generic-skills)
- [Existing shared-infrastructure drafts](../../25-roadmap.md#255-existing-shared-infrastructure-drafts)
- [Apple verification](../../22-apple-verification.md)

## Deliver

1. Open and merge a pull request in `github.com/bajor/skills` adding the four
   generic Apple skills (`apple-build-verify`, `apple-debug`,
   `apple-smoke-test`, `apple-performance`) using official Apple tooling only
   (`xcodebuild`, `simctl`, `devicectl`, `xctrace`), without repository-specific
   unpolar paths, devices or budgets.
2. Register all four skills in `bajor/skills/catalog.json` with their upstream
   provenance and license files (`section 14`, `section 21.2`), then close the
   superseded draft PRs in `bajor/tools-configs` once merged.

## Inline behavioral tests (`@task-P00a`)

Verify directly inside the `github.com/bajor/skills` PR (`B*` / `A*`):
- **B1 (Catalog and discovery):** Every one of the four skills has valid YAML
  frontmatter (`name`, `description`), appears in `catalog.json`, and keeps its
  license metadata.
- **B2 (Generic boundary):** None of the four skills names `unpolar` modules,
  device UDIDs or unpolar budget files.
- **B3 (Official tooling):** Commands in the four skills use only official
  Apple tools and pass `bajor/skills`'s own checks.
- **A1 (No local or legacy path leaks):** None of the migrated skills retains
  machine-local paths or `bajor/tools-configs` draft links.

## Seeded deviations

- Omit `catalog.json` provenance or license metadata for one skill: **B1** fails.
- Reference an unpolar-specific module path or UDID inside a generic skill: **B2** fails.

## Stop conditions

If `bajor/tools-configs` drafts are inaccessible or conflict with `bajor/skills`
policies, record the exact missing content and stop before faking a tag or
vendoring an unmerged draft.

## Acceptance

All four generic Apple skills are merged on `github.com/bajor/skills` `main`,
registered in `catalog.json`, and ready for `make skills-sync` in task P03.
