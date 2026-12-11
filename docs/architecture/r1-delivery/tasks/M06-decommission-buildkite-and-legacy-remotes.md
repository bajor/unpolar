---
id: "M06"
trail: M
repository: github.com/bajor/unpolar-architecture
depends_on: ["M02", "M03", "M04", "M05"]
owner_gate: true
status: Done
completed_at: 2026-12-11
completed_commit: "2fb75c95086bf8d3af8d2e611833652de6e2e4f7"
completed_ref: "https://entire.com/gh/bajor/-/trails/16/changes/unpolar-architecture/9"
---
# M06. Decommission Buildkite pipelines, legacy `et/unpolar/*` remotes, and redundant `*-releases` mirrors

**[user requirement, 2026-12-11 UTC, [ADR-0070](../../adr/0070-github-hosting-and-github-actions-cicd.md)]**
Cleanly retire every superseded Buildkite pipeline, `et/unpolar/*` git host
remote, and redundant `*-releases` mirror repository after `M01`–`M05` are
verified live on GitHub, then unlock the main R1 backlog (`P01`, `005`, `017a`,
`036a`, `066c`).

## Read first

- [Agent protocol](../agent-protocol.md)
- [ADR-0070](../../adr/0070-github-hosting-and-github-actions-cicd.md)
- [Tasks M01–M05](M01-migrate-architecture-to-github.md)
- [R1 Session Handoff](../HANDOFF.md)

## Deliver

1. Confirm with owner (`owner_gate: true`) that zero unique commits or assets
   exist only in the retired mirrors, then archive or delete:
   - `github.com/bajor/unpolar-inference-releases`
   - `github.com/bajor/unpolar-site-releases`.
2. Delete or archive the retired Buildkite pipelines in org `bajor`
   (`bajor/unpolar`, `bajor/unpolar-inference`) so no stale webhooks or zombie
   builds remain.
3. Archive or remove the retired `et/unpolar/*` git-hosted repositories
   (`et/unpolar/unpolar-architecture`, `et/unpolar/unpolar`,
   `et/unpolar/unpolar-inference`) and remove the unused local empty clone
   `../unpolar-app` after confirming `git status` is empty.
4. Audit every active local sibling checkout (`../unpolar-architecture`,
   `../unpolar`, `../unpolar-website`, `../unpolar-inference`,
   `../unpolar-performance`, `../github-workflows`, `../skills`):
   - confirm `git remote -v` points exclusively to `github.com/bajor/*`
   - confirm `entire status --json` is enabled (with manual checkpoint push
     preserved) across the `unpolar*` and `github-workflows` repositories
   - inspect and reconcile any local helper scripts (such as sibling
     `implement-r1-tickets-loop.sh`) if they reference retired `et/unpolar/*`
     remotes or Buildkite.
5. Run final strict verification in `github.com/bajor/unpolar-architecture`
   (`verify_architecture.py all`, `next_ticket.py --check`, strict
   `verify_performance_sync.py all`), update `HANDOFF.md` (`state: idle`,
   migration complete), and confirm `next_ticket.py --critical-path --json`
   unlocks `P01`, `005`, `017a`, `036a`, and `066c`.

## Inline behavioral tests (`@task-M06`, `@REQ-OPEN-SOURCE`)

- **B1 (Clean canonical remotes):** Every active local workspace repo reports
  only `github.com/bajor/*` in `git remote -v`, and every initialized `unpolar*`
  and `github-workflows` repo (matching `Deliver 4`; empty `../unpolar` is
  populated and runs `entire enable` in [P01](P01-monorepo-and-architecture-import.md),
  while `../skills` is outside `Deliver 4` capture) shows `entire status --json`
  capture enabled with `checkpoint_push_disabled: true`.
- **B2 (Full orchestrator verification):** `verify_architecture.py all`,
  `next_ticket.py --check`, and strict `verify_performance_sync.py all` all exit
  `0` with zero errors.
- **A1 (R1 queue unlocked):** After marking `M06` `Done`,
  `next_ticket.py --critical-path --json` lists `P01`, `005`, `017a`, `036a`,
  and `066c` as ready, all targeting `github.com/bajor/*`.

## Seeded deviations

- Leave a sibling checkout pointing at `entire://.../et/unpolar/*`: **B1** fails.
- Leave an unarchived `unpolar-inference-releases` or active Buildkite pipeline
  without owner signoff: acceptance fails.

## Stop conditions

Never delete any external repository or pipeline without explicit owner
confirmation and verified backup/migration on `github.com/bajor/*`.

## Acceptance

Buildkite pipelines, `et/unpolar/*` git remotes, and `*-releases` mirrors are
decommissioned, all local clones and `entire` configs match `ADR-0070`, and the
remaining R1 backlog is cleanly unlocked.
