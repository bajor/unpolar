---
id: "007"
trail: P
repository: github.com/bajor/unpolar
depends_on: ["P08", "P03d", "P03e"]
status: Done
completed_at: 2026-12-16
completed_commit: "4745aee00124d68be56818be683235e787ced6b2"
completed_ref: "https://entire.com/gh/bajor/-/trails/53/changes/unpolar/13"
---
# 007. Pin the toolchain and reproducible bootstrap

**[design choice]** Make supported local and CI environments reproducible.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Technology prerequisites](../../12-technology-decisions.md)
- [Native preflight](../../22-apple-verification.md#222-native-preflight-builds-and-result-inspection)
- [CI queues](../../24-github-actions-automation.md#243-runners-and-hardware)

## Deliver

1. Record approved versions of repository tooling, Swift/Xcode and the future
   TypeScript toolchain. Verify installed capabilities rather than inventing pins.
2. Add idempotent bootstrap/preflight entry points with actionable missing-tool
   errors. Distinguish portable checks from Apple-only checks.
3. Verify and reuse task P01's already-qualified foundation bootstrap and its
   approved YAML parser. Extend tool coverage, not the parser dependency boundary;
   never introduce a second or partial YAML parser.
4. Pin only currently needed dependencies. Keep training, model conversion and
   Premium packages out; defer language/runtime installation until it is used.

## Verification and evidence

Run bootstrap twice in supported clean environments and record tool/version output.
Exercise one missing/incompatible prerequisite and prove it fails before validation
is reported. Document actual local equivalents for current CI checks.

## Stop conditions

Do not install full Xcode, change system selection, credentials or personal harness
configuration without authorization. Unsupported required tooling is a blocker.

## Acceptance

The maintained bootstrap is repeatable, minimal and explicit about platform limits;
it does not require training dependencies to prepare an R1 workspace.
