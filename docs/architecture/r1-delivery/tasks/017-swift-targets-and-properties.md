---
id: "017"
trail: C
repository: github.com/bajor/unpolar
depends_on: ["016", "018"]
status: Done
completed_at: 2026-12-20
completed_commit: "1d5d1e98297d4a61d6f060f784c83a19149a44f9"
completed_ref: "https://entire.com/gh/bajor/-/trails/153/changes/unpolar/28"
---
# 017. Establish Swift targets and property-test support

**[design choice]** Introduce the strict native foundation before business logic.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Layer dependencies](../../05-monorepo.md#56-allowed-dependencies)
- [Pure subset](../../27-functional-core-verification.md#272-compiler-and-syntax-aware-enforcement)
- [Property testing](../../27-functional-core-verification.md#273-mandatory-property-based-testing)

## Deliver

1. Add the root Swift package and only the feature-layer targets currently needed.
   Use Swift 6 strict concurrency and warnings as errors under the approved Xcode.
   Integrate the package with task 018's existing app and extension targets.
2. Qualify and pin the selected property library with a small real value invariant,
   reproducible generation/shrinking and a replayable seeded failure (or apply
   [section 27.3](../../27-functional-core-verification.md#273-mandatory-property-based-testing)'s
   `ADR-0064` fallback to deterministic parameterized Swift Testing `@Test`
   suites if no Swift 6 property package builds cleanly).
3. Wire compiler target restrictions, pure-source checks, `PROP_BUDGET=nightly`
   support in `make module-check` (expanding property sample counts for
   nightly runs), Swift formatting (`FMT-01`: `swift-format`), and Swift
   `DEV-01` lint enforcement (task `010`) into native validation. Keep
   effectful platform APIs out of Domain/Application.

## Verification and evidence

Run `swift test` through the maintained native check, and run `tools/repo
check-open-source` (`OSS-01`) across task 018's app targets as well. Prove a
warning, hidden clock read, re-exported IO dependency, aliased mutable input,
and in-app device/RAM check outside `perf/` cannot pass the declared rules. Do
not add an empty test just to make a runner green.

## Stop conditions

If neither a Swift 6 property package nor [section 27.3](../../27-functional-core-verification.md#273-mandatory-property-based-testing)'s
parameterized Swift Testing `@Test` fallback satisfies PROP-01, stop; do not
remove PROP-01 or weaken checks. Keep model and training targets absent.

## Acceptance

Strict native checks execute real tests and properties and mechanically reject
the named dependency/purity violations.
