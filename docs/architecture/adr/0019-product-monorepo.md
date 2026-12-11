---
type: ADR
status: Proposed
amended_by: "0036, 0037, 0038, 0064, 0067 (unpolar-architecture stays permanently alive as orchestrator pinned by architecture.lock.json), 0068 (et/unpolar/unpolar-sites restored from R1 start via github.com/bajor/unpolar-site-releases)"
---
# ADR-0019: One product monorepo with a module registry

**Amended on 2026-12-09–10 by [ADR-0064](0064-architecture-review-hardening.md), [ADR-0067](0067-live-architecture-orchestrator-and-pre-r1-hardening.md), and [ADR-0068](0068-sites-repository-in-r1-and-github-releases.md):**
`et/unpolar/unpolar-architecture` stays permanently alive as the project-wide orchestrator (never archived) synced read-only into `et/unpolar/unpolar/docs/architecture/` via `architecture.lock.json`, and R1 bundled site plugins (`x` and `instagram`) live in `et/unpolar/unpolar-sites` (published via `github.com/bajor/unpolar-site-releases`) rather than inside `et/unpolar/unpolar`.

## Context

Earlier drafts proposed five or six product repositories, then one monorepo,
then (in the README) separate repositories per function. Message contracts
cross Swift and TypeScript, so a split makes every contract change non-atomic
and leaves agents unable to see what a change breaks in another repository.

## Decision

**[design choice]** All product code lives in `et/unpolar/unpolar`. A root
`modules.yaml` registry declares each module's path, languages, dependencies and
requirement IDs. Git hooks, Buildkite `if_changed` steps and `make impact` all
derive their selection from it. Architecture docs move into the monorepo at
bootstrap. Generic skills and generic Buildkite checks stay in `bajor/skills`
and `bajor/buildkite-pipelines` and are pinned.

## Consequences

CI must select affected modules or it becomes slow; the registry and
`if_changed` do this. The registry can drift from real imports, so DEP-01
compares them. One repository needs path-scoped rules for Apple, browser and
training code; nested AGENTS.md files provide them.

## Verification

Specification: [section 5](../05-monorepo.md) and
[section 24](../24-github-actions-automation.md). Gates OWN-01, DEP-01 and GEN-01 in
[section 20](../20-enforcement.md). Bootstrap: [section 25](../25-roadmap.md).
