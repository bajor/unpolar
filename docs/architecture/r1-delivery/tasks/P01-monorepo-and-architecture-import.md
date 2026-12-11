---
id: "P01"
trail: P
repository: github.com/bajor/unpolar
depends_on: ["P00", "M06"]
owner_gate: true
status: Done
completed_at: 2026-12-11
completed_commit: "216145412bc6f3c39f3b299f5e9771dd05d982d1"
completed_ref: "https://entire.com/gh/bajor/-/trails/19/changes/unpolar/1"
---
# P01. Create the monorepo, sync architecture and protect the first merge

**[user requirement, 2026-11-18; amended 2026-12-10 by ADR-0067]** Pin the
live `github.com/bajor/unpolar-architecture` orchestrator in `github.com/bajor/unpolar`
before other product-repository work. The first merge already has CI and human
protection, and `unpolar-architecture` stays permanently alive without archival.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Repository set](../../05-monorepo.md#51-repository-set)
- [Layout](../../05-monorepo.md#53-layout)
- [Protected-path block](../../24-github-actions-automation.md#244-protected-path-gate)
- [Entire integration](../../24-github-actions-automation.md#247-github-rulesets-and-entire-integration-ghbajor)

## Dependencies

- [P00 simplicity and reuse verification](P00-simplicity-and-reuse-verification.md):
  use its pinned upstream skill before creating this task's trail.
- This task replaces task 006 (independent of Group A's task 005 product-contract
  approval, which joins the product DAG at task 008).
- The owner's explicit authorization to verify/populate `github.com/bajor/unpolar` and
  pin `github.com/bajor/unpolar-architecture`, recorded on the change.

## Deliver

1. Verify whether `github.com/bajor/unpolar` exists. Preserve existing work and
   remotes; do not create a competing repository. During the initial monorepo
   bootstrap in `../unpolar` (provisioned empty by `M03`), enable local Entire
   capture with manual checkpoint push preserved
   (`entire enable --agent claude-code --project --skip-push-sessions --telemetry=false`,
   keeping checkpoint upload off) and onboard `/gh/bajor/unpolar` in Entire
   (mirror + Trails + Merge Gates) per [ADR-0070](../../adr/0070-github-hosting-and-github-actions-cicd.md).
2. Pin the full commit SHA of `github.com/bajor/unpolar-architecture` `main` in
   protected `architecture.lock.json` (`ADR-0067`).
3. Add `tools/repo sync-architecture` to copy the read-only reference snapshot
   (`docs/`, including `docs/specs/`) into `docs/architecture/` for offline
   `TRACE-01` and `WEB-01` checks (`GEN-01` fails if edited directly or out of
   sync with `architecture.lock.json`). `unpolar-architecture` stays permanently
   live as the project-wide orchestrator and is **never archived** (`ADR-0067`).
4. Add root `AGENTS.md` and `CLAUDE.md` from the `agents/unpolar/` templates,
   Apache-2.0 `LICENSE` and a `Makefile` with `bootstrap`, `check-fast` and
   `check`. `make bootstrap` generates/installs untracked executable pre-commit
   (`make check-fast`) and pre-push (`make check`) wrappers in `.git/hooks/`
   (or `.git/hooks/pre-push.pre-entire` when Entire's `# Entire CLI hooks` shim
   is active, never pointing `core.hooksPath` at tracked `.githooks/` so Entire
   CLI hook updates cannot dirty protected `.githooks/**` files) and guards
   `entire hooks git pre-push "$1"` with `[ -z "${ENTIRE_CHAINING_PRE_PUSH:-}" ]`
   so validation always runs cleanly and Entire never executes twice per push.
   Task P14 extends them.
5. Select the minimal Python, make and GitHub Actions runtime pins and the one
   maintained YAML parser of section 5.3. Record the owner's dependency approval
   and qualify the pins through `make bootstrap`. Task 007 later adds the
   Apple and browser toolchain to the same bootstrap.
6. Add real documentation checks to `make check-fast`: relative links and
   anchors in every Markdown file, every REQ ID defined in the
   `docs/architecture/02` table, JSON/YAML under `docs/architecture/specs/`
   parsing, and `sync-architecture --check` (`GEN-01`). Add the maintained
   changed-file operation; task 009 extends it.
7. Configure `.github/workflows/ci.yml` and `.github/CODEOWNERS` in
   `github.com/bajor/unpolar` (provisioned empty by `M03`), structured
   **fail-fast and diff-scoped on PRs** (Stage 1 `plan` + changed-file
   `check-fast-portable` + `--base` `hygiene` + `actionlint` on `ubuntu-latest`
   gating any later `macos-26` or module jobs, plus `policy-gate` +
   `policy-approval` targeting the protected GitHub Environment
   `protected-paths` covering `architecture.lock.json` and every lockfile,
   `POL-01`, `PKG-01`, and required aggregate job `ci-gate`; `017b` later adds
   self-hosted `device-lab` runners and `017c` adds isolated `release-signing`).
   Validate workflow YAML with `actionlint` (in CI and locally when installed)
   and `ruby -ryaml`. Configure the `main` GitHub Branch Ruleset requiring
   `ci-gate` and linear history, and confirm via
   `entire trail merge --dry-run --json` (`--project gh/bajor`) that failed,
   pending (`protected-paths` waiting), and missing runs prevent merge. Task
   012 adds generated module jobs to this workflow.
8. Confirm `github.com/bajor/unpolar-architecture` remains live on `main` (do **not**
   archive `unpolar-architecture`, [ADR-0067](../../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md)).

## Verification and evidence

Compare the imported tree byte for byte with the pinned source tree. Check a
clean clone, licenses and the absence of private dependencies. Validate the
workflow YAML with `actionlint` and `ruby -ryaml`. Record the exact-head
GitHub Actions run URL, the `protected-paths` environment approval, and the
merge dry-run result.

## Stop conditions

Missing authorization, an uncertain repository identity or conflicting existing
source blocks creation. Apart from the one-time Deliver 1 `entire enable`
(checkpoint upload kept off), do not change capture, checkpoint-upload or auth
settings. A split subtask may not merge before the first-merge safeguards exist.

## Acceptance

- `github.com/bajor/unpolar` exists once, `architecture.lock.json` pins
  `unpolar-architecture`, `docs/architecture/` matches the pinned read-only
  snapshot, and `unpolar-architecture` stays live (never archived).
- A seeded broken relative link and a seeded undefined REQ ID each fail
  `make check-fast` and the GitHub Actions `ci-gate` check, and the pre-commit
  hook refuses the commit that stages them.
- A seeded lockfile change holds `policy-approval` in `waiting` on Environment
  `protected-paths` until a maintainer approves it, and
  `entire trail merge --dry-run --json` reports the change unmergeable while
  the check fails or is pending.
- No product capability, R1 readiness or later gate is claimed.
