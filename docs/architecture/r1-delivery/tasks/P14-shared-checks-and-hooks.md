---
id: "P14"
trail: P
repository: github.com/bajor/unpolar
depends_on: ["P08", "P03d", "P03e"]
status: Done
completed_at: 2026-12-12
completed_commit: "bb5f823a251caac439699243ec5b81fedba0b677"
completed_ref: "https://entire.com/gh/bajor/-/trails/46/changes/unpolar/9"
---
# P14. Share check scripts and install pre-commit and pre-push hooks

**[user requirement, 2026-11-18]** The same scripts run locally and in GitHub Actions
(`STYLE-01` `visual-check` stays nightly/advisory per `ADR-0064`). Automate as many applicable `AGENTS.md` rules as
practical so failures are caught before a GitHub Actions run. This task absorbs task
014.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Validation layers](../../20-enforcement.md#202-layers)
- [Entire settings](../../17-entire-architecture.md#settings-to-preserve)
- [Shared pipeline code](../../24-github-actions-automation.md#245-shared-and-local-workflow-code)

## Dependencies

- The active R1-Essential checks of `P01`, `P02`, `P03`, `P03a`, `P03d`,
  `P03e`, `P07`, and `P08` (`P04`, `P05`, `P06`, `P13` are withdrawn), which
  this task wires into local hooks (using changed-files path matching as a
  temporary fallback until task `009` plugs in `tools/repo affected`; `P09`'s
  `PERF-09` device checks run in parallel once `018` + `017a` land and wire
  into `device-lab` CI rather than local hooks).

## Deliver

1. Extend task P01's untracked `.git/hooks/` pre-commit and pre-push wrappers
   (keeping `core.hooksPath` unset and detecting Entire's `# Entire CLI hooks`
   shim to install into `.pre-entire` guarded by
   `[ -z "${ENTIRE_CHAINING_PRE_PUSH:-}" ]` so Entire hook updates never
   clobber protected `.githooks/**` or invoke `entire` twice): `pre-commit`
   runs `make check-fast`, and `pre-push` runs `make check` on the affected
   closure. Per
   [ADR-0064](../../adr/0064-architecture-review-hardening.md) decision 16,
   neither hook runs physical device benchmarks (`PERF-09` runs on `main`,
   nightly, release and perf/engine branches), advisory `visual-check`
   (`STYLE-01`), or weekly `make check-perf-reports` (`PERF-12`). A second
   `make bootstrap` changes nothing.
2. Every check is one script called through a `make` target. Hooks and
   GitHub Actions jobs call the same targets; no check logic lives in hook files or
   pipeline YAML.
3. Check every rule in the root and nested `AGENTS.md` files against synced
   `docs/architecture/20-enforcement.md` (updating `unpolar-architecture` and
   `architecture.lock.json` first if any entry is missing) as: automated (gate,
   command, stage), automated by a named later task, or judgment (the skill
   that covers it). Automate now the practical ones no other task owns, such as
   no Mermaid blocks and text diagrams at most 80 columns.
4. Check with the installed help and one observed run whether
   `entire trail create` runs Git pre-push hooks. If it does not, record the
   gap; task 015's harness safeguard and task P15's CI become the enforcement
   points.

## Verification and evidence

In a disposable fixture repository, show a failing check blocks commit and
push, capture hooks still run, and a second bootstrap does not run hooks twice.
Seed one violation per newly automated rule. Verify no global Git setting or
checkpoint-upload setting changed.

## Stop conditions

Do not overwrite unfamiliar hooks, use `--no-verify` or skip a check whose
prerequisite is missing. Report a hook conflict with the safe next step.

## Acceptance

- A seeded `make check-fast` violation blocks the commit, and a seeded
  `make check` violation blocks the push, while docs-only and ordinary pushes
  are never blocked by physical device runs or advisory checks (ADR-0064).
- Each newly automated rule fails on its seeded violation, locally and in CI.
- Every `AGENTS.md` rule appears in the catalog list with one classification.
- The trail-creation hook behavior is recorded from an observed run.
