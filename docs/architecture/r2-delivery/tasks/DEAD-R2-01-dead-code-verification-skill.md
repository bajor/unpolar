---
type: Issue
id: "DEAD-R2-01"
trail: R2
release: R2
repository: github.com/bajor/unpolar-architecture
depends_on: ["065a"]
owner_gate: false
status: Deferred
---
# DEAD-R2-01. Find and remove dead code with a `verify-dead-code` skill (R2)

**[user requirement, 2026-12-24 UTC; Deferred to start of R2]**
At the beginning of R2, immediately after R1 completes (`065a`), as an R2
start gate beside `PERF-R2-01`, `POL-R2-01`, `CI-R2-01`, and `ARCH-SYNC-R2-01`
([ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md)), create a local
verification skill `verify-dead-code` in each code repository, run it once
over the whole repository, and remove the dead code it confirms
(gate `DEAD-01`). R1 may leave code that no release path reaches
**[assumption: unmeasured until the first run]**, and R2 then replaces
llama.cpp (`ENG-05`); starting R2 from a tree without dead code keeps the
engine work from carrying it. (`ENG-01` is decoupled from this card so
physical iPad headroom can be measured early per
[ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md).)

Dead code here means code that no build target, entry point or test reaches:
unused functions, types, methods, constants and files, unused exports and
imports, and declared dependencies nothing imports. Code reached only by its
own tests is dead too **[design choice]**. The skill differs from
[`simplicity-and-reuse`](../../r1-delivery/tasks/P00-simplicity-and-reuse-verification.md)
(P00), which reviews dead code inside a diff: this skill scans the whole
repository with language tools.

## Scope

| Repository | Languages |
|---|---|
| `github.com/bajor/unpolar` | Swift, TypeScript, Python tools |
| `github.com/bajor/unpolar-inference` | Swift, Python tools |
| `github.com/bajor/unpolar-sites` | TypeScript, Python tools |
| `github.com/bajor/unpolar-post-training` | Python (`vulture`; created in late R1 `071c` per [ADR-0077](../../adr/0077-r1-post-training-repo-bf16-q4-quantization-and-hf-publication.md), `SG-10`; **`065a(a)` contingency:** if `071c` was skipped and the repo does not exist yet at R2 start, record the contingency in [../HANDOFF.md](../HANDOFF.md) and install `verify-dead-code` in `066b` / `071c` on repo creation) |

The card covers the languages each repository holds when it runs; list them
again from the repository, not from this table. No Rust exists before
`ENG-02`, which extends the skill to its crates.

**[assumption, unchecked on 2026-12-24]** Candidate tools, each to be
verified on the repository before the skill relies on it: Periphery for
Swift, knip for TypeScript (unused files, exports and dependencies) and
vulture for Python. Pick a tool only when it runs locally with no network
service and its license is compatible with Apache-2.0.

## Read first

- [R2 delivery README](../README.md)
- [Section 21, skills](../../21-skills.md) (rule 21.1: an application-specific
  skill lives in its own repository)
- [Section 20.3, gate catalog](../../20-enforcement.md#203-gate-catalog)
- [P00, simplicity and reuse](../../r1-delivery/tasks/P00-simplicity-and-reuse-verification.md)
- `skills/create-verification-skill/SKILL.md` in `github.com/bajor/skills`

## Deliver

1. **Create the skill.** In each repository of the scope, use
   `create-verification-skill` to create `.agents/skills/verify-dead-code/`.
   The skill runs the chosen tools, lists each finding with file, line,
   symbol and tool, and fails when a finding is neither removed nor listed in
   the repository's allowlist with a reason.
2. **Name the entry points.** Each repository keeps an allowlist of code
   reached from outside the build graph, with the reason for each entry:
   Safari Web Extension and app extension principal classes, content scripts
   and manifest entries, `@objc` and Interface Builder symbols, public
   package APIs other repositories import, and test fixtures. An entry without a reason fails the skill.
3. **Prove the skill.** Seed one unused function and one unused dependency on
   a scratch branch and show the skill fails on each and passes after they
   are removed. Record the commands and output in the R2 handoff.
4. **Remove the dead code.** Run the skill on `main` of each repository and
   remove every confirmed finding in one small PR per repository, with the
   repository's full local gate green. Code that ships in R2, R5 or R6 work
   already planned stays only with an allowlist entry naming its card.
5. **Split fast `pre-push` vs whole-repo CI (`ADR-0085`):** keep fast
   dead-code tools (`rustc -D dead_code -D unused`, `cargo-machete` rather than
   nightly `cargo-udeps`, `knip`, `vulture`) in `pre-push`, and run whole-repo
   Swift `Periphery` (full Xcode build + index store) in PR Stage `B` and
   Nightly `N` CI so local `git push` is not slowed by 1–5 min Xcode index
   rebuilds. Confirm the Stage split matches gate `DEAD-01` in
   [section 20.3](../../20-enforcement.md#203-gate-catalog) (`Stage: P B N I S`,
   plus `T` for `unpolar-post-training` Python `vulture`); update the row if
   the command differs.

## Done when

- Each active repository in scope (`unpolar-sites`, `unpolar-inference`,
  `unpolar`, plus `unpolar-post-training` when created or recorded `065a(a)`
  contingency) has `verify-dead-code`, passing on `main` with every allowlist
  entry carrying a reason (one PR per repo; `.agents/skills/` and `.githooks/`
  edits trigger `POL-01` `policy-approval` as expected).
- The seeded-break proof of step 3 is recorded in [../HANDOFF.md](../HANDOFF.md).
- Fast scanners run in each repository's `pre-push` hook and whole-repo Swift
  `Periphery` runs in PR Stage `B` and Nightly `N`, matching gate `DEAD-01`
  (`Stage: P B N I S T`).

## Stop conditions

Do not start before R1 completes (`065a`). Do not
remove code a tool reports without confirming no entry point reaches it; when
reachability is unclear, add an allowlist entry with the open question and
ask the owner. Do not delete public API another repository imports without
changing that repository in the same trail. Do not add a tool that needs a
network service or an account.
