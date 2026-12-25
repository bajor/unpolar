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

1. **Create and qualify `.agents/skills/verify-engine-arch-sync/`** in
   `github.com/bajor/unpolar-inference` using `create-verification-skill` from
   the draft skill, together with a deterministic verification script
   (`scripts/verify_engine_arch_sync.py`) that checks:
   - whether any engine architecture source path (`docs/r2-engine-architecture.md`,
     `docs/r2-model-requirements.md`, `docs/diagrams/**`, `Cargo.toml`,
     `crates/*/Cargo.toml`, `engine-build-config.yaml`, `contract/hardware-tcb.yaml`)
     changed since the `source_commits.unpolar-inference` SHA pinned in
     `../unpolar-performance/data/meta.json`;
   - that every page and conceptual SVG diagram mapped to changed sources in
     `../unpolar-performance/data/sync-manifest.json` (including
     `src/silnik-r2.html`, `src/bezpieczenstwo-r2.html`, and `src/diagrams/*.svg`)
     matches the current crate topology, R1-vs-R2 comparison rows, Static Arena
     / TCB thresholds, Rust type-level design invariants, and verification stack
     recorded in `unpolar-inference` (synced via `sync-engine-architecture` ->
     `bro-visual-review` with `bro-model`);
   - that `make -C ../unpolar-performance check` passes (including `build.py --check`
     and `check_site.py`);
   - resolves the sibling `unpolar-performance` checkout via
     `UNPOLAR_PERFORMANCE_REPO` env override (matching all sibling
     `verify-performance-sync` scripts and falling back to `git rev-parse
     --git-common-dir` sibling `../unpolar-performance` so git worktrees never
     fail path lookup);
   - supports `--branch-safe` on unmerged feature branches (avoiding pinning
     unmerged feature-branch SHAs into `unpolar-performance/data/meta.json`)
     and defines the non-deadlocking two-repo `main` push order: merge locally
     to `unpolar-inference` `main` -> update & push `unpolar-performance` `main`
     with the merged `unpolar-inference` SHA -> push `unpolar-inference` `main`
     with strict pin check (`ADR-0085`).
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
- The `pre-push` hook executes the skill (`ARCH-SYNC-01`).

## Stop conditions

Do not start before R1 completes (`065a`). Never pin an unmerged
feature-branch SHA into `unpolar-performance/data/meta.json`; pin only merged
`main` commits.
