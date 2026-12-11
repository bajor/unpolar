---
id: "M03"
trail: M
repository: github.com/bajor/unpolar-website
depends_on: ["M01"]
owner_gate: true
status: Done
completed_at: 2026-12-11
completed_commit: "60bfde1424db35d5e7af08a80db9273b6deeef91"
completed_ref: "https://entire.com/gh/bajor/-/trails/9/changes/unpolar-website/1"
---
# M03. Rename website repo to `github.com/bajor/unpolar-website` and create empty `github.com/bajor/unpolar`

**[user requirement, 2026-12-11 UTC, [ADR-0070](../../adr/0070-github-hosting-and-github-actions-cicd.md)]**
Free the canonical `github.com/bajor/unpolar` name for the product monorepo by
renaming the existing project website repository to
`github.com/bajor/unpolar-website`, verifying its GitHub Pages deployment at
<https://bajor.github.io/unpolar-website/>, and provisioning the empty
`github.com/bajor/unpolar` repository ready for `P01`.

## Read first

- [Agent protocol](../agent-protocol.md)
- [ADR-0069](../../adr/0069-r1-testflight-beta-and-website-invitations.md) and [ADR-0070](../../adr/0070-github-hosting-and-github-actions-cicd.md)
- [Repository set](../../05-monorepo.md#51-repository-set)
- [Protected-path gate](../../24-github-actions-automation.md#244-protected-path-gate)

## Deliver

1. Rename existing `github.com/bajor/unpolar` (the project website) to
   `github.com/bajor/unpolar-website` (`owner_gate: true`), configure
   `allow_rebase_merge: true`, `allow_merge_commit: false`,
   `allow_squash_merge: false`, `delete_branch_on_merge: true`, move the local
   checkout to sibling `../unpolar-website` pointing `origin` at
   `https://github.com/bajor/unpolar-website.git`, and run `entire enable`.
2. Update any internal links, canonical URLs, README references, and GitHub
   Pages config in `github.com/bajor/unpolar-website` from
   `https://bajor.github.io/unpolar/` to
   `https://bajor.github.io/unpolar-website/` (preserving unrelated local work
   on any feature branch; branch cleanly from `main`), verify `make check`,
   `.github/workflows/ci.yml`, and `.github/workflows/deploy.yml` pass, and
   confirm <https://bajor.github.io/unpolar-website/> serves the live site.
3. Create new empty public repository `github.com/bajor/unpolar` (product
   monorepo, `owner_gate: true`) with:
   - `allow_rebase_merge: true`, `allow_merge_commit: false`,
     `allow_squash_merge: false`, `delete_branch_on_merge: true`
   - protected GitHub Environment `protected-paths` configured with
     `Required reviewers = bajor` (verifying public-repo environment reviewer
     support on personal accounts)
   - local clone at sibling `../unpolar` pointing `origin` at
     `https://github.com/bajor/unpolar.git` (do not populate product files yet;
     `P01` owns initial import and `ci.yml`).

## Inline behavioral tests (`@task-M03`, `@REQ-OPEN-SOURCE`)

- **B1 (Website live at new URL):** Given the renamed `github.com/bajor/unpolar-website`,
  `make check`, `ci.yml`, and `deploy.yml` pass on `main` and
  <https://bajor.github.io/unpolar-website/> returns HTTP 200 with zero broken
  internal URLs.
- **B2 (Product monorepo provisioned):** `github.com/bajor/unpolar` exists,
  enforces rebase-only linear merges, has GitHub Environment `protected-paths`
  with required reviewer `bajor`, and is cleanly separated from
  `github.com/bajor/unpolar-website`.
- **A1 (Unambiguous local remotes):** `git -C ../unpolar-website remote -v`
  matches `bajor/unpolar-website` and `git -C ../unpolar remote -v` matches
  `bajor/unpolar`.

## Seeded deviations

- Leave stale `https://bajor.github.io/unpolar/` canonical links in
  `unpolar-website`: **B1** fails.
- Leave merge commits or squash merges enabled on `github.com/bajor/unpolar`:
  **B2** fails.

## Stop conditions

Never delete or overwrite the existing website branch `demo-select-answers-to-see`
without preserving it. Do not populate product monorepo code here (`P01` owns
that).

## Acceptance

`github.com/bajor/unpolar-website` publishes cleanly to
<https://bajor.github.io/unpolar-website/> and empty `github.com/bajor/unpolar`
is provisioned with rebase-only settings and `protected-paths` environment.
