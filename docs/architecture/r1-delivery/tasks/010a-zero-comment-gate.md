---
id: "010a"
trail: B
repository: et/unpolar/unpolar
depends_on: []
status: Withdrawn
---
# 010a. Fail every commit and build that adds a comment (CMT-01)

**[withdrawn, 2026-12-10 UTC]** Withdrawn by [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16): retired from the R1 backlog. Do not execute this card.

**[user requirement, 2026-11-29]** First-party code has no comments. A comment
fails the commit in the `pre-commit` hook and fails the Buildkite build; it is
never a warning.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Zero-comment rule](../../20-enforcement.md#205-zero-comment-rule-cmt-01)
- [Validation layers](../../20-enforcement.md#202-layers)
- [Shared pipeline code](../../24-github-actions-automation.md#245-shared-and-local-workflow-code)
- The `comments` section of the `bajor/buildkite-pipelines` README at the
  pinned tag

## Deliver

1. Run the shared `comments` check at the `bajor/buildkite-pipelines` tag the
   repository pins from `make check-fast`, through the cached checkout of that
   tag. Pin the first tag, `v1.5.0` or later, whose check also reads Gherkin
   `.feature` files, the scenarios of task P08 and of the follow-up cards. If
   no tag reads them, first add Gherkin to the check there, with passing and
   failing cases in `tests/comments.bats`, and tag a release. The `pre-commit`
   hook already calls `make check-fast`, so a staged comment stops the commit.
2. Add the Buildkite step that runs the same tag with `check: comments`,
   written by `tools/repo gen-steps` with CMT-01 in its label and no
   `soft_fail`. GEN-01 fails when the step is missing.
3. In `tools/repo`, fail a first-party file under a module path whose language
   the shared check does not read (its README lists the file types), so a new
   language cannot bypass CMT-01.
4. Mark vendored third-party files `linguist-vendored` and generated files
   `linguist-generated` in `.gitattributes`, and add `.gitattributes` to
   `tools/repo/protected-paths.yaml`.
5. Remove every first-party comment already in the repository in this change,
   so the first run passes on real code, not on an exception.

## Verification and evidence

- In a disposable clone with the hooks installed, stage a Swift file
  containing `// note`: `git commit` fails and names the file, line and
  `swift-comment`.
- Stage a comment, then remove it from the working tree only: the commit still
  fails, because the check reads the index.
- In a clone without the hooks, commit a seeded comment on a trail branch and
  push it: the Buildkite step fails. Record the build URL.
- A first-party `.rb` file under a module path fails the language check.
- Stage a `.feature` file with a `#` comment line: the commit fails. Without
  that line it succeeds.
- A change to `.gitattributes` leaves the build blocked until a maintainer
  unblocks it.

## Stop conditions

Do not add an allow list, a path exception or `soft_fail`, and do not mark
first-party code vendored or generated to pass. Do not keep a comment that
another instruction asks for, such as a `ponytail` shortcut marker
([section 20.5](../../20-enforcement.md#205-zero-comment-rule-cmt-01)). If the
pinned check misreads valid code, fix it in `bajor/buildkite-pipelines`, tag a
release and pin it; do not work around it here.

## Acceptance

A comment in any staged first-party Swift, TypeScript, JavaScript, Python,
shell or Gherkin file fails `git commit` and the Buildkite build with file,
line and rule.
Comment markers inside strings, a leading shebang with an absolute interpreter
path, the `swift-tools-version` line and upstream notices in vendored files
pass. A first-party file the check
cannot read fails instead of being skipped. The sites, inference and training
repositories run the same pinned check under sections 20.7 to 20.9.
