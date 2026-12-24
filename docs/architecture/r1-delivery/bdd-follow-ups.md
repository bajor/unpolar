# BDD follow-up cards

**Amended on 2026-12-09 and 2026-12-10 by [ADR-0064](../adr/0064-architecture-review-hardening.md):**
because no maintained Gherkin `.feature` runner is qualified for Swift 6
strict concurrency and sequential follow-up PRs double merge friction, 90
earlier R1 implementation cards carry a merged inline behavioral specification
file (`<ID>-bdd`, `status: Merged`, `merged_into: "<ID>"`), while newer R1 cards
without a separate `-bdd` file define their `B*`/`A*` scenarios and
`Seeded deviations` directly inside the card itself. Its `B*` and `A*`
scenarios are implemented directly as native **Swift Testing (`@Test`), Vitest
and XCUITest** behavioral tests inside each implementation PR (tagged with
`@task-<ID>`, changelog entry IDs from P07, and `REQ-*` in test names/traits)
— never as a separate blocking Gherkin `.feature` PR. No external Gherkin runner
is required in R1. The scenario definitions inside the `-bdd` files remain the
behavioral test specifications to implement with each card.

## Order and execution

- Implementation cards depend directly on prerequisite implementation cards
  (`depends_on: ["<prev>"]`), never on `<prev>-bdd`.
- Each implementation PR implements the `B*` and `A*` scenarios listed in its
  paired `<ID>-bdd` file using native Swift Testing (`@Test`), Vitest or
  XCUITest, tagged with `@task-<ID>`, changelog entry IDs (from P07) and active
  `REQ-*` IDs in test names/traits (`BDD-01`, `TRACE-01`, `TINV-01`).
- `LINT-01` (suppression bans) applies instead of the retired `CMT-01` rule.
- `@device` tests run on the **two** required physical floor devices
  (`floor-mobile` — iPad or iPhone — plus `floor-mac`,
  [ADR-0065](../adr/0065-single-mobile-floor-device.md)), never requiring three
  devices simultaneously.
- No separate `verification/history/` commit is required (`P13` withdrawn by
  ADR-0064); CI build URLs and test runs serve as trail evidence.

## Tags

Each inline behavioral test (`@Test`, Vitest `it`, `pytest` test, or XCUITest
method) carries:

- `@task-<source ID>`, for example `@task-073`. BDD-01 fails a `@task-` tag
  that names no active card.
- From task P07 on, the entry IDs of the source task's changelog entries, so
  that P08's link rule ties the test to the behavior it verifies. A repository
  without changelogs has no entry IDs to carry.
