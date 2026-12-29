---
id: "025"
trail: C
repository: github.com/bajor/unpolar
depends_on: ["022"]
status: Done
completed_at: 2026-12-27
completed_commit: "d38458e9fd23284f0ce039d04ee9425d0ba8e5ca"
completed_ref: "https://entire.com/gh/bajor/-/trails/229/changes/unpolar/44"
---
# 025. Qualify mutation and formal-check tooling

**[design choice]** Use maintained verification tools and report their actual limits.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Mutation policy](../../27-functional-core-verification.md#274-mutation-testing-nightly--r2)
- [Formal checks](../../23-feature-maps-and-formal-verification.md#233-formal-checks-form-01)
- [Failure qualification](../../27-functional-core-verification.md#276-deliberate-failure-acceptance-and-unresolved-work)

## Deliver

1. Qualify pinned Stryker and Swift muter behavior on small nonempty fixture targets.
   Preserve the explicit Swift qualification/nightly policy; do not remove MUT-01.
2. Qualify the selected maintained formal checker with a bounded local state-machine
   fixture and a real counterexample. Do not build a custom checker or runner.
3. Record tool versions, replay artifacts, invalid mutants, worker failures and
   proof bounds. Training-language mutation is not introduced for a nonexistent R1 feature.
4. Integrate the qualified `MUT-01` (`make module-mutation`) and R1 `FORM-01`
   TLC toolchain canary (`make check-formal-canary` on `ubuntu-latest` using the
   bounded local state-machine fixture, proving counterexample detection and
   zero-state failure; full `make module-formal` for `model-management`
   activates in R2 alongside deferred task `077`) into
   `unpolar-nightly` selection (removed from R1 Stage-B PR blocking per
   [ADR-0064](../../adr/0064-architecture-review-hardening.md)), with nonempty
   real target registration and correct failure propagation (keeping Swift
   `MUT-01` on `continue-on-error: true` in `nightly.example.yml` if `muter` fails
   qualification against Swift 6.3.3 `@Test`).

## Verification and evidence

Show a meaningful behavioral mutant is detected by its assertion, a compile-invalid
mutant is not counted as killed, and a timeout makes nightly validation nonpassing.
Zero explored formal states must fail. Run the generated nightly canary jobs.

## Stop conditions

Unsupported required tooling needs the architecture's explicit qualification outcome,
not an unapproved exception, weakened threshold or homegrown substitute.

## Acceptance

The selected verification tools have reproducible success/failure evidence and run
cleanly in `unpolar-nightly` via `make check-formal-canary` and `MUT-01` in R1
(and full `make module-formal` in R2+ when `077` ships).
