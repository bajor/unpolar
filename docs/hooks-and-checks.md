# Shared Checks and Local Git Hooks

All repository checks run as single scripts under `tools/repo/` invoked through
`Makefile` targets. Both local git hooks (`.githooks/`) and GitHub Actions
workflows (`.github/workflows/ci.yml`) call the same `make` targets (or the
pinned `github.com/bajor/github-workflows` `HYG-01` reusable workflow whose
local equivalent is `make check-hygiene`), keeping zero check logic in hook
files or pipeline YAML (`GEN-01`). For pinned toolchain versions and the full
CI-to-local equivalence table, see
[toolchain-and-bootstrap.md](toolchain-and-bootstrap.md).

## Installed Hook Behavior

`make bootstrap` invokes `tools/repo install-hooks`, which installs untracked
executable wrappers under `<git-common-dir>/hooks/` while keeping
`core.hooksPath` unset so Entire CLI hook updates never dirty tracked
`.githooks/**`:

- **`pre-commit`** calls `.githooks/pre-commit`, which runs `make check-fast STAGED=1`
  (staged `GEN-01`, `DOCS-01`, `OWN-01`, `SKL-01`, `OSS-01`, `LIC-01`, `SEC-01`,
  source quality/graph, and `HYG-01` checks; see
  [hygiene-and-licensing.md](hygiene-and-licensing.md)).
- **`pre-push`** calls `.githooks/pre-push`, which runs `make check` on the
  repository closure (`check-fast-portable` including `TEST-01`, `CHG-01`,
  `BDD-01`, `HYG-01`, and `check-workflows`). When `.git/hooks/pre-push` holds
  Entire's chaining shim (`# Entire CLI hooks` with `ENTIRE_CHAINING_PRE_PUSH`
  invoking `pre-push.pre-entire`), the wrapper installs as `pre-push.pre-entire`
  and chains `entire hooks git pre-push "$1"` only when
  `ENTIRE_CHAINING_PRE_PUSH` is unset so neither hook runs twice. When
  `.git/hooks/pre-push` holds Entire's 5-line non-chaining shim (generated when
  `entire enable` ran on a repo without a prior `pre-push` hook), `install-hooks`
  replaces it with the managed wrapper in `.git/hooks/pre-push` (which runs
  `.githooks/pre-push` and then `entire hooks git pre-push "$1"`) and removes
  any unreferenced managed `pre-push.pre-entire` backup so `pre-push` never
  silently skips validation.
- **ADR-0064 exclusions:** Neither `pre-commit` nor `pre-push` executes physical
  device benchmarks (`PERF-09` / `make check-r1-performance`), advisory visual
  checks (`STYLE-01` / `make visual-check`), or weekly report checks (`PERF-12`
  / `make check-perf-reports`).
- **Idempotency and stop conditions:** Running `make bootstrap` a second time
  leaves installed wrappers untouched. `tools/repo install-hooks` refuses to
  overwrite unfamiliar hooks and refuses to run when `core.hooksPath` is set,
  reporting the safe next step instead of bypassing or clobbering user hooks.

## AGENTS.md Rule Classification Catalog

Every normative rule across root `AGENTS.md` and all nested `**/AGENTS.md` files
is classified exactly once in [agents-rules-catalog.yaml](agents-rules-catalog.yaml)
(`DOCS-01`, verified by `make check-agents-catalog` in `make check-fast`) as one
of:

- `automated` (active gate in `docs/architecture/20-enforcement.md`, command, stage),
- `later_task` (named later R1/R2 task card owning the gate), or
- `judgment` (covering verification/review skill).

## Observed `entire trail create` Hook Behavior

- **Installed CLI:** `Entire CLI 0.12.2` (`darwin/arm64`)
- **Installed help (`entire agent-help trail create`):** states *"In the current
  repository, publish the local branch first; no separate commit or push is
  required"* and does not document Git `pre-push` hook execution as a contract.
- **Observed runs (2026-12-12 UTC):**
  1. On `github.com/bajor/unpolar-architecture` (Trail `#45`, commit
     `1421e6858e85afe1d18c3ca599f0107b2bd1cc2f`), where `.git/hooks/pre-push`
     held Entire's chaining shim (`ENTIRE_CHAINING_PRE_PUSH` chaining to
     `pre-push.pre-entire`), `entire trail create` invoked `git push` without
     `--no-verify` and executed the full `pre-push` validation suite before
     pushing objects to `origin`.
  2. On `github.com/bajor/unpolar` (Trail `#46`, commit
     `28d57f783563937219f68aa77f6c715cf2af4cc0`), where `entire enable` had
     installed a 5-line non-chaining shim lacking `# Chain: run pre-existing hook`,
     `entire trail create` executed only that 5-line shim and never invoked
     `pre-push.pre-entire`, bypassing `make check`. P14 updated
     `tools/repo/install_hooks.py` to detect non-chaining Entire shims and
     install the managed wrapper directly in `.git/hooks/pre-push` (chaining
     `entire hooks git pre-push "$1"` afterward), restoring `pre-push`
     enforcement on both `git push` and `entire trail create`.
