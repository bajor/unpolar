---
id: "010a-bdd"
trail: B
repository: et/unpolar/unpolar
depends_on: []
verifies: "010a"
status: Withdrawn
---
# 010a-bdd. Gherkin scenarios for 010a: Zero-comment gate

**[withdrawn, 2026-12-10 UTC]** Withdrawn by [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16): retired from the R1 backlog. Do not execute this card.

**[user requirement, 2026-11-29 UTC]** Show with Gherkin scenarios that the
merged task [010a](010a-zero-comment-gate.md) makes a comment in staged
first-party code fail the commit and the build, never as a warning, and
leaves no first-party file unread, under the
[follow-up protocol](../bdd-follow-ups.md). The scenarios run `git commit`
in disposable clones with the hooks installed and read the generated
pipeline steps, the local equivalent of the hosted build; the failing
Buildkite build stays recorded evidence of task 010a
([scenario rules](../bdd-follow-ups.md#inline-test-rules)).

## Read first

- [Follow-up protocol](../bdd-follow-ups.md)
- [Task 010a](010a-zero-comment-gate.md) and the sources its Read first
  lists

## Behavior scenarios

Every scenario carries `@task-010a`.

- **B1.** Given a staged Swift file containing `// note`, when `git commit`
  runs, then the commit fails naming the file, the line and `swift-comment`.
- **B2.** Given a staged comment in a TypeScript, a JavaScript, a Python and
  a shell file, and a Python docstring, one per run, when `git commit` runs,
  then each commit fails naming the file, the line and the rule.
- **B3.** Given a comment that is staged and then removed from the working
  tree only, when `git commit` runs, then the commit still fails, because
  the check reads the index.
- **B4.** Given comment markers inside a string, a regular expression and a
  heredoc, a leading shebang with an absolute interpreter path, a
  `Package.swift` whose first line is `// swift-tools-version:` and a
  version, and a vendored file that keeps its upstream notice, when
  `git commit` runs, then the commit succeeds.
- **B5.** Given a shebang with a relative interpreter path, and a
  `swift-tools-version` first line with more text after the version, one per
  run, when `git commit` runs, then each fails as a comment.
- **B6.** Given a first-party `.rb` file under a module path, and separately
  a first-party Python file that is not UTF-8, when `git commit` runs, then
  each fails naming the file instead of skipping it.
- **B7.** Given the steps `tools/repo gen-steps` writes, when they are read,
  then one runs `check: comments` at the pinned tag with CMT-01 in its label
  and no `soft_fail`; with that step removed, GEN-01 fails.
- **B8.** Given a diff that changes `.gitattributes`, when the protected-path
  policy check runs on it, then it reports the file as protected (POL-01).
- **B9.** Given a staged `.feature` file under a module path, when
  `git commit` runs, then the commit fails if the file holds a `#` comment
  line and succeeds once that line is removed, because scenarios are
  first-party source
  ([section 20.5](../../20-enforcement.md#205-zero-comment-rule-cmt-01)).

## Architecture scenarios

- **A1.** Given the commit under test, when the CMT-01 commands are read, then
  `make check-fast` and the Buildkite step run the same pinned tag, and the
  only CMT-01 part in `tools/repo` is the language check
  ([section 20.5](../../20-enforcement.md#205-zero-comment-rule-cmt-01)).
- **A2.** Given `.gitattributes`, when its marked paths are compared with
  the repository, then each `linguist-generated` path is a file GEN-01
  regenerates, and each `linguist-vendored` path is third-party source that
  keeps its upstream license.

## Seeded deviations

On disposable branches:

- Read the working tree instead of the index: B3 fails.
- Skip files of a language the shared check does not read: B6 fails.
- Set `soft_fail` on the comments step: B7 fails.
- Mark a first-party module path `linguist-vendored`: A2 fails.
- Pin a tag whose check does not read Gherkin: B9 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B9, A1, A2 and the deviations above.
