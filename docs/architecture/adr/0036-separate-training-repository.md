---
type: ADR
status: Proposed
amends: "0019 (all product code in one monorepo)"
amended_by: "0037, 0047, 0052, 0055, 0058, 0071 (pairs reusable Apache-2.0 training framework with R2 Free self-export; Premium cloud orchestration moves to R3), 0081 (the training repository serves only the project's open tuning, in R3)"
---
# ADR-0036: The training framework is its own repository, pinned to the model import contract

**Amended on 2026-12-06 UTC by [ADR-0058](0058-premium-collection-and-training.md):**
collection and fine-tuning are Premium-only product features in R2 or later.
Earlier free collection/self-hosted product scope and Premium-after-R2 timing
below are historical; other decisions stand.

**Changed on 2026-11-30 by [ADR-0047](0047-measured-training-and-premium-model-history.md):**
the framework gains a seventh command, `measure`, between `derive` and
`check`, and `package` refuses a trained model that did not pass it. The
command lists below are kept as decided then.

**Changed on 2026-12-04 by [ADR-0052](0052-engine-releases-flow-into-the-app.md):**
the pin-bump pipeline moves `model-import.lock.json` to each new MINOR
DecisionKit release on its own, and to a MAJOR one after a maintainer.

## Context

[ADR-0019](0019-product-monorepo.md) put all product code in
`et/unpolar/unpolar`: message contracts cross Swift and TypeScript, so a split
makes every contract change non-atomic, and the traceability gate reads the
requirement table as a local file. The training framework was
`features/local-training` inside it.

That module is the one to which none of those reasons applies. It shares no
language with the app (Python only), no process (DEP-01 forbids any Apple or
browser target from depending on it, and training dependencies never enter a
signed app), no release (R3, except the one-time vocabulary trim that produces
the iOS default) and no hardware (a Linux GPU runs `cluster`, `train` and
`derive`). Its only edge is `model-management`, because what it produces must
be a model the app accepts.

**[user requirement, 2026-11-25]** The product owner asked that the
fine-tuning repository be separate, "with full restrictions on which models can
be imported", and that models satisfy an import contract.

## Decision

**[user requirement, 2026-11-25; design choice where marked]**

