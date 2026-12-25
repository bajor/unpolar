---
type: Issue
id: "DTI-03"
trail: Determinism
repository: github.com/bajor/unpolar
depends_on: ["DTI-02", "ENG-05"]
status: Withdrawn
release: R2
---
# DTI-03. Qualify repeatability through the product handler

**Withdrawn, 2026-12-24** ([ADR-0083](../../adr/0083-withdraw-deterministic-inference.md)): the deterministic-inference requirement (`REQ-DETERMINISTIC-INFERENCE`, `DEC-03`) is withdrawn from the architecture, so this card does not run. The following material records the earlier design.

**[design choice]** Completes REQ-DETERMINISTIC-INFERENCE in the free app.
The product integrates the qualified engine; it does not duplicate its
runtime mechanism or make training a prerequisite.

## Read first

- [ADR-0061](../../adr/0061-deterministic-inference-in-r2.md)
- [Pipeline contract and test matrix](../../35-deterministic-inference.md)
- [DTI-02](DTI-02-deterministic-engine.md) and its released tag
- [Cache identity](../../09-data-architecture.md#cache-identity-and-lifetime)
- DEC-03 in the [gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. The product owner pins the first qualified DecisionKit release after
   ENG-05, whose engine is the Rust core ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)). Bind its
   execution policy into cache/preparation identity; invalidate on model,
   runtime, or execution-policy changes (never OS build or app build number
   alone, preserving the `PreparationStamp` invariant of
   [ADR-0064](../../adr/0064-architecture-review-hardening.md) and `MODEL-03`). Model admission uses the pinned contract,
   including its local repeatability self-check; no producer report replaces
   on-device validation or widens the import boundary.
2. Run section 35.4 in the real Safari handler on each floor device: cache
   bypass and hits, eviction, cold/warm prefixes, tab/question interleaving,
   cancellation, process death and restart. Compare complete probability
   vectors and decisions, including thresholds below/equal/above the sum.
3. Verify current filter/reveal generations and fail-open behavior. A timeout
   is observable `unavailable`, not a different numeric answer. Changed input
   or model invalidates old results; devices with different models are not
   compared for equality.
4. Store per-device records and run the inference/product `perf-report`
   workflows. Refresh `unpolar-performance` from those records, separating
   zero repeat drift, MODEL-05 drift and the latency/memory cost.

## Verification and acceptance

Given the same extracted input and fixed configuration, when a result is
recomputed after eviction or handler restart, then its bits and decision
equal the original. Given a reveal followed by a late identical reply, then
the post stays revealed. Given changed options, weights or execution policy,
then the old cache entry is not reused. Given a changed hiding set or
threshold alone, then current policy reuses the same probabilities correctly.

Accept only with passing DEC-03, ordinary inference/performance gates and
device records for the product commit and pinned engine on every floor
device. Missing hardware or any mismatch blocks the R2 determinism claim.
Write and pass DTI-03-bdd; publish only measured claims on the limits page.