- **Recorded gap and enforcement points:** `entire agent-help trail create` does
  not guarantee Git `pre-push` execution across future CLI versions or remote-only
  `--repo` / `--branch-action create` flows that do not run local `git push`.
  Task `015`'s harness pre-tool safeguard (running `make check-fast` before
  `entire trail create`, documented in
  [harness-safeguards-and-verification.md](harness-safeguards-and-verification.md))
  and task `P15`'s GitHub Actions `ci-gate` remain the
  authoritative enforcement points.

## Observed GitHub Actions Setup (`github.com/bajor/unpolar`, Task P15)

Observed via the GitHub API on `2026-12-12`:

- **Repository merge policy:** public repository, default branch `main`,
  `allow_rebase_merge: true`, `allow_merge_commit: false`,
  `allow_squash_merge: false`, `delete_branch_on_merge: true`.
- **Workflows:** 1 active workflow — `CI` (`.github/workflows/ci.yml`, ID
  `450007228`).
- **Branch Ruleset:** `#29292824` (`main-protection`, `active`, target
  `~DEFAULT_BRANCH`), enforcing `deletion`, `non_fast_forward`,
  `required_linear_history`, `pull_request` (`allowed_merge_methods: ["rebase"]`,
  `require_extra_approval_for_unattributed_changes: true`), and
  `required_status_checks` (`strict_required_status_checks_policy: true`,
  required check `ci-gate`, GitHub Actions integration `15368`).
- **Environments:** 1 environment — `protected-paths` (ID `30405190612`,
  `protection_rules: []` during single-owner R1 delivery so `policy-gate` +
  `policy-approval` run without manual pause while preserving the environment
  gate boundary).
- **Runners:** hosted GitHub Actions runners (`ubuntu-latest`, `macos-26`)
  execute active PR evidence checks (`check-changelog` / `CHG-01` and exact-commit
  `check-behavioral-coverage` / `BDD-01` with zero `continue-on-error: true`).
  Self-hosted runners count is `0` (`device-lab-floor-mobile` and
  `device-lab-floor-mac` job templates target `[self-hosted, macOS, ARM64,
  device-lab, <floor-mobile|floor-mac>]` with per-device `concurrency` plus
  canonical `tools/device-lock acquire --device <floor-mobile|floor-mac> -- ...`
  mutual exclusion in `tools/repo/device_lab.py`, eligible only on `main`,
  `perf/*`, `bump/*`, `nightly`, and `release` with `docs-only` excluded, and
  kept disabled until task `017b` provisions the runners).

## Observed Protected-Path & Merge Safeguards Recheck (Task 013)

Re-verified via the GitHub API on `2026-12-20`:

- **Workflows:** 2 active workflows — `CI` (`.github/workflows/ci.yml`, ID
  `450007228`) and `Nightly` (`.github/workflows/nightly.yml`, ID `461050648`).
- **Branch Ruleset & bypass policy:** `#29292824` (`main-protection`, `active`,
  `~DEFAULT_BRANCH`), `bypass_actors: []`, `current_user_can_bypass: "never"`,
  `required_status_checks`: `ci-gate` (`integration_id: 15368`,
  `strict_required_status_checks_policy: true`), `allowed_merge_methods: ["rebase"]`,
  and repository merge policy `allow_rebase_merge: true`,
  `allow_merge_commit: false`, `allow_squash_merge: false`,
  `delete_branch_on_merge: true`.
- **Protected-paths policy & permissions reconciliation:**
  - `tools/repo/protected-paths.yaml` is the sole policy file read by
    `tools/repo policy-gate` (`POL-01`, `PKG-01`, `SKL-02`), mirrored statically
    in `.github/CODEOWNERS`. `policy-gate` runs unconditionally in `CI`,
    reports each matched path with its matching pattern (`protected_match=`),
    flags lockfiles (`Package.resolved`, `pnpm-lock.yaml`, `uv.lock`,
    `skills.lock.json`, `architecture.lock.json`, `perf/bundled-models.lock.json`)
    and `modules.yaml` `protected_registry_fields` plus test removals detected by
    `TINV-01` (`tools/repo/traceability.py`, Task `016`), and triggers
    `policy-approval` on GitHub Environment `protected-paths` (ID `30405190612`).
    `make check-traceability` (`TRACE-01`, `TINV-01`) runs inside `make check-repo`
    (`make check`) and in the unconditional CI `check-traceability` job.
  - The implementation agent's `GH_TOKEN` cannot administer repository Actions
    permissions (`GET /repos/bajor/unpolar/actions/permissions` returns HTTP
    `403 Resource not accessible by personal access token`) and cannot bypass
    Ruleset `#29292824` (`current_user_can_bypass: "never"`).
  - Per the owner's R1 automation instruction (`2026-12-18`, tracked for R2
    restoration in [POL-R2-01](architecture/r2-delivery/tasks/POL-R2-01-reenable-protected-paths-manual-approval.md)),
    `protection_rules` on Environment `protected-paths` is `[]` during
    single-owner R1 while `policy-gate`, `policy-approval`, `CODEOWNERS`, and
    `tools/repo/protected-paths.yaml` stay active in CI; restoring
    `required_reviewers = owner` at the start of R2 holds `policy-approval` in
    `waiting` until a maintainer approves in GitHub.
