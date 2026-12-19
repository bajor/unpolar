---
id: "015"
trail: B
repository: github.com/bajor/unpolar
depends_on: ["P14"]
status: Done
completed_at: 2026-12-18
completed_commit: "bee139010bfb514092f7452f30b2b25f717356f7"
completed_ref: "https://entire.com/gh/bajor/-/trails/93/changes/unpolar/18"
---
# 015. Qualify agent-harness safeguards

**[design choice]** Qualify the configured harnesses without duplicating instructions.
Task P03 already vendors the locked skills and generates their discovery links.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Skill distribution](../../21-skills.md)
- [Harness hooks](../../20-enforcement.md#206-agent-harness-hooks)
- [Skill lock and discovery](P03-skill-lock-and-discovery.md)

## Deliver

1. Qualify pre-tool/end-of-turn safeguards for each harness actually in use,
   preserving personal MCP, auth, capture, upload and model-spend settings,
   plus an optional read-only `xcrun mcpbridge` availability/gap check for the
   installed harnesses (moved from `P03` to respect `P03`'s stop condition).
2. Where task P14 recorded that trail creation does not run Git hooks, add the
   pre-tool safeguard that runs `make check-fast` before `entire trail create`,
   for each harness that can intercept the command.
3. Add local R1 verification guidance only for existing commands; later features
   extend it under protected-path review (`POL-01`, ADR-0064). Full-model
   performance skill drafts are not R1 prerequisites.

## Verification and evidence

Show supported hooks reject validation bypasses and failing stop checks, and
refuse trail creation when `make check-fast` fails where the harness can
intercept it. Record capability gaps explicitly; CI remains authoritative
without a fabricated hook.

## Stop conditions

Missing generic Apple skills need canonical upstream PRs, not hand-edited copies.
Do not install integrations or widen agent permissions merely to finish the task.

## Acceptance

Every claimed harness safeguard has an observed result or an explicit unresolved
limitation, and no setting outside the repository changed.
