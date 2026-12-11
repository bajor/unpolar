---
id: "P03e"
trail: P
repository: github.com/bajor/unpolar
depends_on: ["P03a"]
status: Done
completed_at: 2026-12-11
completed_commit: "f47fa3003b76b11ebe54839669c6957af0f56732"
completed_ref: "https://entire.com/gh/bajor/-/trails/30/changes/unpolar/6"
---
# P03e. Pre-push R1 boundary and anti-drift verification skill (`verify-r1-boundaries`) for the product repository

**[design choice, [ADR-0067](../../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md)]**
Agents drifting from R1 scope, modifying read-only `docs/architecture/` directly,
or introducing forbidden R2/Premium APIs should be caught locally before push by
a dedicated verification skill wired into root `AGENTS.md`, matching
[P03d](P03d-product-performance-sync-skill.md), wired into hooks by `P14` and gating `007`/`008` downstream
product code (`HANDOFF.md` anti-drift priority).

## Read first

- [Agent protocol](../agent-protocol.md)
- [Inline test protocol](../bdd-follow-ups.md)
- [Task P03a](P03a-verification-skill-immutability.md) and
  [Task P03d](P03d-product-performance-sync-skill.md)
- [Application-specific skills](../../21-skills.md#215-application-specific-skills-monorepo-only)
- [R1-Essential gates](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Create `.agents/skills/verify-r1-boundaries/` inside `github.com/bajor/unpolar`
   (following `create-verification-skill` with `SKILL.md` sections `Launch`,
   `Doctor`, `Drive`, `Evidence`, `Cleanup`, `Helpers`; 4-H2 `features/*.md`;
   and a stdlib Python script `scripts/verify_r1_boundaries.py` with subcommands
   `doctor`, `r1-scope`, `arch-lock`, `guards`, and `all`, gracefully
   reporting `not-yet-initialized` with exit `0` only for paths not yet
   created before tasks `008`/`018` (`modules.yaml` R1 scope / `.appex`; note
   `architecture.lock.json` and `docs/architecture/` already exist from `P01`)):
   - **R1-scope leak guard (`r1-scope`):** fail before push on any tracked
     first-party code, entitlement, or manifest containing forbidden R2/Premium
     constructs in R1 (`CloudKit`, `CKContainer`, `StoreKit`, `NLTagger` in app
     code, `optional_host_permissions`, `<all_urls>`, `MetricKit` in `.appex`,
     `App-Prefs:` private URLs, or `SQLITE_OPEN_WAL` in `.appex`), on any
     forbidden local `features/content-filtering/sites/` plugin directory or
     manifest, or on any `entire://` `@unpolar/sites` pin (`ADR-0068`).
   - **Read-only architecture lock check (`arch-lock`):** verify `docs/architecture/`
     matches `architecture.lock.json` cleanly via `tools/repo sync-architecture --check`
     (created in `P01`), failing on any direct hand edit inside
     `docs/architecture/` ([ADR-0067](../../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md)).
   - **Core invariant guards (`guards`):** check `FILTER-01` (no probability
     vs. threshold comparison outside `FilterGate.covers`), `DEV-01` (no device
     model/chip/RAM inspection outside `perf/`), and `LINT-01` (zero inline
     suppressions: `swiftlint:disable`, `eslint-disable`, `# noqa`, `# type: ignore`).
2. Register `.agents/skills/verify-r1-boundaries/SKILL.md` in the protected
   `verification_skills` registry (`SKL-02`, protected by `POL-01` from `P03a`)
   and list `.agents/skills/verify-r1-boundaries` under `local_skills` in `skills.lock.json`.
3. Verify root `AGENTS.md` in `github.com/bajor/unpolar` (`## Before you say you are
   done`) mandates running `verify-r1-boundaries` before every push.

## Inline behavioral checks (`@task-P03e`)

Implement directly inside `P03e`'s PR using native tests (`pytest` / shell
fixtures, no external Gherkin runner):

- **B1.** Clean R1 working tree (including `not-yet-initialized` before
  `008`/`018` add `modules.yaml` R1 scope or `.appex`, while `arch-lock`
  already passes against `P01`'s `architecture.lock.json`) returns exit `0` and
  `Overall: PASS (total_errors=0)`.
- **B2.** Seeded negative proofs on disposable fixture copies: adding
  `import CloudKit`, `optional_host_permissions`, a forbidden local
  `features/content-filtering/sites/` plugin manifest, an `entire://`
  `@unpolar/sites` pin, `MetricKit` in an `.appex` fixture, a direct edit inside
  `docs/architecture/`, or `# type: ignore` each make `verify_r1_boundaries.py
  all` exit non-zero (`FAIL`) naming the violating file and rule.
- **A1.** `.agents/skills/verify-r1-boundaries/SKILL.md` is registered in
  `verification_skills` (`SKL-02` / `POL-01`) and documented in root
  `AGENTS.md`.

## Seeded deviations

On disposable branches:

- Remove `CloudKit` from the `r1-scope` check list: B2 fails.
- Unregister `verify-r1-boundaries` from `verification_skills`: A1 fails.

## Stop conditions

Never bypass a `verify-r1-boundaries` failure with `--no-verify` or move R2
capabilities into R1 targets to make checks pass. Keep the checker stdlib-only.

## Acceptance

- A fresh session in `github.com/bajor/unpolar` discovers `verify-r1-boundaries` and
  sees it listed in root `AGENTS.md`.
- Positive run (`PASS`) and disposable negative proofs (`FAIL` on seeded R2/drift
  violations) pass before merge.
