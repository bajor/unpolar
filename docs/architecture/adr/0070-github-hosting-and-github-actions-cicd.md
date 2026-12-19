---
type: ADR
status: Accepted
amends: "0019, 0036, 0037, 0038, 0052, 0064, 0067, 0068 and 0069 (host all repositories canonically on GitHub under github.com/bajor/*; replace Buildkite completely with GitHub Actions; consolidate *-releases mirrors into unpolar-inference and unpolar-sites; move website to github.com/bajor/unpolar-website; keep daily development on GitHub-backed Entire Trails under gh/bajor)"
---
# ADR-0070: GitHub hosting, GitHub Actions CI/CD, and Entire development on `gh/bajor`

## Context

During the initial R1 bootstrap (`066c`, `unpolar-inference`), hosted Buildkite
builds failed during git checkout (`git: 'remote-entire' is not a git command`)
because Buildkite's Entire repository provider integration required manual
external UI binding and dual-host mirroring (`entire://` source origins plus
separate `github.com/bajor/unpolar-inference-releases` and
`github.com/bajor/unpolar-site-releases` mirrors plus cross-repo credentials).

On 2026-12-11 UTC the owner decided to remove Buildkite completely and host
every project repository canonically on GitHub (`github.com/bajor/*`), while
keeping daily agent-assisted development on Entire (`entire enable` session
capture and GitHub-backed Entire Trails under `--project gh/bajor`).

## Decision

**[user requirement, 2026-12-11 UTC; design choice where marked]**

