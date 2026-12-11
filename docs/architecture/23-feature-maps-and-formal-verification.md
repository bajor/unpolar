---
type: Architecture View
status: Proposed
---
# 23. Feature map, requirement traceability and formal checks

**[design choice]** The feature map is not a separate document that agents must
keep in sync by hand. It is `modules.yaml` plus test tags, and a gate checks it.

## 23.1 Map sources

| Question | Source of truth | Checked by |
|---|---|---|
| Which module owns this file? | `modules.yaml` `path` | OWN-01 |
| What does this module depend on? | `modules.yaml` `depends_on` | DEP-01 against real imports |
| Which requirements does it implement? | `modules.yaml` `requirements` | TRACE-01 |
| Which tests prove a requirement? | REQ tags on native behavioral tests (Swift Testing `@Test` traits/names, Vitest test names, pytest markers, XCUITest names; `@task-<ID>` specs in [bdd-follow-ups.md](r1-delivery/bdd-follow-ups.md), [ADR-0064](adr/0064-architecture-review-hardening.md)) | TRACE-01 |
| Which sites have a plugin? | `sites` in the `content-filtering` entry of `modules.yaml` ([section 6](06-plugin-architecture.md#site-plugins)) | GEN-01, SITE-01 |
| How do I run and observe it? | Local `verify-unpolar` skill, one section per module | Human review |

TRACE-01 checks delivered portions from the [release matrix](25-roadmap.md#254-releases-after-bootstrap)
against the sole [REQ table](02-product-business-architecture.md#stable-requirement-references)
and test tags. Missing current coverage or unknown IDs fail; future portions
cannot substitute for current tests. A module's first release is not completion
of all its requirements (REL-01).

## 23.2 Local verification skill

`verify-unpolar` lives only in the product repository
([section 21.5](21-skills.md#215-application-specific-skills-monorepo-only)).
It is generated once with `create-verification-skill` when the app first runs,
then edited by hand. For each module it records: how to launch, how to reach
the feature, the expected observable result, and how to reset state.
`maintain-verification-skill` may be run manually to refresh it. No bot rewrites
it on every PR: a skill that changes its own expectations to match the code
hides regressions.

## 23.3 Formal checks (FORM-01)

Formal models are used only where interleavings make tests weak. In R1 (`025`),
`make check-formal-canary` verifies the pinned JRE/TLC toolchain against a
minimal canary specification on `ubuntu-latest`; the two production state
machines qualify in R2 (when user-imported model activation/rollback `077` and
capture/sync ship):

| Model (R2+) | Invariants |
|---|---|
| Model activation and rollback (`model-management`, R2 with `077`) | Never activate an unvalidated or mismatched tuple, including one whose context cannot hold the saved filters' longest prompt; at most one active generation; an interrupted swap leaves the previous tuple usable |
| Capture and sync (`feedback-collection`, `device-sync`, R2+) | Replay is idempotent; duplicates and reordering converge; undo is never lost; no upload without current consent; no cross-account reassignment |

Each model is TLA+, checked with the `statechart` skill's checker at a pinned
version, and stored in the owning feature's directory. A model run records its
bounds and fails on timeout or zero explored states. Each invariant also has a
property test against the real Swift transition (PROP-01): the model checks the
design, the property test checks the code.

**Acceptance:** an untested REQ ID, an unknown REQ tag and a removed guard in the
activation transition each fail their gate; the TLA+ model reports a
counterexample when its consent check is removed.
