---
id: "013"
trail: B
repository: github.com/bajor/unpolar
depends_on: ["012"]
status: Done
completed_at: 2026-12-20
completed_commit: "583b9f3a253aec567de77f92530e1cf2229d3ffe"
completed_ref: "https://entire.com/gh/bajor/-/trails/145/changes/unpolar/25"
---
# 013. Establish protected-path and merge safeguards

**[design choice]** Use host gates and human approval, not a custom trust service.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Protected paths](../../20-enforcement.md#204-protected-paths)
- [Policy block](../../24-github-actions-automation.md#244-protected-path-gate)
- [Entire integration](../../24-github-actions-automation.md#247-github-rulesets-and-entire-integration-ghbajor)

## Deliver

1. Extend task P01's authoritative protected-path policy (`tools/repo policy-gate`)
   and existing maintainer block, including release/requirement scope and every
   lockfile (POL-01, PKG-01). Task 016 connects actual test-removal inventory
   when that implementation exists.
2. Recheck the already-connected pipeline and required check using their observed
   identities. Do not postpone initial connection or approval protection to this task.
3. Verify the installed Entire merge dry-run operation against failed, blocked and
   missing checks, without performing a merge or granting agent approval powers.

## Verification and evidence

Use isolated candidate changes for protected paths and removed tests. Record the
exact-head build URL and dry-run results; demonstrate that the agent cannot unblock
the maintainer step. Reconcile configured permissions with the documented policy.
Seed each protected pattern and a dependency lockfile change; PKG-01 must block.
Task 016 supplies the real inventory-removal case, not a fabricated early inventory.

## Stop conditions

Missing owner access or an unsupported host gate blocks readiness. Do not change
credentials/permissions, force a merge or construct an alternative approval server.

## Acceptance

Required current checks and protected changes cannot be approved or bypassed by
the implementation agent, and their behavior is observed on the actual host.
