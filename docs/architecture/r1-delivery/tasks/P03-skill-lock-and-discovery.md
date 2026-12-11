---
id: "P03"
trail: P
repository: github.com/bajor/unpolar
depends_on: ["P02", "P00a"]
status: Done
completed_at: 2026-12-11
completed_commit: "4cc32e90992424879f43769bfb166595e8e1054c"
completed_ref: "https://entire.com/gh/bajor/-/trails/23/changes/unpolar/3"
---
# P03. Vendor locked generic skills and qualify skill discovery

**[design choice]** The verification skills of tasks P03b to P12 need a locked,
discoverable `create-verification-skill` and the migrated Apple skills from
P00a first. This moves the skill-sync and discovery part of task 015 forward;
task 015 keeps the harness safeguards.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Skill rules](../../21-skills.md#211-rules)
- [Distribution](../../21-skills.md#212-distribution)
- [Harness discovery](../../21-skills.md#213-harness-discovery)
- [SKL-01 and GEN-01](../../20-enforcement.md#203-gate-catalog)

## Dependencies

- P02: component folders, where tasks P10 and P12 place per-app skills.
- P00 and P00a: `simplicity-and-reuse` and the four generic Apple skills merged
  in `github.com/bajor/skills`.

## Deliver

1. Add `skills.lock.json`, `make skills-sync REF=<commit>` and
   `tools/repo check-skills` (SKL-01) in `make check-fast`. Accept the
   canonical `github.com/bajor/skills` -> `bajor/agents` repository redirect
   (`git clone` / HTTPS `-L`, without failing remote URL checks on the alias)
   and read skills from the `skills/<name>/` subdirectory. The
   lock is a protected path.
2. Vendor from `bajor/skills` (`bajor/agents`) the full R1 active set matching
   `docs/specs/skills.lock.example.json` (`blast-radius`, `correct`,
   `create-verification-skill`, `maintain-verification-skill`,
   `simplicity-and-reuse` from task P00, `test-unit-review`, `statechart`,
   `typescript-best-practices`, `tdd`, and the
   migrated Apple skills `apple-build-verify`, `apple-debug`,
   `apple-smoke-test`, `apple-performance` once moved from `bajor/tools-configs`
   per section 25.5). Verify catalog provenance, notices and the exact source
   commit. Vendor other skills when a task needs them.
3. Generate discovery links for the root `.agents/skills/` and for every
   component folder's `.agents/skills/`: `.claude/skills` and the path each
   installed harness (Codex, OpenCode, the Antigravity CLI) documents in its
   help. GEN-01 fails
   on a stale or missing link.
4. Verify in synced `docs/architecture/21-skills.md` that application-specific
   component skills in `.agents/skills/` are documented (if an architecture
   note is needed, update `github.com/bajor/unpolar-architecture` first and refresh
   via `tools/repo sync-architecture`; never edit `docs/architecture/` directly).

## Verification and evidence

Edit one byte of a vendored skill and change the lock on disposable branches.
Start fresh sessions in each installed harness at the root and in a component
folder that holds a fixture skill; record what each lists.

## Stop conditions

Missing upstream content needs a `bajor/skills` PR, not a local edit. Do not
change personal harness settings, MCP configuration or permissions.

## Acceptance

- SKL-01 fails on the one-byte edit with the skill and file name, locally and
  in GitHub Actions.
- The lock change leaves the build blocked until a maintainer unblocks it.
- A fresh Claude Code session lists the vendored skills at the root and the
  fixture skill in its component folder. Each other harness has an observed
  result or a recorded limitation.
- A removed discovery link fails GEN-01.
