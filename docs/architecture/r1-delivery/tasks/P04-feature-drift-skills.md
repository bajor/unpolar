---
id: "P04"
trail: P
repository: github.com/bajor/unpolar
depends_on: []
status: Withdrawn
---
# P04. Add architecture-drift skills to the feature and contract components

**[withdrawn, 2026-12-10 UTC]** Withdrawn by [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16): retired from the R1 backlog. Do not execute this card.

**Amended on 2026-12-09 by [ADR-0064](../../adr/0064-architecture-review-hardening.md):**
per-component drift skills and `SKL-02` skill-only follow-up PRs are retired
in favor of mechanical `DEP-01` + `OWN-01` + nested `AGENTS.md`, and
`feedback-collection` is replaced by `model-management` in R1. Keep only a
minimal check verifying nested `AGENTS.md` and `DEP-01`/`OWN-01` coverage for
`consent`, `filter-settings`, `content-filtering`, `model-management` and
`shared-contracts`.

**[user requirement, 2026-11-18]** Use `create-verification-skill` to add an
architecture-drift check in each R1 component folder. This task covers the four
feature components this repository lays out and `shared-contracts`; task P05
covers the rest.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Allowed dependencies](../../05-monorepo.md#56-allowed-dependencies)
- [Ownership and volatility](../../04-component-architecture.md#ownership-and-volatility)
- [Pure transitions](../../27-functional-core-verification.md#271-pure-transitions-and-explicit-effects)
- [Gate catalog](../../20-enforcement.md#203-gate-catalog)

## Dependencies

- P02: component folders and OWN-01.
- P03: vendored `create-verification-skill` and component-folder discovery.
- P03a: SKL-02. Add each new skill's path to `verification_skills`.

## Deliver

1. Verify `DEP-01`, `OWN-01` and nested `AGENTS.md` rules for `consent`,
   `filter-settings`, `content-filtering`, `model-management` and
   `shared-contracts` (never `feedback-collection`, which is Premium R2+,
   [ADR-0058](../../adr/0058-premium-collection-and-training.md)).
2. Each skill links, rather than copies, the rules for its component: owned
   responsibility, allowed layers and dependencies, purity, R1 release scope
   (REL-01) and component rules, such as no plugin code, no decision runtime
   and no training code in this repository, since the site plugins with the
   site-document engine, the engine and the training framework are their own
   repositories ([section 6](../../06-plugin-architecture.md#the-site-document-engine),
   [ADR-0036](../../adr/0036-separate-training-repository.md),
   [ADR-0037](../../adr/0037-inference-repository.md),
   [ADR-0038](../../adr/0038-site-plugins-repository.md)).
3. Each skill runs the mechanical gates that exist for the component (OWN-01
   now) and reviews the diff for rules no gate covers yet. It reports pass,
   fail or blocked per rule, with file, line and architecture link.
4. Keep dependency and ownership enforcement in `DEP-01` and `OWN-01` (do not
   require a second skill-only PR under `SKL-02` whenever a gate is added,
   [ADR-0064](../../adr/0064-architecture-review-hardening.md)).

## Verification and evidence

For each component, on a disposable branch, seed one drift: a `consent` file
importing `filter-settings` UI, a `filter-settings` Domain file reading the
clock, an unowned file under `content-filtering`, a `model-management` file
importing a forbidden R2/Premium module, and a contract fixture without its
schema; verify `DEP-01`/`OWN-01`/`REL-01` catch each.

## Stop conditions

Do not edit the vendored generator to fit this use; propose an upstream change.
An architecture rule that is unclear for a component goes back to its owning
section, not into the skill as a new rule.

## Acceptance

- Each of the five folders holds one drift skill, discovered by a fresh session
  working in that folder.
- Each seeded drift is reported with file, rule and architecture link, and the
  same skill reports pass on the unchanged component.
- Each report separates mechanically checked rules from reviewed rules and never
  reports pass for a rule it did not check.