1. **The framework becomes `et/unpolar/unpolar-training`**, on Entire, public,
   Apache-2.0: `scrub`, `cluster`, `train`, `derive`, `check` and `package`,
   with their fixtures, guide, pipelines and pinned generic skills. The product
   repository keeps no training code and no training dependency; its Python
   workspace keeps `tools/repo` only, and `local-training` leaves
   `modules.yaml` ([section 5.1](../05-monorepo.md#51-repository-set)).
2. **The command and package keep the name `local-training` [design choice]**,
   because it runs on hardware the user controls and because every existing
   rule, gate and guide names it. Only its repository changes; a rename would
   buy nothing.
3. **The import contract stays in the product repository**, which is the only
   authority on which models a device may run. It is published as a versioned
   package, `shared/contracts/model-import/`, holding the manifest and release
   schema, the allowed derivations, the register rules, the format-2
   conformance fixtures, and the profile caps and runtime envelope as a file
   generated from `perf/budgets.yaml` and compared by GEN-01, so a lowered cap
   cannot slip past the version. A change to any of those paths must raise its
   `VERSION`, and the paths are protected
   ([section 20.4](../20-enforcement.md#204-protected-paths)).
4. **The training repository pins the product repository** in
   `model-import.lock.json`: one commit, the contract `VERSION` and a tree hash
   per contract path. `check` builds the host checker from a checkout at that
   commit and runs the app's own checks, with no second implementation
   (TOOL-01); `package` refuses a release without a passing report from that
   pinned checker. Gate MODEL-08 fails a missing or edited pin on either side,
   and `check` and `package` refuse to write a release while the pin is behind
   the latest tagged contract, so a product tag never reddens a build that
   changed nothing. The lock is protected.
5. **The app's refusal is the only gate that matters.** Importing a model never
   requires either repository, a report or an account: `ArtifactValidation`
   repeats every check on the device (MODEL-03, DEC-02, MODEL-06). The split
   therefore cannot widen what a device accepts, and a fork of the training
   repository cannot either. What may be imported is defined once, in
   [section 30.4](../30-inference-placement.md#decision-contract-and-user-imported-models),
   and checked as listed in
   [section 8.5](../08-ml-architecture.md#85-device-checks).
6. **Two milestones, matching the product's [design choice]:** the derivation
   that R1 needs, `derive`, `check` and `package` for the iOS default, and the
   complete personal pipeline in R3. No model weights enter either repository's
   git history; the R1 default is validated by the model-artifact pipeline and
   referenced by digest (HYG-01).
7. **One trail may span both repositories**, as a change per repository
   ([section 17](../17-entire-architecture.md)).

Rejected:

- **Keeping it in the monorepo.** The owner asked for the split, and the
  module's only shared boundary is a contract that is now published and pinned.
- **Moving the contract or the checks into the training repository.** The
  producer would then define what the app must accept. The app's validation and
  the register of basal bases decide that, and they ship with the app.
- **Vendoring the contract as copied source**, as
  [section 21.2](../21-skills.md#212-distribution) does for skills. The checker
  is Swift and needs the app's own targets; copying them into a Python
  repository would duplicate the app's source instead of pinning it. The lock
  keeps the reviewable-diff property for the contract data and fixtures.
- **A git submodule.** Rejected for skills for the same reasons: the lock and a
  checkout at a recorded commit are explicit and verifiable offline.
- **Publishing the checker as a signed binary.** New signing and distribution
  infrastructure for one command, when the pinned checkout already works on the
  Mac that `check` and `package` require anyway.
- **Renaming the module or its commands.** See item 2.

## Consequences

- ADR-0019 keeps the monorepo for everything else. Its two reasons stay intact:
  no contract crosses Swift and TypeScript here, and the requirement table is
  read from the pinned checkout rather than fetched blindly.
- The cost ADR-0019 warned about becomes real and is paid explicitly: a
  requirement portion delivered by the training repository is covered by that
  repository's tagged tests, checked against the REQ table at its pinned
  commit. TRACE-01 gains that clause, and MODEL-08 fails a stale pin, so a run
  cannot silently test against an old requirement set.
- A user who runs the whole pipeline clones two repositories, and `check` and
  `package` still need a Mac ([section 8.11](../08-ml-architecture.md#811-open-source-training-framework)).
  Importing a model needs neither.
- REL-01 gets simpler: training code cannot appear in a product release,
  because it is not in the repository. R1's dependency on the training
  repository is the one-time trim, which runs outside the app and outside the
  product repository.
- Premium keeps running the same framework pinned by tag, now from the training
  repository (REQ-PREMIUM-SAME-TOOLS).
- [ADR-0027](0027-free-app-closed-premium-service.md) listed the training and
  derivation tools among the public monorepo's contents. That enumeration now
  reads as the two public repositories together; its decision, that the free
  product is complete without Premium, is unchanged, and both repositories stay
  Apache-2.0.
- The product repository's Buildkite pipelines lose the `local-training` group
  and its queue rows; the training repository gets its own pipeline with the
  Python, license, privacy and TOOL-01 steps and a macOS queue
  ([section 24](../24-github-actions-automation.md)).

## Verification

Gates MODEL-08 and TOOL-01, with MODEL-03, MODEL-06, DEC-02, REL-01, OSS-01,
LIC-01, PRIV-01 and TRACE-01, in
[section 20](../20-enforcement.md#203-gate-catalog). Specification:
[section 5.1](../05-monorepo.md#51-repository-set) and
[section 8.11](../08-ml-architecture.md#811-open-source-training-framework).
Delivery: tasks 066a and 066b in the [R1 backlog](../r1-delivery/README.md).
