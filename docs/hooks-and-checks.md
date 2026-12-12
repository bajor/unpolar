# Shared Checks and Local Git Hooks

All repository checks run as single scripts under `tools/repo/` invoked through
`Makefile` targets. Both local git hooks (`.githooks/`) and GitHub Actions
workflows (`.github/workflows/ci.yml`) call the same `make` targets (or the
pinned `github.com/bajor/github-workflows` `HYG-01` reusable workflow whose
local equivalent is `make check-hygiene`), keeping zero check logic in hook
files or pipeline YAML (`GEN-01`).

## Installed Hook Behavior

`make bootstrap` invokes `tools/repo install-hooks`, which installs untracked
executable wrappers under `<git-common-dir>/hooks/` while keeping
`core.hooksPath` unset so Entire CLI hook updates never dirty tracked
`.githooks/**`:

- **`pre-commit`** calls `.githooks/pre-commit`, which runs `make check-fast STAGED=1`
  (staged `GEN-01`, `DOCS-01`, `OWN-01`, `SKL-01`, `OSS-01`, and `HYG-01` checks).
- **`pre-push`** calls `.githooks/pre-push`, which runs `make check` on the
  repository closure (`check-fast-portable` including `TEST-01`, `CHG-01`,
  `BDD-01`, `HYG-01`, and `check-workflows`). When `.git/hooks/pre-push` holds
  Entire's `# Entire CLI hooks` shim, the wrapper installs as
  `pre-push.pre-entire` and chains `entire hooks git pre-push "$1"` only when
  `ENTIRE_CHAINING_PRE_PUSH` is unset so neither hook runs twice.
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
  required"* and does not document whether Git `pre-push` hooks run.
- **Observed run (2026-12-12 UTC):** pending observation on `github.com/bajor/unpolar`
  trail publication (already observed executing `.git/hooks/pre-push` before
  pushing `docs/p14-docs-gate-catalog` on `github.com/bajor/unpolar-architecture`
  Trail `#45`; will be updated with the exact `unpolar` observation before merge).
