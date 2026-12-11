---
type: ADR
status: Proposed
---
# ADR-0024: Performance is a correctness property

## Context

unpolar runs a model in a process with a hard memory limit (about 187 MB on
iOS) while the user browses. A memory or latency regression does not degrade
gracefully: the extension is killed, filtering stops, or Safari feels slow and
drains the battery. Agents produce code that is functionally correct but
wasteful (per-item messages, unbounded caches, copies of weights) unless
something rejects it mechanically.

## Decision

**[design choice]** Treat budgets like types: a change that exceeds a budget is
wrong, not slow. Every resident allocation in the extension handler is declared
in a memory ledger whose sum must stay under the profile cap. Performance is
checked at every layer: static checks in pre-commit, deterministic work-count
tests in pre-push, host benchmarks and model-size checks in Buildkite, physical
device benchmarks on the device lab, and a runtime governor in the product.
Budgets, caps and the ledger are protected paths.

## Consequences

More checks to build early (bootstrap PR [2/8] and [4/8]); agents must record
memory and work costs when they add code. Deterministic work-count tests catch
most algorithmic regressions without noisy timing. Device measurements stay the
final authority.

## Verification

Specification: [section 29](../29-device-performance.md). Gates PERF-01 to
PERF-07 and MODEL-01 to MODEL-03 in [section 20](../20-enforcement.md).
