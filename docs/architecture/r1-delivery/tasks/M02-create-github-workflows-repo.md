---
id: "M02"
trail: M
repository: github.com/bajor/github-workflows
depends_on: ["M01"]
owner_gate: true
status: Done
completed_at: 2026-12-11
completed_commit: "c8900ca9b264b6e2b0e16f14fa84e06e940b85b1"
completed_ref: "https://entire.com/gh/bajor/-/trails/7/changes/github-workflows/2"
---
# M02. Create `github.com/bajor/github-workflows` shared `HYG-01` checks (`v1.0.0`)

**[user requirement, 2026-12-11 UTC, [ADR-0070](../../adr/0070-github-hosting-and-github-actions-cicd.md)]**
Replace `github.com/bajor/buildkite-pipelines` (`P00b`) with a clean,
Buildkite-free shared repository `github.com/bajor/github-workflows` providing
both portable `HYG-01` shell scripts (for local `pre-commit` / `make check-fast`)
and native GitHub Actions composite actions + reusable workflow.

## Read first

- [Agent protocol](../agent-protocol.md)
- [ADR-0070](../../adr/0070-github-hosting-and-github-actions-cicd.md)
- [Shared and local workflow code](../../24-github-actions-automation.md#245-shared-and-local-workflow-code)
- [HYG-01 in the gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Create public repository `github.com/bajor/github-workflows` (`owner_gate: true`)
   with Apache-2.0 `LICENSE`, `AGENTS.md`, `CLAUDE.md`, `allow_rebase_merge: true`,
   `allow_merge_commit: false`, `allow_squash_merge: false`,
   `delete_branch_on_merge: true`, and `entire enable` configured for local
   session capture.
2. Port the proven portable `HYG-01` checks (zero Buildkite references or
   plugin manifests), adding **`--base <ref>` diff-scoped PR mode** so PR runs
   scan only changed commits/blobs in seconds (while `main` runs full `HEAD`
   and `pre-commit` runs `--staged`):
   - `lib/install-release.sh` (SHA-256-verified binary downloader caching
     `gitleaks` under `${XDG_CACHE_HOME:-$HOME/.cache}/unpolar-ci-checks/`)
   - `checks/secrets.sh` (`--staged` mode for `pre-commit` via
     `gitleaks protect --staged`, `--base <ref>` mode scanning strictly
     `<ref>..HEAD` commits on PRs, and full scan on `main` / default, reusing
     cached `gitleaks` offline)
   - `checks/repo-hygiene.sh` (`--staged` mode checking `git diff --cached`,
     `--base <ref>` mode checking strictly added/modified blobs in
     `git diff --name-only --diff-filter=ACMR <ref>..HEAD` on PRs, and default
     full `HEAD` scan on `main`, rejecting files > 5 MiB and forbidden model
     weight/dataset extensions such as `.gguf`, `.safetensors`, `.bin`, `.pt`).
3. Add native GitHub Actions interfaces pinned by full commit SHA:
   - `.github/actions/secrets/action.yml` (composite action invoking
     `checks/secrets.sh`, accepting optional `base_sha`)
   - `.github/actions/repo-hygiene/action.yml` (composite action invoking
     `checks/repo-hygiene.sh`, accepting optional `base_sha`)
   - `.github/workflows/hygiene.yml` (reusable workflow accepting optional
     `base_sha` input — diff-scoped on PRs, full on `main` — called as a fast
     Stage 1 gate by `unpolar`, `unpolar-inference`, and `unpolar-sites`)
   - `.github/workflows/ci.yml` (fail-fast self-test suite covering B1–B4, A1 +
     `actionlint` + required `ci-gate`).
4. Configure the `main` Branch Ruleset requiring `ci-gate`, merge via
   GitHub-backed Entire Trail (`gh/bajor`), publish annotated tag `v1.0.0`, and
   record its full 40-character commit SHA in `HANDOFF.md`.

## Inline behavioral tests (`@task-M02`, `@REQ-OPEN-SOURCE`)

- **B1 (`HYG-01` staged hygiene):** Given a staged file > 5 MiB or a staged
  `.gguf` blob not in `HEAD`, when `checks/repo-hygiene.sh --staged` runs, then
  it exits non-zero naming the staged file.
- **B2 (`HYG-01` staged secrets and offline cache):** Given a staged synthetic
  secret, when `checks/secrets.sh --staged` runs, then it exits non-zero; a
  second run with network disabled reuses cached `gitleaks` under
  `${XDG_CACHE_HOME:-$HOME/.cache}/unpolar-ci-checks/` and finishes in < 2 s.
- **B3 (Full history / `HEAD` mode):** When both scripts run without `--staged`
  or `--base` (e.g. on `main`), they scan committed `HEAD` cleanly.
- **B4 (`--base <ref>` diff-scoped PR mode):** Given a branch with one new
  commit adding a synthetic secret or a > 5 MiB / `.gguf` file on top of `base`,
  when `checks/secrets.sh --base <base>` and `checks/repo-hygiene.sh --base <base>`
  run, then both fail naming the offending commit/file while skipping untouched
  historical files.
- **A1 (Checksum integrity and zero Buildkite):** Corrupting the `gitleaks`
  SHA-256 fails before execution; `actionlint` passes; zero references to
  Buildkite appear in the repository.

## Seeded deviations

- Omit `--staged` inspection in `checks/repo-hygiene.sh`: **B1** fails.
- Delete cached `gitleaks` on exit: **B2** fails offline.

## Stop conditions

Do not weaken checksum verification, omit `--staged` scanning, or retain
Buildkite plugin scaffolding.

## Acceptance

`github.com/bajor/github-workflows` tag `v1.0.0` is published on green `main`
with passing GitHub Actions `ci-gate` and verified `B1`–`B3` / `A1`.
