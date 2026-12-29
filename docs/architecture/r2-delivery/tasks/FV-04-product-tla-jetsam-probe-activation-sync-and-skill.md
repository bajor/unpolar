---
type: Issue
id: "FV-04"
trail: FV
repository: github.com/bajor/unpolar
depends_on: ["BYOM-04"]
status: Deferred
release: R5
---
# FV-04. Product TLA+ state machines (`ByomJetsamProbe`, `ModelActivationRollback`) and `verify-product-formal` skill

*(Note: this file retains its historical `-sync-` filename slug for link
stability; sync and collection were withdrawn by
[ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
`FV-A14`.)*

**Amended, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): no release collects or syncs data, so the capture and sync model and its dependency on the withdrawn card COL-02 are removed.

**[user requirement, 2026-12-21 UTC]** Delivers the two product-side TLA+
models (`FORM-01`) in `github.com/bajor/unpolar` — including Jetsam `SIGKILL`
crash-recovery verification for `OnDeviceQualificationProbe` (`BYOM-03`) — and
generates the local anti-drift `verify-product-formal` skill
([ADR-0080](../../adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md),
[section 23.3](../../23-feature-maps-and-formal-verification.md#233-formal-checks-form-01)).

## Read first

- [ADR-0080](../../adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md)
- [Section 23.3 Formal checks](../../23-feature-maps-and-formal-verification.md#233-formal-checks-form-01)
- [BYOM-03](BYOM-03-on-device-qualification-probe.md) and [077](../../r1-delivery/tasks/077-model-import-and-rollback.md)
- `FORM-01` and `PROP-01` in the [gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Vendor `create-formal-verification-skill`, `maintain-formal-verification-skill`,
   and `statechart` from pinned `github.com/bajor/skills` into
   `unpolar/skills.lock.json` (`SKL-01`).
2. Author and check two compact TLA+ models in `github.com/bajor/unpolar`
   using pinned JRE/TLC and `/statechart` (Nightly and R5 release `FORM-01`):
   - `ByomJetsamProbe.tla` (`BYOM-03` / `BYOM-04`): models `WriteMarker`,
     `LoadCandidate`, `RunFixture`, `Unload`, `ClearMarker`, non-deterministic
     `JetsamSigkill` (and user force-quit) at every step, and
     `NextLaunchRecovery`, proving `ActiveTupleAlwaysUsable`,
     `NoAutoResumeCrashLoop` (`InterruptedProbe` refuses automatic resume so
     zero crash loop can occur while allowing an explicit user-initiated retry
     after warning instead of irreversible hash blacklisting), and
     `MarkerBeforeAnyWeight`.
   - `ModelActivationRollback.tla` (`model-management`, `077` / `BYOM-04`):
     proves never activating an unvalidated, mismatched, or `PromptFit`-failing
     tuple, at most one active generation, and safe rollback on interrupted swap.
3. Pair every TLA+ invariant with a `PROP-01` property test against the real
   Swift transitions (`ActivationTransition`, `ProbeRecovery`).
4. Generate `.agents/skills/verify-product-formal/SKILL.md` with
   `create-formal-verification-skill` (recording covered Swift files and
   rebase-invariant `covered_tree_sha256`) and verify the upkeep loop with
   `maintain-formal-verification-skill`.

## Verification and acceptance

- Both TLA+ models pass `FORM-01` via `/statechart` with zero invariant
  violations, non-zero explored states, and zero timeouts (`<= 10 min`).
- Seeded breaks produce plain-language `/statechart` counterexamples that replay
  against real Swift code:
  - writing `probe_in_progress` after `LoadCandidate` breaks `MarkerBeforeAnyWeight`
    and `NoAutoResumeCrashLoop` (explicit user-initiated retry after warning
    remains allowed, while automatic resume on launch is never allowed);
  - removing the `PromptFitPort` guard breaks `ModelActivationRollback`;
- `verify-product-formal` detects a scratch edit to a covered Swift file past
  `covered_tree_sha256`.
