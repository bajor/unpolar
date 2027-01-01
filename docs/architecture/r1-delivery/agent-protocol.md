# Agent execution protocol

**[user requirement, 2026-12-06 UTC; amended 2026-12-11 UTC by ADR-0071,
2026-12-21 UTC by ADR-0081, 2026-12-24 UTC by ADR-0084 / ADR-0085, and
2026-12-26 UTC by ADR-0087 / ADR-0088]**
R1 is inference-only ([ADR-0055](../adr/0055-inference-only.md)):
a `Deferred` card cannot run in R1. **R2** is engine-first before the mid-2027 milestone, unblocked from `BYOM-01` (starting after R1's `065a` full-device
baseline freeze,
[ADR-0084](../adr/0084-r2-engine-first-type-design-and-hardening.md)). From
**R5**, compliant custom model import (`BYOM`) is free and open source
([ADR-0071](../adr/0071-r2-custom-model-import-and-free-local-collection-export.md)),
paired with Core ML `ANE-01` (imported site documents shipped in R1 per
[ADR-0098](../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)); no **R5**
implementation card may start until the hard R5 pre-implementation design
blocker [BYOM-01](../r2-delivery/tasks/BYOM-01-custom-model-verification-architecture.md)
is completed and owner-approved. **R6** is the project's open model tuning
(plus full `windows-cuda`/`linux-cuda` engine builds `ENG-R6-01`); its cards
run only in R6 after R5. **R7** ([ADR-0087](../adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md))
adds opt-in (`OFF` by default) local-only user pair collection, local
self-export, strictly local off-app AI pair-to-question labeling (`ATTR-01`),
and strictly local off-app personal fine-tuning guarded by local generalization
& teacher verification (`MEAS-04`, zero external LLM APIs and zero pipeline uploads;
gated by `R7-01`). **R8 (sketch)** ([ADR-0088](../adr/0088-r6-optional-paid-one-time-automated-personalized-training.md))
adds an optional one-time paid (never subscription) automation of the exact
same R7 personalized training workflow (gated by `R8-01`). No release has
subscriptions, background developer collection, CloudKit/iCloud sync, or
in-app training, and legacy `COL-01`..`COL-03` / `P2-01` remain `Withdrawn`
([ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).
Older deferred steps never authorize R2–R8 capabilities inside R1.

**Release parameterization (`--release R1|R2|OPT`):** This protocol governs R1
(`docs/r1-delivery/{README,HANDOFF,tasks}`), R2 (`docs/r2-delivery/{README,HANDOFF,tasks}`
plus `O12`/`O14`/`O15` under [`r2-delivery-contract.yaml`](../specs/r2-delivery-contract.yaml)),
and standalone pre-cutover optimization experiments (`--release OPT`, `O01..O11,
O13` under `docs/optimization-delivery/`). When executing an **R2** card, apply
the R2 guardrails (`MOD-01`, `BUILD-01`, `TOK-02`, `FORM-01`, `FORM-02`,
`TCB-01`, `PERF-13`, `DEAD-01`, `ARCH-SYNC-01`, `CFG-01`, mandatory
`floor-mobile` + `floor-mac` in blocking `PERF-09`, and `docs/r2-handoff-*` /
`docs/r2-stop-*` branches) while preserving R1 imported site documents and still keeping R5 BYOM, R6
training, R7 collection, and R8 paid automation strictly out of R2.


**[design choice]** Apply this protocol to one task at a time. It describes how
to deliver the backlog; it does not define new product requirements or override
the repository's AGENTS.md. The [index](README.md) owns task order and grouping.

## Authority and scope

- Read [product intent](../02-product-business-architecture.md#20-product-intent-and-user-control),
  the [release matrix](../25-roadmap.md#254-releases-after-bootstrap) and the
  task's source sections. Link to their rules; do not redefine REQ IDs.
- Implement only R1 functionality. Since
  [ADR-0055](../adr/0055-inference-only.md) (2026-12-06) and
  [ADR-0062](../adr/0062-r1-bundles-x-and-instagram.md) (2026-12-08), R1 is
  inference only plus primitive imported site documents (`ADR-0098`): the
  agreement, uniform removable X and Instagram defaults with Restore defaults,
  user-pasted declarative site documents with `(i)` AI authoring instructions
  (`SITE-02`, `URL-01`), inference, dimming and reveal, user filters with "Try
  it" on typed text, and the scheduled prebuilt defaults as its only model
  assets. Do not run a card whose status is `Deferred` or `Withdrawn`, and
  leave out the steps of a kept card that build or verify custom model import.
  Keep `feedback-collection`, `device-sync`, `training-export`, training,
  distillation, and CloudKit out of the app and its dependency closure in
  every release, keep `local-collection` out of R1–R6 and `StoreKit` / billing
  / `paid-training` out of R1–R7, and add no other model asset or invalid
  `optional_host_permissions` entry (R1 requires exact `"optional_host_permissions":
  ["https://*/*"]` per [ADR-0098](../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md))
  in R1 (REL-01, SITE-01, SITE-02,
  [ADR-0064](../adr/0064-architecture-review-hardening.md),
  [ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
  [ADR-0087](../adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md),
  [ADR-0088](../adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)).
- Use [feature ownership and allowed dependencies](../05-monorepo.md#56-allowed-dependencies).
  Keep decisions in their authoritative feature; use composition for wiring.
- Prefer native platform capabilities, existing code and maintained dependencies.
  Do not build generic event sourcing, a scraping framework, a mutation runner,
  a trusted evidence service or anticipated R2 adapters.
- Gaps in mandatory rules need a gate in the
  [catalog](../20-enforcement.md#203-gate-catalog) before implementation relies
  on them. Proposed task checks are not executed evidence.
- Behavioral acceptance scenarios (`BDD-01`, [follow-up protocol](bdd-follow-ups.md))
  are written as native Swift Testing (`@Test`), Vitest and XCUITest tests
  inside each implementation PR rather than blocking on a separate Swift 6
  Gherkin `.feature` runner ([ADR-0064](../adr/0064-architecture-review-hardening.md)).

## Start a task

1. Verify the target repository, current source, `git status --short --branch`
   and remotes. Preserve existing work. Task metadata names the eventual target,
   not a claim that the product repository exists.
2. Run `entire agent-help` and `entire status --json`. Retrieve scoped intent and
   use Entire Graph before structural source hunting. Read current source after
   graph results; historical findings do not establish current behavior.
3. Resolve `depends_on` through the index. Require accepted, merged prerequisite
   revisions and their evidence; record their full commit IDs in the handoff.
   Verify existing repository/remotes first (`github.com/bajor/unpolar` and
   `github.com/bajor/unpolar-inference` already exist per `HANDOFF.md`); authorize
   repository creation only if a target repo is missing (`036a` for
   `github.com/bajor/unpolar-sites`, late-R1 `071c` for
   `github.com/bajor/unpolar-post-training`, or R6 `066b` which extends it),
   and authorize P01 import.
4. Read nested instructions and inspect CI and maintained check entry points.
   Run the applicable baseline. Before `make` exists, use the task's direct
   documented checks; creating a target belongs to its infrastructure task.
5. State the approach, trade-offs and exact exclusions. Split work that cannot
   be understood completely in 15 minutes before coding, updating task links.
6. Apply [R1 performance scope and baseline selection](../29-device-performance.md#2981-r1-pre-publication-regression-check)
   before editing. Once task P09 qualifies the root `perf-check` skill,
   use it; before then the same authoritative procedure and native commands apply.

## Bootstrap without false passes

Task 001 settles this sequence in the authoritative architecture
([r1-delivery-contract.md](r1-delivery-contract.md#bootstrap-gate-introduction),
[r1-delivery-contract.yaml](../specs/r1-delivery-contract.yaml)). Introduce
checks against real fixture or module behavior before a consuming feature merges.
The live registry claims only delivered portions. A bootstrap build may validate
the implemented foundation, but may not claim a complete R1 release pass.

An applicable empty selector, unsupported source form, exhausted generator or
missing required device result fails. Future model/training cases are not run
or called passing in R1. The final release gate requires the complete R1 scope,
not just the subset currently present in the registry. Do not use an environment
override, optional gate or fake success command to escape this distinction.

Task P01 establishes the real foundation pipeline, required host check and
POL-01/PKG-01 maintainer block before the first product merge. Later foundation
tasks extend those same mechanisms. Architecture Group A tasks 001 to 005 and
026c run directly in `github.com/bajor/unpolar-architecture` starting on Day 1 under
`verify-unpolar-architecture` and `verify-performance-sync`
([ADR-0067](../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md)),
and task 008 synchronizes `architecture.lock.json` into `github.com/bajor/unpolar`.

## Implementation and checks

1. Use the smallest correct change. Preserve one owner for each rule and store;
   do not add an abstraction until the current use requires it.
2. Keep domain decisions pure and inputs immutable. Pass clock values, IDs and
   random draws explicitly. Keep source free of inline lint/type suppressions
   (`LINT-01`, superseding `CMT-01` per ADR-0064); normal docstrings, `ponytail`
   markers and concise FFI/safety notes are allowed, and non-obvious design
   decisions belong in Markdown and tests.
3. Treat page messages as hostile data. Raw sensitive text never
   enters logs, exceptions, screenshots, CI uploads or Entire transcripts. Use
   synthetic fixtures and privacy-safe errors.
4. Add the smallest meaningful behavioral coverage at the failure's boundary.
   Use property tests for state transitions, integration tests for transactions
   and process boundaries, and smoke tests for actual user journeys. Follow the
   selected test-unit-review skill for new tests; avoid repeated assertions.
5. Seed a representative failure for a new gate. Record why the original case
   fails, why the corrected case passes, and which exact inputs were checked.
6. Run the maintained relevant local CI gate, not just a smoke test. Once present,
   this includes `make check-fast`, `make check`, and the task's native, fixture
   or performance commands. Every native command uses an explicit destination.
7. **Mac-free Rust, Rex Linux offload, and Mac disk preflight (`ADR-0100`):**
   Never install or run a local Rust toolchain (`rustc`, `cargo`, `rustup`,
   `rust-analyzer`) on `floor-mac`. Offload all Rust workloads and all
   Linux-testable checks (Python, Node/TypeScript/pnpm/Vitest/ESLint,
   architecture/contract checks, static site builds, `check-fast-portable`) to
   `linux-opt-host` via Rex (`$UNPOLAR_LINUX_HOST`, `tools/rex-offload`, and
   auto-offloading `Makefile` targets) so `floor-mac` stays dedicated to
   Apple-native builds, Safari, Metal, Simulator, and physical `floor-mobile`
   runs. Before executing Apple-native builds/tests on `floor-mac`, run
   `tools/rex-offload --mac-preflight` to enforce zero local Rust and
   auto-prune stale `> 12h` artifacts/caches whenever disk space is low
   (`< 15 GiB`, hard fail `< 5 GiB`).
8. For Apple and Safari tasks, follow the mandatory 3-stage verification
   sequence: (1) run fast host checks (SwiftPM, Vitest, Python), then (2) run
   simulator `xcodebuild` build and unit/layout checks, then (3) run physical
   verification on **one** `floor-mobile` device — **`iPhone Air` (`iPhone18,4`)
   first, falling back to `iPad Air M3` (`iPad15,3`)** if `iPhone Air` is
   unavailable ([ADR-0099](../adr/0099-mobile-floor-preference-iphone-air-then-ipad-air-m3.md);
   connected via USB cable or over the local network with auto-lock disabled;
   keep Mac and mobile device on the same LAN without AP isolation for wireless
   runs) — and `floor-mac`. Do not spend physical device cycles before stages 1
   and 2 pass. Record unavailable and documented remote-only checks separately.
   When neither physical `iPhone Air` nor physical `iPad Air M3` is available,
   run the task's functional device checks on the Mac's iOS Simulator
   (`iPhone Air`, or `iPad Air 11-inch (M3)` for iPad-specific layout checks)
   and record them as `simulated`; the checks listed in point 2 of
   [ADR-0078](../adr/0078-simulator-fallback-for-functional-device-checks.md)
   never fall back.

## Verification and publication

1. Inspect the actual complete diff. Every changed line must trace to this task.
   Update the feature verification runbook when its access path changes.
2. Commit each verified logical change. Fetch and rebase onto the updated base;
   rerun affected checks when validated inputs change. Do not bypass hooks or
   push a known local failure hoping CI will fix it.
3. Publish with the repository host's workflow. Run `git push -u origin <branch>`
   with local Git hooks enabled (never `--no-verify`) before running
   `entire trail create`, so `.githooks/pre-push` (including local-only
   `make check-e2e` once `041b` lands per
   [ADR-0079](../adr/0079-local-pre-push-app-e2e-tests-with-npx-e2e.md)) always
   runs even if `entire trail create` bypasses Git hooks. Reuse the group's
   intent trail and create one small branch change per implementation task.
   Shared GitHub repositories keep their own PR workflow and canonical remotes.
   For `main`, nightly, release and explicit perf/engine branches, record
   PERF-09's outcome on `floor-mobile` + `floor-mac` under section 29.8.1
   (ADR-0064 and ADR-0065; never blocking local `pre-push` or docs-only commits,
   and `P13` two-commit `verification/history/` files are retired in favor of
   CI/trail evidence).
4. Obtain independent review of the final local commit **before every push**,
   in a fresh read-only session with no implementation context (no `--resume`
   or `--continue`), invoked through the health-checked runner
   `.agents/skills/implement-next-r1-ticket/scripts/run_claude_review.py`
   (after `make check-fast` is green on a clean committed tree) using the
   automatic fallback priority:
   1. **Primary (`codex`):** `codex review -c 'sandbox_mode="read-only"' -c 'model_reasoning_effort="medium"'` (host flagship Codex model from `~/.codex/config.toml`).
   2. **Fallback 1 (`claude`):** `claude --model opus --effort medium --strict-mcp-config -p` (when `codex` is missing, unauthenticated, interrupted, rate/usage-limited, or fails; `--strict-mcp-config` without `--mcp-config` skips external MCP servers while keeping built-in file, grep, and git tools).
   3. **Fallback 2 (`agy`):** `agy --model claude-opus-5-5-medium --mode plan -p` (retrying once with `gemini-4-neon-medium` on upstream rate limit when both `codex` and `claude` are unavailable or rate-limited).
   The watchdog monitors for `stop_hook_loop` (a failing local `make check-fast`
   blocking read-only exit — aborts immediately without falling back),
   `stop_hook_hang`, `rate_limited`, `auth_error`, `interrupted`, `empty_output`,
   and wall-clock `timeout`, terminating the process group cleanly on abort and
   recording every attempt and the winning backend in the health report. No
   review runs after a push. If CI fails after a push, find the root cause, fix
   it locally, review the fix via `run_claude_review.py`, and only then push
   it. Fix verified findings before pushing and re-review the fix via
   `run_claude_review.py`. Findings on a trail from other reviewers use
   `entire trail finding`, not comments. A rate limit, auth failure,
   Stop-hook loop, timeout, or inaccessible reviewer is not a review pass; do
   not change spending or external providers to bypass it. For
   `stop_hook_loop` / `dirty_worktree`, fix local `make check-fast` and commit
   first before re-running; only when **all three** backends (`codex`,
   `claude`, and `agy`) fail or are rate-limited, record the blocker and do not
   push.
5. Merge only when authorized, through installed-help-confirmed host operations
   and its required gates. No force, merge commit or squash workaround.

### Pre-push simplification review

Once before each push, ahead of the independent review of step 4 (and only
after `make check-fast` passes on a clean committed tree so the project `Stop`
hook cannot loop a read-only session), run this fresh session via
`run_claude_review.py` against the target repository root to review the branch
diff with the
[`simplify-hashimoto`](https://github.com/bajor/agents/blob/main/skills/simplify-hashimoto/SKILL.md)
skill (install it into your harness from that link if it is missing):

```text
python3 ../unpolar-architecture/.agents/skills/implement-next-r1-ticket/\
scripts/run_claude_review.py --cwd . --prompt "Use the simplify-hashimoto
skill on git diff origin/main...HEAD: list each candidate with file, line
and lines saved, and edit no files."
```

(The runner executes the automatic fallback chain `codex review` ->
`claude --model opus --effort medium --strict-mcp-config -p` ->
`agy --model claude-opus-5-5-medium --mode plan -p` with active watchdog checks
for `stop_hook_loop`, `stop_hook_hang`, `rate_limited`, `auth_error`,
`interrupted`, `timeout`, and `empty_output`.)

Apply each candidate that keeps behavior and readability, rerun the affected
checks and verification skills, commit, and then run the independent review on
that final commit.

### Independent fresh-session review checklist

Run independent code review before every push, in a fresh read-only session via
`run_claude_review.py` with no implementation context (no `--resume`/`--continue`;
default fallback order `codex review` -> `claude --model opus --effort medium --strict-mcp-config -p` -> `agy --model claude-opus-5-5-medium --mode plan -p`;
always run after `make check-fast` is green on a clean commit), using this
standard audit prompt checklist against the local branch and the exact final
local commit SHA:

1. **Card parity:** Verify the diff 1:1 against `<ID>.md` (`Deliver`,
   `Stop conditions`, and `Acceptance`); reject unrequested refactors or missing
   deliverables.
2. **Behavioral spec parity:** Verify every `B*`/`A*` scenario in
   `<ID>-bdd-*.md` (or inline in `<ID>.md` for newer cards without a separate
   `-bdd` file) is covered by native tests (`@Test`, `Vitest`, `XCUITest`)
   and every `Seeded deviations` case is verified to fail as specified.
3. **Hard Release Guardrails and `AGENTS.md`:** Confirm zero future-release
   scope leaks (in R1: no R2–R8 features, `local-collection`, `paid-training`,
   or billing/StoreKit, while preserving exact `"optional_host_permissions":
   ["https://*/*"]` per `ADR-0098`; in R2: no R5 BYOM, no R6 training, no R7
   collection, no R8 paid automation, and `MOD-01` crate DAG isolation intact)
   and zero scope no
   release has (subscriptions, background developer collection, CloudKit/iCloud
   sync, in-app training),
   zero local `features/content-filtering/sites/` plugin code in
   `github.com/bajor/unpolar`, zero `LINT-01` inline suppressions, no unapproved
   protected-path changes, and
   no raw user text or machine-local paths in logs, fixtures, or commits.
4. **Exact-HEAD verification skills:** Confirm all applicable verification
   skills and local gates ran on the final local commit SHA and match recorded
   evidence.
5. **Findings channel:** Report every defect to the implementer in the review
   result and fix it before pushing; require zero unresolved findings before
   the push. Findings that other reviewers post on a trail use
   `entire trail finding` (not plain comments) and must be resolved before merge.

## Handoff evidence

Attach to the task's PR or trail change:

- Task ID, scope, owner/module, applicable REQ portions and gate IDs.
- Prerequisite revisions, current full source SHA, change URL and exact-head CI URL.
  For architecture-only work without CI, state that fact instead of inventing a URL.
- Executed commands, tool versions, destinations, results and unavailable checks.
- Focused failure reproduction or seeded violation and privacy-safe evidence links.
- Measurement/payload digests when applicable, review findings and their status.
- PERF-09 scope outcome, baseline/candidate comparisons and indirect-risk evidence
  under section 29.8.1; a pre-app/docs-only exclusion includes its actual reason.
- Changelog entry IDs with their linked native behavioral tests (tasks P07,
  P08) and GitHub Actions/trail evidence URLs.
- Remaining blockers, required owner actions and the next permitted task.

Keep machine paths, signing identities, credentials and device identifiers outside
shared task records. Completion means the task's acceptance is demonstrated and
its required review/merge is recorded, not merely that a branch was pushed.

## Stop rather than guess

Stop the affected work for contradictory requirements, missing approval, unavailable
required hardware/tooling, unsupported Safari behavior, storage-safety uncertainty
or an unmeasured applicable budget. State the evidence, concrete risk and smallest
effective control: a source decision, qualified existing tool, focused integration
or maintained check. Do not silently add a new system, drop a requirement, wipe
data, change permissions or expand scope. A block is a valid handoff outcome.

When a ticket hits an unresolvable wall or serious failure that prevents clean
completion, abort it immediately without finishing or merging partial work and
record a hard `STOP` (`status: STOP` on the card, `**[STOP]**` in
`docs/r1-delivery/README.md` for R1, `docs/r2-delivery/README.md` for R2, or
`docs/optimization-delivery/README.md` for OPT, and `state: stopped` in the
active release's `HANDOFF.md`). Any subsequent session seeing `STOP` must exit
immediately without selecting or modifying any ticket until the owner clears it.
