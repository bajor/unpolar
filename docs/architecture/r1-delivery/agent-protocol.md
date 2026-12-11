# Agent execution protocol

**[user requirement, 2026-12-06 UTC; amended 2026-12-11 UTC by ADR-0071]**
R1 is inference-only ([ADR-0055](../adr/0055-inference-only-until-dss-2027.md)):
a `Deferred` card cannot run in R1. From R2, compliant custom model import
(`BYOM`), opt-in local collection, optional private iCloud capture sync
(`ADR-0063`) and local self-export are **Free and open source**
([ADR-0071](../adr/0071-r2-custom-model-import-and-free-local-collection-export.md));
no R2 implementation card may start until the hard pre-implementation design
blocker [BYOM-01](../r2-delivery/tasks/BYOM-01-custom-model-verification-architecture.md)
(and [COL-01](../r2-delivery/tasks/COL-01-reconcile-free-collection-and-export-boundary.md)
for collection/sync/export cards) is completed and owner-approved. All paid
closed-source Premium features (managed cloud personal training, consented
provider upload, delivered-model history and billing) move to **R3 or later**
([ADR-0058](../adr/0058-premium-collection-and-training.md), amended by
`ADR-0071`): before executing any R3+ Premium card, complete
[P2-01](../r2-delivery/tasks/P2-01-premium-collection-boundary.md), reconcile
its owner and dependencies, and select an eligible release after R2. Older
deferred steps never authorize R2/R3 capabilities inside R1.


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
  kept card that build or verify collection, redaction, imported sites, model
  import or iCloud sync. Keep `feedback-collection`, `device-sync`,
  `training-export`, training, distillation and Premium out of the app and
  its dependency closure, and add no other model asset, iCloud entitlement or
  `optional_host_permissions` in R1 (REL-01, SITE-01,
  [ADR-0063](../adr/0063-icloud-syncs-only-collected-data.md),
  [ADR-0064](../adr/0064-architecture-review-hardening.md)).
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
3. Treat page messages as hostile data. Raw and redacted sensitive text never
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
   remote-only checks separately. Simulator results never replace the physical
   evidence required by the task.

## Verification and publication

1. Inspect the actual complete diff. Every changed line must trace to this task.
   Update the feature verification runbook when its access path changes.
2. Commit each verified logical change. Fetch and rebase onto the updated base;
   rerun affected checks when validated inputs change. Do not bypass hooks or
   push a known local failure hoping CI will fix it.
3. Publish with the repository host's workflow. Reuse the group's intent trail
   and create one small branch change per implementation task. Shared GitHub
   repositories keep their own PR workflow and canonical remotes.
   For `main`, nightly, release and explicit perf/engine branches, record
   PERF-09's outcome on `floor-mobile` + `floor-mac` under section 29.8.1
   (ADR-0064 and ADR-0065; never blocking local `pre-push` or docs-only commits,
   and `P13` two-commit `verification/history/` files are retired in favor of
   CI/trail evidence).
4. Obtain independent review of the exact published revision in a fresh
   Antigravity session using Antigravity's built-in models (default
   `claude-opus-5-5-medium`, falling back to `claude-sonnet-5-5-medium` or
   another available Antigravity model from `agy models` if Antigravity Claude
   quota is exhausted). Never invoke external `claude` (`claude -p`) or `codex`
   CLIs. Use native Entire findings, not comments. Resolve findings only after a
   verified fix is pushed. A rate limit or inaccessible tool is not a review
   pass; do not change spending or external providers to bypass it. Record the
   blocker and request the permitted review.
5. Merge only when authorized, through installed-help-confirmed host operations
   and its required gates. No force, merge commit or squash workaround.

### Independent fresh-session review checklist

Run independent code review in a fresh Antigravity session with no
implementation context — either via the local `ConversationService/CreateConversation`
API (`"model": "claude-opus-5-5-medium"`, waiting for `RUN_STATE_IDLE` and
reading the transcript) when running inside Antigravity, or via
`agy --model claude-opus-5-5-medium -p "..."` outside an active Antigravity
language server (never external `claude -p` or `codex`) — using this standard
audit prompt checklist against the published branch and exact pushed commit SHA:

1. **Card parity:** Verify the diff 1:1 against `<ID>.md` (`Deliver`,
   `Stop conditions`, and `Acceptance`); reject unrequested refactors or missing
   deliverables.
2. **Behavioral spec parity:** Verify every `B*`/`A*` scenario in
   `<ID>-bdd-*.md` (or inline in `<ID>.md` for newer cards without a separate
   `-bdd` file) is covered by native tests (`@Test`, `Vitest`, `XCUITest`)
   and every `Seeded deviations` case is verified to fail as specified.
3. **Hard R1 Guardrails and `AGENTS.md`:** Confirm zero R2 scope leaks
   (collection, training, sync, imported sites, `optional_host_permissions`),
   zero local `features/content-filtering/sites/` plugin code in
   `github.com/bajor/unpolar`, zero `LINT-01` inline suppressions, no unapproved
   protected-path changes, and
   no raw user text or machine-local paths in logs, fixtures, or commits.
4. **Exact-HEAD verification skills:** Confirm all applicable verification
   skills and local gates ran on the final pushed commit SHA and match recorded
   evidence.
5. **Findings channel:** Publish every defect via `entire trail finding` (not
   plain comments) on `github.com/bajor/*` trails, or standard PR review on GitHub;
   require zero unresolved findings before merge.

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
