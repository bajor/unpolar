---
type: Issue
id: "ARCH-SYNC-R2-01"
trail: R2
release: R2
repository: github.com/bajor/unpolar-inference
depends_on: ["065a"]
owner_gate: false
status: Deferred
---
# ARCH-SYNC-R2-01. Add `verify-engine-arch-sync` skill synchronizing engine architecture to `unpolar-performance` (R2 start)

**[user requirement, 2026-12-24 UTC; Deferred to start of R2]**
At the beginning of R2 — immediately after R1 completes (`065a`), alongside
the other R2 start gates (`PERF-R2-01`, `POL-R2-01`, `CI-R2-01`, `DEAD-R2-01`;
`ENG-01` is decoupled so iPad headroom can run early per
[ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)) — create and qualify a local pre-push verification skill
`verify-engine-arch-sync` in `github.com/bajor/unpolar-inference` (gate
`ARCH-SYNC-01`, [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md)).

`github.com/bajor/unpolar-inference` (`docs/r2-engine-architecture.md`,
`docs/r2-model-requirements.md`, and `docs/diagrams/`) is the **authoritative
source of truth** for the R2 Rust engine architecture, layer topology, Static
Arena / TCB layout, type-level design, and R1-vs-R2 comparison. Whenever any
engine architecture document, crate boundary, build profile, or diagram changes
in `unpolar-inference`, `verify-engine-arch-sync` reads
`../unpolar-performance/data/sync-manifest.json` and verifies that every mapped
Polish conceptual page (`src/silnik-r2.html`, `src/bezpieczenstwo-r2.html`,
`src/architektura-systemu.html`, `src/fizyka-optymalizacji.html`, etc.) and its
monochrome SVG diagrams under `src/diagrams/*.svg` in
`github.com/bajor/unpolar-performance` are updated (via
`sync-engine-architecture` -> `bro-visual-review` with `bro-model`) and match
the source of truth, failing before push if drift exists.

## Read first

- [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md)
- [R2 delivery README](../README.md)
- [Section 21, skills](../../21-skills.md)
- Gate `ARCH-SYNC-01` in [section 20.3](../../20-enforcement.md#203-gate-catalog)
- Draft skill [`verify-engine-arch-sync`](../../../agents/unpolar-inference/.agents/skills/verify-engine-arch-sync/SKILL.md)
- `github.com/bajor/unpolar-inference/docs/r2-engine-architecture.md`
- `github.com/bajor/unpolar-performance/src/silnik-r2.html`

## Deliver

1. **Extend existing `.agents/skills/verify-performance-sync/` and add
   `.agents/skills/verify-engine-arch-sync/`** in `github.com/bajor/unpolar-inference`
   (reusing `verify_performance_sync.py` + `../unpolar-performance/scripts/sync_manifest.py`
   rather than duplicating a second divergent pre-push script) so the unified
   check verifies:
   - whether any engine architecture source path (`docs/r2-engine-architecture.md`,
     `docs/r2-model-requirements.md`, `docs/diagrams/**`, `Cargo.toml`,
     `crates/*/Cargo.toml`, `engine-build-config.yaml`, `formal/hardware-tcb.yaml`)
     changed since the `source_commits.unpolar-inference` SHA pinned in
     `../unpolar-performance/data/meta.json`;
   - that every page and conceptual SVG diagram mapped to changed sources in
     `../unpolar-performance/data/sync-manifest.json` (including
     `src/silnik-r2.html`, `src/bezpieczenstwo-r2.html`, and `src/diagrams/*.svg`)
     matches the current crate topology (`MOD-01`), R1-vs-R2 comparison rows,
     Static Arena / TCB thresholds, Rust type-level design invariants, and
     verification stack recorded in `unpolar-inference` (synced via
     `sync-engine-architecture` -> `bro-visual-review` with `bro-model`);
   - that `make -C ../unpolar-performance check` passes (including `build.py --check`
     and `check_site.py`);
   - resolves the sibling `unpolar-performance` checkout via
     `UNPOLAR_PERFORMANCE_REPO` env override (matching all sibling
     `verify-performance-sync` scripts and falling back to `git rev-parse
     --git-common-dir` sibling `../unpolar-performance` so git worktrees never
     fail path lookup);
   - **CI / container behavior without sibling checkout (`PO-08`, `SG-08`):**
     consistent with the local-only sibling-checkout exception in
     [section 20.2](../../20-enforcement.md#202-layers) (`PERF-12` / `SMK-02`),
     `ARCH-SYNC-01` (`Stage: P I`) runs locally on developer pushes where
     `../unpolar-performance` (or `UNPOLAR_PERFORMANCE_REPO`) is present and
     fails closed if a local checkout is missing or dirty. In stateless CI
     runners or ephemeral containers where no sibling `unpolar-performance`
     checkout exists (and `CI=true` with `--allow-missing-sibling-in-ci`),
     the script exits `0` with an explicit `"skipped: no sibling
     unpolar-performance checkout in CI (local-only pre-push gate per
     section 20.2)"` diagnostic rather than failing Stage-`B` CI builds or
     requiring cross-repo checkout tokens;
   - **Non-deadlocking GitHub Branch Ruleset merge order (`ADR-0085`):**
     never push locally to protected `main` and never pin an unmerged
     feature-branch SHA into `unpolar-performance/data/meta.json`. The exact
     workflow is: (a) on the `unpolar-inference` feature branch, run
     `--branch-safe` and push/open the PR; (b) once green, merge via
     `entire trail merge` / `gh pr merge --rebase` so `origin/main` gets the
     final commit SHA; (c) update `unpolar-performance` (`sync-engine-architecture`
     -> `bro-visual-review` -> `data/meta.json` `source_commits.unpolar-inference`
     = merged `origin/main` SHA -> `make build && make check`) and push
     `unpolar-performance` `main`; (d) run strict `verify-engine-arch-sync`
     on updated `unpolar-inference` `main` to confirm green parity.
2. **Wire into `pre-push`** alongside `verify-inference-contract`,
   `verify-performance-sync`, and `verify-dead-code` (`DEAD-R2-01`).
3. **Prove the skill (seeded-break test):** make a scratch edit changing a crate
   name or threshold in `docs/r2-engine-architecture.md` without updating
   `../unpolar-performance/src/silnik-r2.html`, confirm `verify-engine-arch-sync`
   fails with the exact drifted item, then revert the scratch edit and confirm
   the clean pass. Record the command and output in the R2 handoff.

## Verification and acceptance

- `.agents/skills/verify-engine-arch-sync/` passes on `main` with strict
  parity against `../unpolar-performance/src/silnik-r2.html` and
  `data/meta.json`.
- The seeded-break test fails on unsynced architecture edits and passes once
  synced or reverted.
- The `pre-push` hook executes the skill (`ARCH-SYNC-01`), failing closed on
  local developer machines when `../unpolar-performance` is missing or drifted
  and emitting an explicit local-only skip diagnostic in stateless CI
  containers without a sibling checkout (matching
  [section 20.2](../../20-enforcement.md#202-layers)).

## Stop conditions

Do not start before R1 completes (`065a`). Never pin an unmerged
feature-branch SHA into `unpolar-performance/data/meta.json`; pin only merged
`main` commits.
