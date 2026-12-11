---
id: "P00b"
trail: P
repository: github.com/bajor/buildkite-pipelines
depends_on: []
status: Done
completed_at: 2026-12-11
completed_commit: "87fedb004ce85dfe3f0a590bf6988bbc10c9a7e1"
completed_ref: "https://github.com/bajor/buildkite-pipelines/pull/17"
---
# P00b. Add staged HYG-01 mode and cached `gitleaks` to `bajor/buildkite-pipelines` (`v1.6.0`)

**[historical Done; superseded for new R1 work by [M02](M02-create-github-workflows-repo.md) / `github.com/bajor/github-workflows` per [ADR-0070](../../adr/0070-github-hosting-and-github-actions-cicd.md)]**

**[design choice, 2026-12-10 UTC]** `HYG-01` runs in `make check-fast` on
`pre-commit` (stage `C`), as well as `P` and `B`. In `v1.5.0`,
`checks/repo-hygiene.sh` and `checks/secrets.sh` scanned only `HEAD`, and
`secrets.sh` downloaded `gitleaks` via `curl` into an ephemeral `mktemp -d` on
every run. Releasing `v1.6.0` with cached `gitleaks` and `--staged` checks
unblocks fast, offline-capable `pre-commit` enforcement in `036a`, `066c`, and `011`.

## Read first

- [Agent protocol](../agent-protocol.md)
- [HYG-01 in the gate catalog](../../20-enforcement.md#203-gate-catalog)
- [Shared and local pipeline code](../../24-github-actions-automation.md#245-shared-and-local-workflow-code)

## Deliver

1. In `github.com/bajor/buildkite-pipelines`, update `checks/secrets.sh` (and
   `lib/install-release.sh`) to cache the SHA-256-verified `gitleaks` binary
   under `${XDG_CACHE_HOME:-$HOME/.cache}/unpolar-buildkite-pipelines/` instead
   of downloading and deleting it per invocation.
2. Add `--staged` mode to `checks/repo-hygiene.sh` (checking `git diff --cached`
   staged blobs against the 5 MiB limit and forbidden weight/dataset extensions
   such as `.gguf`) and `checks/secrets.sh` (`gitleaks protect --staged`), while
   keeping default full-history/`HEAD` scanning for stages `P` and `B`.
3. Merge to `main` and publish annotated/signed tag `v1.6.0` in
   `github.com/bajor/buildkite-pipelines`.

## Inline behavioral tests (`@task-P00b`)

Verify directly inside `github.com/bajor/buildkite-pipelines`:
- **B1 (`HYG-01` staged hygiene):** Given a staged file `> 5 MiB` or a staged
  `.gguf` blob not in `HEAD`, when `checks/repo-hygiene.sh --staged` runs, then
  it exits non-zero naming the staged file.
- **B2 (`HYG-01` staged secrets + cache):** Given a staged synthetic secret,
  when `checks/secrets.sh --staged` runs, then it exits non-zero; a second run
  with network disabled reuses the cached `gitleaks` binary under
  `${XDG_CACHE_HOME:-$HOME/.cache}/unpolar-buildkite-pipelines/` and finishes in
  under 2 seconds.
- **B3 (Full history mode preserved):** When both scripts run without
  `--staged`, they scan committed `HEAD`/history identically to `v1.5.0`.
- **A1 (SHA-256 verification):** Corrupting the downloaded/cached `gitleaks`
  checksum fails before execution.

## Seeded deviations

- Omit `--staged` inspection in `checks/repo-hygiene.sh`: **B1** fails.
- Delete `gitleaks` on `EXIT` instead of caching: **B2** fails offline.

## Stop conditions

Do not weaken checksum verification or skip staged secret scanning.

## Acceptance

Tag `v1.6.0` is published on `github.com/bajor/buildkite-pipelines` `main` with
cached `gitleaks` and `--staged` `HYG-01` checks passing B1–B3 and A1.