- The REQ IDs whose portion the test observes, taken only from the
  [REQ table](../02-product-business-architecture.md#stable-requirement-references).
  TRACE-01 counts them (task 016). A test that only checks documents observes no
  portion and carries none.
- `@device` when it needs a physical device, `@agent` when it needs a fresh
  agent session, and `@release` when it needs a release artifact, such as the
  sealed candidate or a TestFlight or Store build, or the owner's release
  authorization ([runs](#runs)).

## What the scenarios check

**[design choice]** Behavior scenarios show that the task does what was
intended:

1. Derive each scenario from the source card's Deliver and Acceptance
   sections, the [product intent](../02-product-business-architecture.md#20-product-intent-and-user-control)
   and the REQ portions the task delivers, never from the implementation or
   its own tests.
2. Cover the intended result, each failure path the card names and each stop
   condition with an observable outcome, that is, what must not happen.
3. One behavior per scenario, with a name that states the behavior and the
   outcome.

Architecture scenarios show that the task is coherent with the architecture,
for each rule below that the source card touches:

1. Ownership and dependencies: delivered files belong to the module the card
   names (OWN-01), imports follow
   [section 5.6](../05-monorepo.md#56-allowed-dependencies) (DEP-01), and
   Domain and Application stay pure (PURE-01).
2. Contracts: messages, types and states match
   [section 7](../07-module-catalog-contracts.md#important-boundaries) and the
   shared fixtures (CON-01).
3. Scope: nothing outside R1 enters the product closure, under the
   [agent protocol's scope rule](agent-protocol.md#authority-and-scope)
   (REL-01).
4. Privacy: the task's paths keep the agent protocol's
   [privacy rule](agent-protocol.md#implementation-and-checks) (item 3), and
   fixtures are synthetic.
5. One home: the rule the card implements exists once. A second
   implementation, list or copy of it fails a scenario wherever the
   repository can observe one.
6. Gates: each gate the card introduces or extends runs from its `make`
   target at the stages the catalog lists, and fails on the card's seeded
   violation.
7. Documents: the architecture sections the card changed state what the
   delivered code does, and pass the documentation checks.

## Inline test rules

- Implement every `B*` and `A*` check directly inside the source card's own
  PR using native **Swift Testing (`@Test`), Vitest, `pytest` or XCUITest** —
  never via a separate follow-up PR or a third-party Gherkin `.feature`
  runner ([ADR-0064](../adr/0064-architecture-review-hardening.md)).
- Derive behavioral tests from the `-bdd` specification, the source card, and
  the architecture first, verifying public interfaces or external boundaries
  rather than internal functions or internal-collaborator mocks (`scenario-coverage`
  skill from task P08). Fakes at external boundaries (native bridge, clock,
  random source, or isolated test fixture host) are allowed.
- Keep tests deterministic: inject time, identifiers and random draws. In
  plain tests the only network is task 020a's isolated fixture host. External
  services (GitHub Actions, App Store Connect, TestFlight, or the Store) are checked
  through their local equivalent where one exists (e.g., pipeline YAML or
  policy checks), in a `@release` check under the source card's authorization,
  or once as recorded handoff evidence.
- No failed, skipped, or placeholder tests, and no test that only mentions an
  ID without exercising public behavior.
- A behavior with no public observation point is reported in the handoff, not
  faked (P08).
- Write each behavioral test to stay true as later cards merge, because
  `BDD-01` keeps running it. Where a source card's own unit test already
  verifies an outcome through the exact public boundary, reference/tag it
  rather than duplicating identical assertions.
- Keep native test files compliant with `LINT-01` (no inline lint/type
  suppressions; concise docstrings and safety comments permitted per ADR-0064).

## Runs

**[design choice]**

- Plain behavioral tests (not tagged `@device`, `@agent` or `@release`) run in
  `make check` (`swift test`, `vitest`, `XCUITest`) locally and in GitHub Actions.
- `@device` tests run on the two required physical floor devices (`floor-mobile`
  — iPad Air M3, [ADR-0065](../adr/0065-single-mobile-floor-device.md) — plus
  `floor-mac`) through task 017a's executor and per-device locks on `main`,
  nightly, release and perf/engine branches (`017b` in CI, [ADR-0064](../adr/0064-architecture-review-hardening.md)).
  A missing required device fails the run, and a simulator never stands in for
  a physical floor-device check (except simulator screenshot checks explicitly
  scoped for layout in `P12`). Functional checks during local ticket delivery,
  outside these runs, follow [ADR-0078](../adr/0078-simulator-fallback-for-functional-device-checks.md).
- `@agent` checks start a fresh harness session on a disposable fixture branch
  when a skill or agent guide changes, not in every build.
- `@release` checks run under the source card's authorization on the release
  artifact they name.

## Evidence

Record in the source card's handoff ([agent protocol](agent-protocol.md#handoff-evidence)):

- each implemented `B*` and `A*` native test name, tags (`@task-<ID>`,
  `REQ-*`, changelog entry ID), and result on the pushed commit;
- each seeded deviation verified to fail before finalizing the PR;
- any behavior with no public observation point or blocked external check.

Every implementation PR carries its own behavioral tests alongside the code it
delivers; no separate `no-behavior-change` follow-up PR, Gherkin `.feature`
file, or `verification/history/` commit is required (`ADR-0064`).

## When a behavioral test fails

1. The implementation PR does not merge while any `B*` or `A*` test fails;
   cards depending on the source card remain blocked until fixed.
2. When a reviewer or CI finds a mismatch between code and the card/`-bdd`
   specification, record an `entire trail finding` naming the test/case,
   exact commit, observed output, and governing spec text.
3. If the code differs from the specification, fix the owning module and test
   on the branch and re-run `make check`. If the specification itself needs an
   update, amend it under `POL-01` review where protected paths apply.
4. For generic skills in `github.com/bajor/skills` (`P00`, `P00a`), open a PR
   upstream in `bajor/skills` and update the vendored lock (`SKL-01`, `SKL-02`).

## Stop conditions

- No third-party Gherkin `.feature` runner, no `make check-scenarios` ceremony,
  no skipped/pending tests, and no edits weakening a gate, budget, or tolerance
  to turn a run green.
- A missing required device, owner action, or authorization blocks the
  affected run explicitly.

## Acceptance

A card's inline behavioral specification is satisfied when:

1. Every `B*` and `A*` item in `<ID>-bdd` has a passing native test (`@Test`,
   Vitest, `pytest`, or XCUITest) tagged with `@task-<ID>`, active `REQ-*` IDs,
   and changelog entry IDs (from P07 onward).
2. All plain tests pass in `make check` (`tools/repo check-behavioral-coverage`)
   locally and in GitHub Actions; `@device` tests pass on `floor-mobile` +
   `floor-mac` (`017a`/`017b`); `@agent` and `@release` checks have recorded
   passing runs when applicable.
3. Every seeded deviation fails its target assertion on a disposable check.
4. Tests drive public interfaces or external boundaries (`scenario-coverage`
   passes with zero internal-mock assertions).

## Example

**[design choice]** One behavioral check from active card `073-bdd` (`B1` /
`B2`), written directly in native Swift Testing (`@Test`) alongside the card's
implementation (tagged with `@task-073`, `@REQ-USER-FILTERS`, `@REQ-AGENCY`, and
the changelog entry ID from `P07` onward):

```swift
import Testing

@Suite("073 FilterGate boundary behavior", .tags(.task073, .reqUserFilters, .reqAgency))
struct FilterGateBehavioralTests {
    @Test("@task-073 @REQ-USER-FILTERS B1/B2 covers only when sum is strictly above threshold")
    func coversStrictlyAboveThreshold() throws {
        let answers = [
            AnswerChoice(id: AnswerId(), text: "Yes"),
            AnswerChoice(id: AnswerId(), text: "Maybe"),
            AnswerChoice(id: AnswerId(), text: "No"),
        ]
        let question = try QuestionDefinition(
            id: .init(),
            question: "Is this promotional?",
            answers: answers,
            hidingAnswerIds: Set([answers[0].id, answers[1].id]),
            threshold: 0.80
        )
        let obsFalse = FilterObservation.answered(
            probabilities: [0.45, 0.35, 0.20],
            questionDigest: question.questionDigest,
            provenance: fixtureProvenance
        )
        let obsTrue = FilterObservation.answered(
            probabilities: [0.45, 0.36, 0.19],
            questionDigest: question.questionDigest,
            provenance: fixtureProvenance
        )
        #expect(FilterGate.covers(obsFalse, question) == false) // exact 0.80 stays visible
        #expect(FilterGate.covers(obsTrue, question) == true)   // sum 0.81 > 0.80 covers
    }
}
```

Result: it passes on a compliant `FilterGate.covers` implementation. On a
disposable check where `FilterGate.covers` uses `>=` instead of `>`, the first
assertion fails immediately, catching the exact regression.