1. **Canonical GitHub hosting for every project repository.**
   - Every repository in the `unpolar` ecosystem lives canonically on GitHub
     under `github.com/bajor/*`:
     - `github.com/bajor/unpolar-architecture` (public) — live architecture
       orchestrator (never archived, reaffirming
       [ADR-0067](0067-live-architecture-orchestrator-and-pre-r1-hardening.md)).
     - `github.com/bajor/unpolar` (public) — product monorepo (freed by
       renaming the project website repository below).
     - `github.com/bajor/unpolar-website` (public) — public project website,
       served by GitHub Pages at <https://bajor.github.io/unpolar-website/>
       (renamed from `github.com/bajor/unpolar`, amending
       [ADR-0069](0069-r1-testflight-beta-and-website-invitations.md) URL
       references only; the TestFlight external beta scope is unchanged).
     - `github.com/bajor/unpolar-inference` (public) — `DecisionKit`,
       `contract/`, `bench/`, and native GitHub Releases.
     - `github.com/bajor/unpolar-sites` (public) — `SitePlugin` contract,
       R1 bundled `x` and `instagram` plugins, and native GitHub Releases
       (reaffirming R1 separation from
       [ADR-0068](0068-sites-repository-in-r1-and-github-releases.md)).
     - `github.com/bajor/unpolar-performance` (public) — limits, weekly plan,
       trajectory, and `PERF-12` reports
       (<https://bajor.github.io/unpolar-performance/>), linking directly to
       `https://github.com/bajor/unpolar-architecture/blob/main/...`.
     - `github.com/bajor/github-workflows` (public) — shared portable `HYG-01`
       scripts (`checks/secrets.sh`, `checks/repo-hygiene.sh` with `--staged`
       and cached SHA-256-verified `gitleaks`), GitHub composite actions, and
       reusable workflows pinned by full commit SHA/tag (`v1.0.0`), replacing
       `github.com/bajor/buildkite-pipelines`.
     - `github.com/bajor/skills` (`bajor/agents`, public) — generic skills
       source of truth (unchanged).
     - Deferred to R2+: `github.com/bajor/unpolar-training` (public,
       [ADR-0055](0055-inference-only-until-dss-2027.md)) and
       `github.com/bajor/unpolar-premium` (private,
       [ADR-0058](0058-premium-collection-and-training.md)).

2. **Consolidation of `*-releases` mirror repositories.**
   - Because `github.com/bajor/unpolar-inference` and
     `github.com/bajor/unpolar-sites` are public GitHub repositories, separate
     read-only mirror repositories (`unpolar-inference-releases` and
     `unpolar-site-releases`) are eliminated.
   - `github.com/bajor/unpolar-inference` publishes `llamacpp-*`, `picot-*`,
     and `vMAJOR.MINOR.0` GitHub Releases directly using built-in
     `GITHUB_TOKEN` (`permissions: contents: write`), and `unpolar` pins
     `DecisionKit` directly from
     `https://github.com/bajor/unpolar-inference.git` (zero credentials in CI
     or OSS clones, `OSS-01`).
   - `github.com/bajor/unpolar-sites` publishes `vMAJOR.MINOR.0` GitHub
     Releases (`unpolar-sites-vMAJOR.MINOR.0.tgz`, `SHA256SUMS`, `release.json`
     with `req_tags`) directly using built-in `GITHUB_TOKEN`, and `unpolar`
     pins the immutable tarball URL directly from
     `https://github.com/bajor/unpolar-sites/releases/download/...`.

3. **GitHub Actions as sole CI/CD and merge authority [design choice].**
   - Buildkite is completely removed from all pipelines, documentation, specs,
     scripts, and task cards. Section 24 is replaced by
     [docs/24-github-actions-automation.md](../24-github-actions-automation.md).
   - **Affected-change selection and fail-fast execution (`GEN-01`):**
     `tools/repo gen-steps` generates `.github/workflows/ci.yml` from
     `modules.yaml`; a `plan` job runs `tools/repo affected --format github-outputs`
     and each module job gates on `needs.plan.outputs.<flag> == 'true'`.
     Every repository's CI workflow is **fail-fast and diff-scoped on PRs**:
     cheap `ubuntu-latest` fast gates (`plan`, changed-file lint/format/hygiene
     via `--base <base-sha>`, `actionlint`) must pass before any affected
     TypeScript build or expensive `macos-26` job starts (and `repo-checks-swift`
     precedes `xcodebuild` simulator runs; host/simulator checks precede
     self-hosted `device-lab` runs). Full-repository scans run on `main`,
     `schedule`, `workflow_dispatch`, and `root_set` edits; PRs touching only
     docs or non-Swift files never boot `macos-26`. An unconditional `ci-gate`
     job (`if: always()`) aggregates results as the required status check in
     GitHub Branch Rulesets.
   - **Protected-path and release approvals (`POL-01`, `PKG-01`, `SKL-02`,
     `065`):** `policy-gate` outputs `needs_maintainer_approval=true|false`;
     when `true`, a downstream `policy-approval` job targets the protected
     GitHub Environment `protected-paths` (`Required reviewers = owner`),
     holding `ci-gate` pending until a maintainer approves (complemented by
     `.github/CODEOWNERS`). External TestFlight beta publication (`065`) uses
     the protected GitHub Environment `release-approval`.
   - **Runners:** GitHub-hosted `ubuntu-latest` (portable/Python/TS) and
     `macos-26` (Apple Silicon Swift/Xcode simulator, no Metal GPU);
     self-hosted `[self-hosted, macOS, ARM64, device-lab, floor-mobile]` and
     `[self-hosted, macOS, ARM64, device-lab, floor-mac]` with per-device
     `concurrency` plus the `017a` shared OS lockfile (`tools/device-lock`);
     and an isolated self-hosted `[self-hosted, macOS, ARM64, release-signing]`
     runner scoped strictly to the `release-signing` GitHub Environment
     (deployment branches `main` and release tags only; never PR code).
   - **Workflow validation:** `actionlint` and YAML parsing replace Buildkite
     `validate_pipeline`. External actions are pinned by full 40-character
     commit SHA.

4. **Development via GitHub-backed Entire Trails (`gh/bajor`) [design choice].**
   - Every active repository runs `entire enable` for local session and
     checkpoint capture (manual checkpoint push policy unchanged).
   - Agents get independent review before each push (none after a push),
     publish branches, verify gates via
     `entire trail merge --dry-run --json`, and merge via
     `entire trail merge --json` under `--project gh/bajor` (without
     `--delete-branch` / `--no-delete-branch`, which GitHub-backed trails
     delegate to GitHub's repository `delete_branch_on_merge: true` setting).
   - Every GitHub repository enforces linear history (`allow_rebase_merge: true`,
     `allow_merge_commit: false`, `allow_squash_merge: false`), required
     `ci-gate` status check, and `delete_branch_on_merge: true`.

5. **Migration track at the start of R1 (`M01`–`M06`).**
   - Six ordered migration cards (`M01` through `M06`) are added at the very
     beginning of the R1 backlog before all remaining unstarted R1 cards
     (`P01`, `005`, `017a`, `036a`, `066c`), and `011` depends on `M02`
     instead of `P00b`. Historical `Done` card `P00b` remains recorded for
     audit traceability with zero active dependents.

## Consequences

- Zero Buildkite accounts, queues, plugins, MCP calls, or Entire↔Buildkite
  provider bindings are needed anywhere in R1 or R2+.
- Zero cross-repo mirroring tokens or duplicate `*-releases` repositories are
  required; `unpolar-inference` and `unpolar-sites` publish native GitHub
  Releases with `GITHUB_TOKEN`.
- The public project website URL changes from
  `https://bajor.github.io/unpolar/` to
  `https://bajor.github.io/unpolar-website/` so `github.com/bajor/unpolar` is
  the canonical product monorepo.
- `verify_architecture.py` enforces ADR-0070 by rejecting non-negated
  Buildkite, `et/unpolar/`, `unpolar-inference-releases`,
  `unpolar-site-releases`, and `buildkite-pipelines` references in active
  non-migration R1 cards, specs, and agent templates.
