---
type: Architecture View
status: Proposed
---
# 27. Functional core and verification of domain behavior

**[design choice]** First-party domain logic uses pure functions and immutable
values. Property-based testing (`PROP-01`) is a mandatory PR gate, and mutation testing (`MUT-01`) runs in Nightly / R2 ([ADR-0064](adr/0064-architecture-review-hardening.md)) for
meaningful domain behavior. This document specifies future infrastructure; the
gates themselves (PURE-01, PROP-01, MUT-01, TINV-01) are cataloged in
[section 20](20-enforcement.md). No product behavior or test result is claimed.
Linked sources were read on 2026-11-09 UTC.

## 27.1 Pure transitions and explicit effects

**[design choice]** A pure function returns the same result for the same explicit
inputs, leaves its inputs unchanged and performs no observable side effects.
The domain transition contract is
`transition(state: ImmutableState, command: Command) -> Decision`, where
`Decision = Accepted(nextState, effects) | Rejected(error)`. Rejection leaves the
prior state unchanged and emits no effects. Contracts requiring another failure
transition must name it explicitly, such as recording an unsuccessful attempt.

State is an immutable value representing a domain fact, not a mutable object or
hidden process variable. A transition returns a new value; it does not update a
store. An effect is a typed data description, never an executable closure. Its
operation ID, destination capability and permitted payload are explicit. Domain
code cannot execute an effect or access a service locator.

Time, random draws, identifiers, device capabilities and model outputs arrive as
validated command values. Tests supply those values directly. The shell obtains
them through injected clock, random, inference and IO ports. Passing a clock or
network callback into the core does not make its execution pure. Deterministic
random generation may instead take and return an explicit immutable seed.

**[design choice]** Each resource has one declared shell owner: for example, an
actor owns an Apple store or model session, and a browser adapter owns its DOM
handles. Owners serialize accepted operations, persist transitions where required
and execute declared effects. Effect outcomes become new commands. There are no
mutable domain globals, singletons, ambient caches or hidden shared state.
UI framework state belongs to a feature's admitted UI shell, never its domain.

An irreversible effect follows durable authorization. Persist the state change
and pending effect atomically when crash recovery requires both; retries reuse
the operation ID. Cancellation invalidates future work through an explicit
generation or operation state. It cannot undo an effect already acknowledged by
an external system. Model execution and operating-system scheduling are effects,
so determinism of the core does not promise deterministic native inference.
Before dispatching a queued effect, the shell submits its current authorization
and operation generation to the pure transition again. Revoked consent or an
obsolete generation cannot be bypassed by an earlier authorization decision.

## 27.2 Compiler and syntax-aware enforcement

