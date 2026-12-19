---
id: "M04"
trail: M
repository: github.com/bajor/unpolar-performance
depends_on: ["M01", "M03"]
status: Done
completed_at: 2026-12-11
completed_commit: "ef75566fb08266fa5dae5e7c341edecf2417d6f8"
completed_ref: "https://entire.com/gh/bajor/-/trails/11/changes/unpolar-performance/1"
---
# M04. Update `github.com/bajor/unpolar-performance` links and `refresh-limits` to GitHub

**[user requirement, 2026-12-11 UTC, [ADR-0070](../../adr/0070-github-hosting-and-github-actions-cicd.md)]**
Switch `github.com/bajor/unpolar-performance` from transitional
`https://entire.com/et/unpolar/unpolar-architecture/files/...` links to
canonical `https://github.com/bajor/unpolar-architecture/blob/main/...` links,
update repository names and website URLs, and tighten `verify_performance_sync.py`
in `unpolar-architecture` to GitHub-only links.

## Read first

- [Agent protocol](../agent-protocol.md)
- [ADR-0070](../../adr/0070-github-hosting-and-github-actions-cicd.md)
- [Verify performance sync skill](../../../.agents/skills/verify-performance-sync/SKILL.md)
- [Repository set](../../05-monorepo.md#51-repository-set)

## Deliver

1. In `github.com/bajor/unpolar-performance`, enable `entire enable` (manual
   checkpoint push unchanged) and update:
   - `scripts/check_site.py`, `scripts/plan.py`, `reports/README.md`,
     `data/*.json`, `src/*.html`, and `.agents/skills/refresh-limits/SKILL.md`
     so every architecture source link points to
     `https://github.com/bajor/unpolar-architecture/blob/main/...`
   - every repository reference from `et/unpolar/*` to `github.com/bajor/*`
   - every website URL from `https://bajor.github.io/unpolar/` to
     `https://bajor.github.io/unpolar-website/`
   - remove references to `unpolar-inference-releases`,
     `unpolar-site-releases`, and Buildkite.
2. Run `refresh-limits` against `github.com/bajor/unpolar-architecture` `main`
   (updating `data/meta.json` `source_commit`), run `make build && make check`,
   obtain pre-push independent review (fresh subagent), publish via
   GitHub-backed Entire Trail (`--project gh/bajor`), merge to `main`, and verify GitHub Actions + GitHub
   Pages publish cleanly.
3. In `github.com/bajor/unpolar-architecture`, tighten
   `.agents/skills/verify-performance-sync/scripts/verify_performance_sync.py`
   so `ARCH_FILE_LINK_RE` matches only
   `https://github.com/bajor/unpolar-architecture/blob/main/...` (removing the
   transitional `entire.com/et/unpolar` fallback) and confirm strict
   `verify_performance_sync.py all` exits `0`.

## Inline behavioral tests (`@task-M04`, `@REQ-EFFICIENCY`)

- **B1 (Site rebuild and link check):** `make build && make check` in
  `unpolar-performance` exits `0` with zero broken links.
- **B2 (Strict cross-repo parity):** Strict `verify_performance_sync.py all`
  from `unpolar-architecture` `main` exits `0` with zero errors.
- **A1 (Zero legacy hosts):** Generated HTML and `reports/README.md` contain
  zero `entire.com/et/unpolar`, `et/unpolar/`, `unpolar-inference-releases`,
  `unpolar-site-releases`, or Buildkite references.

## Seeded deviations

- Leave one `entire.com/et/unpolar/unpolar-architecture/files/...` link in
  `src/`: **B1** and **A1** fail.
- Point `data/meta.json` `source_commit` at an unmerged commit: **B2** fails.

## Stop conditions

Never pin an unmerged feature-branch SHA in `data/meta.json`. Preserve all
existing `PERF-12` report schema checks from `P01a`.

## Acceptance

`github.com/bajor/unpolar-performance` links exclusively to
`github.com/bajor/unpolar-architecture`, passes GitHub Actions and Pages deploy,
and passes strict GitHub-only `verify_performance_sync.py all`.
