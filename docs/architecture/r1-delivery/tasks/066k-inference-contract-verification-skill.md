---
id: "066k"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: ["066c"]
status: Done
completed_at: 2026-12-18
completed_commit: "eb06adb0cfdbbad82e820f756843567ceb482647"
completed_ref: "https://entire.com/gh/bajor/-/trails/79/changes/unpolar-inference/8"
---
# 066k. Pre-push contract, purity, and envelope verification skill (`verify-inference-contract`) for the inference repository

**[design choice, [ADR-0037](../../adr/0037-inference-repository.md), [ADR-0067](../../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md)]**
`github.com/bajor/unpolar-inference` owns the versioned `DecisionKit` boundary, the
Metal-free iOS runtime build, and `contract/profiles.yaml`. Adding a local
verification skill mandated in root `AGENTS.md` catches Metal leaks on iOS,
stale `contract/VERSION` bumps, `PURE-01` regressions, and R1 Hugging Face
uploads before changes leave the developer's machine. Runs right after `066c`
alongside `066d`/`066g`/`066i`, gating `066` and engine development (`HANDOFF.md`
anti-drift priority).

## Read first

- [Agent protocol](../agent-protocol.md)
- [Inline test protocol](../bdd-follow-ups.md)
- [Task 066c](066c-inference-repository.md) and
  [Task 066i](066i-inference-performance-sync-skill.md)
- [The inference repository](../../20-enforcement.md#208-the-inference-repository)
- `agents/unpolar-inference/AGENTS.md` in `unpolar-architecture`

## Deliver

1. Create `.agents/skills/verify-inference-contract/` inside
   `github.com/bajor/unpolar-inference` (following `create-verification-skill` with
   `SKILL.md` sections `Launch`, `Doctor`, `Drive`, `Evidence`, `Cleanup`,
   `Helpers`; 4-H2 `features/*.md`; and stdlib Python
   `scripts/verify_inference_contract.py` supporting `doctor`,
   `contract-version`, `ios-no-metal`, `purity`, `envelope`, `isolation`, and
   `all`, gracefully handling pre-`066a`/`069`/`070` missing targets as
   `not-yet-initialized` with exit `0`):
   - **Contract version parity (`contract-version`, `MODEL-08`):** verify any
     diff under `contract/**` or `BasalRuntime` format-2 rules compared to
     `origin/main` also bumps `contract/VERSION` (treating `pre-066a` states
     where `contract/VERSION` does not yet exist on `origin/main` as
     `not-yet-initialized` with exit `0`, so `066` is not blocked before
     `066a` creates `contract/VERSION`).
   - **iOS Metal-free guard (`ios-no-metal`, `PERF-08`):** verify iOS build
     scripts/XCFramework slices never set `GGML_METAL=ON` or link `Metal` /
     `.metallib`.
   - **Core purity (`purity`, `PURE-01`):** verify `DecisionContract` and
     `ModelAdmission` never import `llama`, `Metal`, `Foundation.Date`, clocks,
     or filesystem IO.
   - **Envelope & stamp invariants (`envelope`, `MODEL-03`, `PERF-08`):**
     verify `PreparationStamp` omits `OS build` and `app build number` (holds
     only the 5 bound fields per `ADR-0064`), and `RuntimeSettings` rejects
     `use_extra_bufts`, weight repacking, `mlock`, and multi-sequence `llama_decode`.
   - **Isolation & hygiene (`isolation`, `ADR-0052`, `ADR-0067`, `HYG-01`):**
     verify zero references to consumers (`unpolar`, `unpolar-training`), zero
     committed `.gguf` weights, zero `hf upload` / Hugging Face write steps in
     R1 scripts, and zero inline lint/type suppressions (`LINT-01`).
2. Verify root `AGENTS.md` in `github.com/bajor/unpolar-inference` mandates running
   `verify-inference-contract` before every push.

## Inline behavioral checks (`@task-066k`)

Implement directly inside `066k`'s PR using native tests (`pytest` / shell
fixtures, no external Gherkin runner):

- **B1.** Clean state matching `origin/main` (including `not-yet-initialized`
  paths before `066a`/`069`/`070`, where `contract/VERSION` does not yet exist on
  `origin/main`) returns exit `0` and `Overall: PASS
  (total_errors=0)`.
- **B2.** Seeded negative proofs on disposable fixtures: an unbumped `contract/`
  diff vs. base, `GGML_METAL=ON` in an iOS build fixture, `import Foundation`
  `Date()` in `DecisionContract`, a reference to `github.com/bajor/unpolar`, or an
  R1 Hugging Face upload command each cause `verify_inference_contract.py all`
  to exit non-zero (`FAIL`) naming file and rule.

## Architecture checks

- **A1.** Every rule listed under `## Hard Inference Guardrails (NEVER VIOLATE)` in
  `agents/unpolar-inference/AGENTS.md` maps 1:1 to a deterministic check function
  in `verify_inference_contract.py` verified by
  `verify_inference_contract.py --self-test` against positive and negative
  fixtures without mutating repo state.

## Seeded deviations

On disposable branches:

- Allow `GGML_METAL=ON` in an iOS build fixture: B2 fails.
- Skip `import Foundation` / `Date()` check on `DecisionContract`: A1 fails.

## Stop conditions

Never bypass `verify-inference-contract` with `--no-verify`, never add consumer
repository URLs or product types, and keep the checker stdlib-only.

## Acceptance

- A fresh session in `github.com/bajor/unpolar-inference` discovers
  `verify-inference-contract` and sees it required in root `AGENTS.md`.
- Positive run (`PASS`) and disposable negative proofs (`FAIL` on seeded
  contract/purity/Metal violations) pass before merge.
