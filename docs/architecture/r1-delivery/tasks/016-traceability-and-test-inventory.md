---
id: "016"
trail: B
repository: github.com/bajor/unpolar
depends_on: ["013", "015"]
status: Done
completed_at: 2026-12-20
completed_commit: "d0f865a0cb54c607a600f6c8b7044f736a101385"
completed_ref: "https://entire.com/gh/bajor/-/trails/149/changes/unpolar/27"
---
# 016. Add requirement traceability and test-inventory protection

**[design choice]** Track actual delivered behavior without duplicating requirements.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Feature-map sources](../../23-feature-maps-and-formal-verification.md#231-map-sources)
- [REQ definitions](../../02-product-business-architecture.md#stable-requirement-references)
- [TRACE-01 and TINV-01](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Parse the authoritative requirement definitions and current implemented portions
   under the approved bootstrap policy. Do not require unshipped R2 tests, or
   inference tests before group I ships them.
2. Collect real native test tags/inventory (`@task-<ID>` and `REQ-*` in Swift
   Testing `@Test`, Vitest, pytest and XCUITest native test suites) and
   compare removal against the merge base. Make protected changes visible
   instead of silently accepting a smaller suite. Connect removed-test results
   to task 013's existing POL-01 block and verify an actual removed test
   requires maintainer approval.
3. Extend `008`'s `make check-repo` with `TRACE-01` and `TINV-01` alongside
   `BDD-01` and `CHG-01` as the maintained repository check invoked by `make check`
   (Stage `P`) as well as by the unconditional CI traceability step. Preserve
   explicit failure on malformed/unreadable inputs.

## Verification and evidence

Seed an unknown REQ tag, an implemented portion without coverage, a removed test
and a falsely declared future portion. Positive fixtures must exercise actual
inventory extraction, not a handwritten expected list substituting for the scan.

## Stop conditions

Do not add dummy tests that merely mention an ID or redefine requirements in a
second table. Ambiguous portion mapping returns to task 001.

## Acceptance

Current coverage cannot disappear unnoticed, future work cannot count as delivered,
and the repository check fails on each seeded traceability violation.
