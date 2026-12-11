---
type: ADR
status: Proposed
---
# ADR-0020: Enforce against careless agents, not adversarial ones

## Context

The previous CI design treated the coding agent as an adversary that forges
receipts and replays artifacts. It required a trusted planner, an independent
collector, signed evidence manifests and a request-and-wait backend. None
existed, each was a custom service with its own bugs, and together they blocked
all product work. The observed failure mode of coding agents is carelessness:
wrong code that compiles, weakened tests or lint rules, scattered logic and
unverified success claims.

## Decision

**[design choice]** Use standard mechanisms. The same `make` targets run in
harness hooks, git hooks and Buildkite. Strict compilers and linters reject
whole classes of mistakes. Protected paths (gate configuration, locks, budgets,
requirements, AGENTS.md) insert a Buildkite block step that only maintainers can
unblock. Agent credentials cannot unblock, change pipeline settings, approve or
merge. Buildkite is the merge authority.

## Consequences

Much less infrastructure to build and maintain. A deliberately malicious agent
with maintainer credentials is out of scope; credential scoping is the control.
Local hook results are a cost optimization, never evidence.

## Verification

Specification: [section 20](../20-enforcement.md). Each gate in the catalog has
a seeded-failure acceptance check in [section 25](../25-roadmap.md).
