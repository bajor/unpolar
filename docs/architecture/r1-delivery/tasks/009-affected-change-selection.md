---
id: "009"
trail: B
repository: github.com/bajor/unpolar
depends_on: ["008"]
status: Done
completed_at: 2026-12-19
completed_commit: "65befd120e3716defcc88f5307195c59ccc06cef"
completed_ref: "https://entire.com/gh/bajor/-/trails/133/changes/unpolar/21"
---
# 009. Implement affected-change selection and make impact

**[design choice]** One selection implementation serves local checks and CI.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Affected closure](../../05-monorepo.md#55-affected-closure)
- [CI selection](../../24-github-actions-automation.md#242-how-selection-works)

## Deliver

1. Extend task P01's maintained changed-file operation with documented ownership
   and reverse-dependency closure in `tools/repo`; include staged/unstaged changes.
2. Handle root-set changes, renames/deletions and filenames safely. Preserve the
   reason each module or always-run check was selected.
3. Expose `make impact`, `make module-check` dispatch, and `tools/repo affected`
   (`--changed-files`, aliased as `changed-files` for CI) consumed by CI, and
   wire `tools/repo affected` into task P09's `docs-only` / `pre-app` scope
   decision if `P09` is already merged (otherwise `P09` plugs it in when it
   runs, and `026a` verifies the final wiring). Do not maintain an independent
   handwritten path list in the pipeline.

## Verification and evidence

Use small registry/diff fixtures for a shared-contract change, docs-only change,
root change, transitive dependency and unusual filename. Assert selected behavior
and explanatory paths, not private implementation structure. Show local/CI parity.

## Stop conditions

Unknown files, unresolved dependencies or a missing merge base fail clearly.
Never interpret a selection error as no work and a successful check.

## Acceptance

The same changed inputs produce the same explained check closure locally and in
CI, with no unowned path silently excluded.
