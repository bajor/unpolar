# Agent execution protocol

**[user requirement, 2026-12-06 UTC; amended 2026-12-11 UTC by ADR-0071 and
2026-12-21 UTC by ADR-0081]**
R1 is inference-only ([ADR-0055](../adr/0055-inference-only-until-dss-2027.md)):
a `Deferred` card cannot run in R1. From R2, compliant custom model import
(`BYOM`) is free and open source
([ADR-0071](../adr/0071-r2-custom-model-import-and-free-local-collection-export.md));
no R2 implementation card may start until the hard pre-implementation design
blocker [BYOM-01](../r2-delivery/tasks/BYOM-01-custom-model-verification-architecture.md)
is completed and owner-approved. R4 is the project's open model tuning; its
cards run only in an eligible release after R2. No release has Premium, data
collection, iCloud sync, export or personal training, and their cards are
`Withdrawn` ([ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)). Older deferred steps never authorize R2/R3/R4
capabilities inside R1.


**[design choice]** Apply this protocol to one task at a time. It describes how
to deliver the backlog; it does not define new product requirements or override
the repository's AGENTS.md. The [index](README.md) owns task order and grouping.

## Authority and scope

- Read [product intent](../02-product-business-architecture.md#20-product-intent-and-user-control),
  the [release matrix](../25-roadmap.md#254-releases-after-bootstrap) and the
  task's source sections. Link to their rules; do not redefine REQ IDs.
- Implement only R1 functionality. Since
  [ADR-0055](../adr/0055-inference-only-until-dss-2027.md) (2026-12-06) and
  [ADR-0062](../adr/0062-r1-bundles-x-and-instagram.md) (2026-12-08), R1 is
  inference only: the agreement, the X and Instagram site controls, inference,
  dimming and reveal, user filters with "Try it" on typed text, and the
  scheduled prebuilt defaults as its only model assets. Do not run a card
  whose status is `Deferred` or `Withdrawn`, and leave out the steps of a
  kept card that build or verify imported sites or model import. Keep
  `feedback-collection`, `device-sync`, `training-export`, training,
  distillation, CloudKit and StoreKit out of the app and its dependency
  closure in every release, and add no other model asset or
  `optional_host_permissions` in R1 (REL-01, SITE-01,
  [ADR-0064](../adr/0064-architecture-review-hardening.md),
  [ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).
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
   `github.com/bajor/unpolar-sites` or R2 `066b`), and authorize P01 import.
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
7. For Apple and Safari tasks, follow the mandatory 3-stage verification
   sequence: (1) run fast host checks (SwiftPM, Vitest, Python), then (2) run
   simulator `xcodebuild` build and unit/layout checks, then (3) run physical
   verification on `iPad Air M3` (connected via USB cable or over the local
   network with auto-lock disabled; keep Mac and iPad on the same LAN without
   AP isolation for wireless runs) and `floor-mac`. Do not spend physical
   device cycles before stages 1 and 2 pass. Record unavailable and documented
   remote-only checks separately. When `iPad Air M3` is not available,
   run the task's functional device checks on the Mac's iOS Simulator
   (`iPad Air 11-inch (M3)`, `iPhone Air`) and record them as `simulated`;
   the checks listed in point 2 of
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
   in a fresh `claude --model opus --effort medium --strict-mcp-config -p`
   session with no implementation context (`--strict-mcp-config` without
   `--mcp-config` skips external MCP servers to cut per-turn token usage while
   keeping built-in file, grep, and git tools; no `--resume` or `--continue`;
   never `agy -p` or `codex`), invoked through the health-checked runner
   `.agents/skills/implement-next-r1-ticket/scripts/run_claude_review.py`
   (after `make check-fast` is green on a clean committed tree) so Stop-hook
   loops (`stop_hook_loop` when a failing `make check-fast` blocks read-only
   exit), Stop-hook hangs (`stop_hook_hang`), rate/session limits
   (`rate_limited`), auth failures (`auth_error`), empty output, and wall-clock
   timeouts abort cleanly with process-group cleanup instead of hanging. No
   review runs after a push. If CI fails after a push, find the root cause, fix
   it locally, review the fix with
   `claude --model opus --effort medium --strict-mcp-config -p` via
   `run_claude_review.py`, and only then push it. Fix verified findings before
   pushing and re-review the fix with
   `claude --model opus --effort medium --strict-mcp-config -p` via
   `run_claude_review.py`. Findings on a trail from other reviewers use
   `entire trail finding`, not comments. A rate limit, auth failure,
   Stop-hook loop, timeout, or inaccessible `claude` reviewer is not a review
   pass; do not change spending or external providers to bypass it. For
   `stop_hook_loop` / `dirty_worktree`, fix local `make check-fast` and commit
   first before re-running; for `rate_limited` / `auth_error` / inaccessible
   `claude`, record the blocker and do not push.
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

(The runner invokes `claude --model opus --effort medium --strict-mcp-config -p`
with active watchdog checks for `stop_hook_loop`, `stop_hook_hang`,
`rate_limited`, `auth_error`, `timeout`, and `empty_output`.)

Apply each candidate that keeps behavior and readability, rerun the affected
checks and verification skills, commit, and then run the independent review on
that final commit.

### Independent fresh-session review checklist

Run independent code review before every push, in a fresh
`claude --model opus --effort medium --strict-mcp-config -p` session via
`run_claude_review.py` with no implementation context (`--strict-mcp-config`
without `--mcp-config` avoids loading external MCP servers during local
read-only review; no `--resume`/`--continue`; never `agy -p` or `codex`;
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
3. **Hard R1 Guardrails and `AGENTS.md`:** Confirm zero R2 scope leaks
   (imported sites, model import, `optional_host_permissions`) and zero scope
   no release has (collection, training, sync, export, Premium),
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
`docs/r1-delivery/README.md`, and `state: stopped` in
`docs/r1-delivery/HANDOFF.md`). Any subsequent session seeing `STOP` must exit
immediately without selecting or modifying any ticket until the owner clears it.