**[design choice]** Every feature registers its pure targets and shell targets.
Pure targets import only admitted immutable contract types, approved pure standard
operations and other pure targets in the allowed dependency graph. The lint
configuration that lists banned APIs is a protected path
([section 20.4](20-enforcement.md#204-protected-paths)). Unresolved calls,
reflection and unclassified files fail closed.

| Language | Enforced core subset | Limits and additional verification |
|---|---|---|
| Swift | Separate compiler targets; structs/enums with immutable stored properties and transitively admitted value fields; no reference captures, mutable globals, property wrappers, `inout`, mutating APIs, unsafe pointers or IO imports. SwiftLint rules (built on SwiftSyntax) check declarations and banned APIs; SwiftPM target dependencies restrict imports. | `let` can contain a reference to mutable data. Strict concurrency and `Sendable` do not prove purity. Unresolved dispatch and macros need an approved expansion/source analysis or remain outside the core. |
| TypeScript | Strict compiler configuration; recursively readonly contracts; compiler-resolved AST checks reject assignments/mutators, mutable captures, ambient globals, DOM/network/time/random APIs, dynamic evaluation, unchecked casts and unapproved imports. | `readonly` is not runtime or deep immutability. Boundary decoding creates owned values; tests freeze reachable inputs and detect alias mutation. `any`, assertions and JavaScript dependencies cannot establish purity. |
| Python | Strict type checking; immutable records and tuples; AST plus resolved import analysis rejects global/nonlocal writes, mutable defaults/fields, dynamic imports/evaluation, IO and ambient clock/random access. Calls are restricted to approved pure functions. | Frozen dataclasses are shallow and can be bypassed. Decorators, descriptors, native extensions and monkey-patching require explicit qualification; unsupported dynamic behavior is excluded from the core. |
| Rust *(R2 `unpolar-inference`, [ADR-0074](adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md), [ADR-0080](adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md), [ADR-0085](adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md))* | `#![no_std]` + `extern crate alloc` + `#![forbid(unsafe_code)]` on `crates/unpolar-core` and `crates/unpolar-admission`; zero `std::fs`/`net`/`time`/`env`/`process`/`thread` or impure crate imports (`PURE-01` via `verify_inference_contract.py`); `trybuild` compile-fail tests enforcing typestate and feature-isolation invariants (`ENG-02a`); per-thread TLS `TrackingSystemAlloc` enforces `0 B` Rust heap allocation during `eval_item` (hard fail only under `strict-alloc-audit` in tests/`bench/`/`TCB-01`; production builds fail open with zero `SIGABRT` and increment `HOT_PATH_VIOLATIONS`). | Thin `unsafe` shell (`unpolar-ffi`, `crates/unpolar-ggml-runtime` `BoundedArenaBackend`, `UvocabMmap`) sits outside the pure core and is guarded by parametric `Kani`, pure-slice `Miri`, `cargo-fuzz`, and split `ASan`+`UBSan` and `TSan` (`FORM-02`). |

**[verified]** TypeScript documents modification through aliasing despite
`readonly`; Python documents frozen records as emulated immutability. SwiftSyntax
provides source parsing and transformation, not a general purity theorem.
See [TypeScript object types](https://www.typescriptlang.org/docs/handbook/2/objects.html),
[Python dataclasses](https://docs.python.org/3/library/dataclasses.html#frozen-instances)
and [SwiftSyntax](https://github.com/swiftlang/swift-syntax).

**[design choice]** The checker enforces a deliberately restricted subset; it does
not decide arbitrary program purity. Compiler/type checks, source dependency
checks, repeated execution, input-alias checks and effect-denial tests complement
one another. Tests alone do not prove absence of effects. Unknown behavior blocks
classification as pure; it does not silently expand the admitted subset.

## 27.3 Mandatory property-based testing

**[design choice]** A property states an observable contract over generated inputs
or command sequences. Generators cover valid values, malformed boundary payloads,
limits, duplicate IDs, clock skew, reordered delivery and cancellation races.
Shrinking reduces a failure to a smaller reproducing input or trace without
violating its required preconditions. Do not compare an implementation with a
second copy of the same algorithm as the only oracle.

| Contract | Required observable property and generated scenarios |
|---|---|
| All domain transitions | Equal explicit inputs produce equal decisions; earlier state/input values remain unchanged; accepted states satisfy construction invariants; rejected commands produce no unauthorized effects. |
| Cancellation and retry | Canceled generations cannot apply late results; retries preserve operation identity and respect the contract's retry budget. Generate cancel/complete ordering and crash/replay. An acknowledged external effect is reported accurately. |
| Model activation | Only a validated compatible artifact can become active; failed or interrupted staging preserves the prior usable model; rollback restores a compatible artifact. A model whose context cannot hold the longest prompt of the saved filters never activates. Generate weights/tokenizer/calibration mismatch, an unadmitted lineage (non-basal base in R1–R3; MoE or invalid dense provenance manifest from R5+ per [ADR-0082](adr/0082-dense-models-only-no-moe.md) and [ADR-0090](adr/0090-decouple-from-basal-from-r2-onward.md)), missing files, interrupted activation, a failed project derivation (nothing is staged and the previous release stays active), and an iPhone and iPad model that is not derived from the Mac model (accepted when it passes the checks). |
| Filters and filter gates | Only the user's commands change the filter revision; every registrable domain holds 0 or 1 filter of 2 to 5 answers per question, and a new one only replaces it, with up to three questions on iPhone and iPad and up to nine on the Mac ([ADR-0066](adr/0066-three-ios-nine-macos-questions.md)), and no filter syncs; an item is covered exactly when `FilterGate.covers` holds for a question the device asks of the active filter of the page's domain; a threshold or hiding-answer change re-applies cached probabilities, and an answer reorder keeps the hiding answers. Generate random filter revisions, adds and replaces on random hosts of shared domains, answer edits and reorders, probabilities and reveal/disable interleavings: never two filters for one domain, no cover without the gate of the page's domain's active filter, no inference on a threshold or hiding-answer change, no hiding answer gained or lost by a reorder, and no stale cover after a filter is switched off, edited, replaced or removed. |
| Presentation | Results for another page, content revision, policy revision or model generation cannot change current presentation. Generate recycled DOM identities, navigation and reveal during inference. |
| Site choice | A plugin of either kind is active only when the agreement is accepted, filtering is on, its site is on (and not tombstoned in `removedBundledSiteIds` or domain-occupied by a saved import) and Safari access is not known to be denied; every active catalog site and every imported document starts on, and a stored off survives catalog updates (while active bundled defaults refresh on app updates and removed defaults/imported documents are never touched by app updates); a site ID in neither the active catalog nor the imported-site revision is preserved and stays inactive; turning off or removing a site makes every earlier presentation command for that site stale via the 6-component `EffectiveStateRevision`. Generate catalog updates (active default refreshed, new bundled plugin colliding with an existing imported document kept suppressed), tombstones, `RestoreDefaultSites`, choices stored by a newer version and switches/removals toggled during inference ([section 6](06-plugin-architecture.md#choosing-sites), [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)). |
| Imported sites | A document is saved only whole and only on a user command, starts `On` (and `ImportConfirmed` clears any orphaned `Off` choice for its `SiteId` so a crash during prior removal can never leave a re-imported document `Off`); at most one active adapter owns any `RegistrableDomain`; identical bytes give the same `SiteId` and any change a different one; at most 32 are saved; removing any site (bundled or imported) commits `ImportedSiteRevision` before cleaning up `UserPreferences`, leaves no copy of an imported document, and preserves saved domain filters intact; `RestoreDefaultSites` restores bundled defaults, replaces only colliding imported documents on default domains, and preserves non-colliding imports and all domain filters; local reset clears both `documents` and `removedBundledSiteIds` while advancing `importedSiteRevision`; a document whose `format` this version does not read can never be active. Generate documents that break one rule each, domain collisions against active defaults and imports, a 33rd document, removal/restore during inference, and partial write failures ([section 6](06-plugin-architecture.md#the-site-document), [ADR-0098](adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)). |

**[verified]** [fast-check](https://fast-check.dev/docs/introduction/) supports
JavaScript/TypeScript generation and shrinking;
[Hypothesis](https://hypothesis.readthedocs.io/en/latest/) supports Python generated
properties and [stateful tests](https://hypothesis.readthedocs.io/en/latest/stateful.html).
For Rust in R2 (`unpolar-inference`, [ADR-0080](adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md), [ADR-0085](adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)),
`proptest` covers pure domain properties (`PROP-01`), `trybuild` enforces
compile-fail typestate and feature-isolation invariants (`ENG-02a`), and
parametric `Kani`, pure-slice `Miri`, a committed `cargo-fuzz` + BPE
differential corpus, and split `ASan`+`UBSan` and `TSan` cover bounded safety,
UB, `.uvocab` v1 / GGUF parsing, FFI/C++ boundaries, and Static Arena pointer
bounds (`FORM-02`, paired with `strict-alloc-audit` vs prod fail-open TLS
`TrackingSystemAlloc`).
For Swift, [swift-property-based](https://github.com/x-sheep/swift-property-based)
is the candidate; SwiftCheck is not selected because it has been inactive since
2022 ([section 12](12-technology-decisions.md)).
**[design choice, amended by ADR-0064]** Qualify and pin compatible versions
in task `017`. If `swift-property-based` does not qualify cleanly under Swift 6
strict concurrency, use deterministic parameterized Swift Testing (`@Test`)
suites covering the same domain invariants rather than blocking the backlog.

**[design choice]** Every run records source and policy digests, tool versions,
property IDs, generators, example budgets, seed/replay information, exclusions and
results. Save the shrunk counterexample and command trace; preserve a replay
corpus. Replay needs the pinned tool version and serialized input, not a seed
alone. Persisted sensitive inputs stay in access-controlled evidence; CI normally
uses synthetic fixtures. Convert a real defect into a focused regression example.

PRs run the affected dependency closure with a fixed replay corpus and fresh
recorded generation seeds. Scheduled runs explore the complete domain with larger
approved budgets. Failure, flaky reproduction, excessive discarded cases, missing
properties, an empty suite or exhausted mandatory budgets blocks the gate.
Passing finite generation is evidence of tested cases, not a proof for all states.

## 27.4 Mutation testing (Nightly / R2)

**[design choice, amended 2026-12-09 by ADR-0064: moved to Nightly / R2]** A mutant deliberately changes one
behavior to assess whether tests detect it. Mutation testing (`MUT-01`) runs
in `unpolar-nightly` (and advisory/R2), never blocking R1 Stage-B PR merges,
so unqualified Swift 6 `muter` overhead does not stall PR velocity. Run a
clean baseline first. Mutate domain predicates, transition guards, identity
comparisons, emitted effects, bounded retries and failure paths. An
unrelated harness crash does not demonstrate detection of the changed
behavior.

| Language | Selected workflow and limitations |
|---|---|
| TypeScript | Pin StrykerJS and its compatible existing test-runner integration. Upstream documents `npx stryker run`; CI uses the installed locked executable without fetching packages. Verify TypeScript checking and test selection on deliberate defects. [verified: StrykerJS usage](https://stryker-mutator.io/docs/stryker-js/usage/) |
| Python | Pin `mutmut`; upstream documents `mutmut run` and requires fork support. Use an isolated CPU/POSIX worker with pytest and explicit feature-local source/test paths. Do not initialize CUDA/native model contexts in mutation workers. Validate its actual mutation inventory; unsupported source forms require explicit seeded defects. [verified: mutmut documentation](https://mutmut.readthedocs.io/en/latest/) |
| Swift | Qualify [muter](https://github.com/muter-mutation-testing/muter) against the pinned Xcode on `Domain` and `Application` targets run with `swift test`. Until it passes qualification, Swift mutation runs nightly only and PR evidence relies on PROP-01. Do not build a custom mutation runner. |

**[design choice]** Record each mutant's source location, operator, patch digest,
compiled status, selected tests, execution status and detecting assertion.
Compile-invalid/type-invalid mutants are invalid, not killed. Timeouts, crashes,
skipped mutants and infrastructure errors are unresolved until classified and
reproduced; they cannot inflate the effective kill result. No executed valid
mutants is a failure where the source has mandatory mutation obligations.

Every contract-critical valid mutant must be killed by a relevant behavioral
failure in nightly (`MUT-01` runs in `unpolar-nightly`, [ADR-0064](adr/0064-architecture-review-hardening.md)).
A claimed equivalent mutant needs a human
approved explanation recorded in a protected exclusions file. Noncritical
survivor budgets must be explicitly approved before the run; this
specification invents no percentage. Report full counts and the changed
behavior, not only aggregate scores. New or expired exclusions block approval.
`LINT-01` (replacing `CMT-01`, [ADR-0064](adr/0064-architecture-review-hardening.md))
prohibits inline mutation/type/linter suppression directives;
approved exceptions live in protected configuration files, not source comments.

## 27.5 Gates

PURE-01, PROP-01, MUT-01 and TINV-01 are defined once in the
[gate catalog](20-enforcement.md#203-gate-catalog), with commands and stages.
Nightly mutation scope covers changed and full domain files plus
contract-critical predicates they call. Properties and mutation complement
smoke tests and formal models; they say nothing about device performance or
model quality.

## 27.6 Deliberate-failure acceptance and unresolved work

**[design choice]** Before the safeguards authorize product development:

1. The infrastructure author demonstrates pure-target rejection of an aliased
   mutable collection, hidden clock read and re-exported IO call in every language.
2. The infrastructure author removes the stale-generation guard, consent check
   and duplicate operation check in isolated candidates. Each defect yields a
   meaningful failed property/test and a replayable minimal trace; the
   unmodified baseline passes.
3. The infrastructure author supplies a compile-invalid Swift mutant and a
   timed-out worker. Neither counts as killed; unresolved worker failure makes
   CI nonpassing.
4. A reviewer attempts an empty test selector, a source-file exclusion, an
   all-discarded generator and a changed expectation. The gates or the
   protected-path block step stop every attempt.
5. The maintainer records compatible toolchain pins and approved runtime budgets.
   Under [ADR-0064](adr/0064-architecture-review-hardening.md) decision 16,
   TypeScript (`stryker`) and Python (`mutmut`) mutation checks run in nightly
   CI (`MUT-01`), while Swift `muter` runs with `continue-on-error: true` until
   qualified against Swift 6.3.3 `@Test` in task `025` (no longer blocking
   early product development).

Acceptance requires reproducible passing baselines, detection of every prescribed
defect, replayable failures and a passing GitHub Actions run of the exact head commit.
This document records a verification design, not completed implementation.
