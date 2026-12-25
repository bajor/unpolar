---
id: "022"
trail: C
repository: github.com/bajor/unpolar
depends_on: ["021"]
status: Done
completed_at: 2026-12-25
completed_commit: "ca6c67d9ce2f11710b8331fe5d0725d6ab1a7796"
completed_ref: "https://entire.com/gh/bajor/-/trails/200/changes/unpolar/38"
---
# 022. Add actual Apple build and smoke jobs

**[design choice]** Native CI asserts behavior and preserves native failure results.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Native commands](../../22-apple-verification.md#222-native-preflight-builds-and-result-inspection)
- [Observable smoke](../../22-apple-verification.md#223-debugging-and-observable-smoke-verification)
- [CI selection](../../24-github-actions-automation.md#242-how-selection-works)

## Deliver

1. Add maintained explicit-destination build/test targets (`make apple-test` for
   iOS simulator covering the `floor-mobile` class per ADR-0065 and native
   macOS, storing separate `build/xcresult/ios-simulator/**/*` and
   `build/xcresult/macos/**/*` outputs, plus `make apple-smoke`), and run a
   hosted `macos-26` Aqua GUI / TCC Accessibility canary for `XCUITest`
   (falling back cleanly to running macOS `XCUITest` on `device-lab` `floor-mac`
   with Swift unit/bridge tests on hosted VMs if hosted `macos-26` lacks
   TCC Accessibility).
2. Select Apple jobs from the product dependency closure and preserve exit status,
   raw output and `.xcresult` identities for the exact source commit.
3. Add a small real smoke journey (`make apple-smoke`): inert launch, absent
   consent and typed bridge response. Also add the `tools/repo` validators for
   `PERF-03` (`perf/memory-ledger.yaml`) and `BUDGET-03` (`perf/budgets.yaml`
   citations) and the initial `.agents/skills/verify-unpolar` skill skeleton
   (registered in `skills.lock.json` `local_skills` and
   `tools/repo/protected-paths.yaml` `verification_skills` under `SKL-02` /
   `POL-01`) so every subsequent R1 task uses them before task 061 finalizes
   the runbook.

## Verification and evidence

Show a seeded warning and a failed smoke assertion make CI fail. Verify an empty
test selector or missing destination cannot pass. Validate changed GitHub Actions workflow YAML
with the official schema validator and attach actual native result links.

## Stop conditions

Do not treat a screenshot, saved result bundle or successful app launch as the
behavioral assertion. Missing Mac GUI/SDK prerequisites block the relevant job.

## Acceptance

APL-01 and initial SMK-01 execute real target behavior on their declared destinations
and report correct failures rather than a successful wrapper command.
