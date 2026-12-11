---
id: "011-bdd"
trail: B
repository: github.com/bajor/unpolar
depends_on: []
verifies: "011"
status: Merged
merged_into: "011"
---
# 011-bdd. Behavioral spec for 011: Hygiene and licensing

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `011` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `011`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that the
merged task [011](011-hygiene-and-licensing.md) rejects secrets, model
weights, datasets and unapproved inputs, and works without any model or
training dependency, under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 011](011-hygiene-and-licensing.md) and the sources its Read first
  lists

## Behavior checks

Every behavioral check carries `@task-011`; B3 and B4 also carry
`@REQ-COMMERCIAL-USE`. Every secret in a fixture is fake.

- **B1.** Given a staged credential-shaped fake secret, when
  `make check-fast` runs, then HYG-01 fails naming the file.
- **B2.** Given a committed model-weight file and a dataset file, when
  `make check-fast` runs, then HYG-01 fails naming each file.
- **B3.** Given an adopted tool with no `licenses.yaml` entry, and another
  whose entry has an unknown or excluded status, when LIC-01 runs, then each
  fails naming the input.
- **B4.** Given an entry that holds only a license field and a public URL,
  when LIC-01 runs, then the input is not counted as approved for commercial
  use.
- **B5.** Given the clean repository on a machine with no model or training
  dependency installed, when the hygiene and license checks run, then they
  pass.

## Architecture checks

- **A1.** Given the hygiene check, when it runs locally and in the GitHub Actions
  build, then both run the checks of the same approved shared-plugin tag,
  recorded with its revision.
- **A2.** Given a diff that edits `licenses.yaml`, when the protected-path
  policy check runs on it, then it reports the register as protected
  ([section 20.4](../../20-enforcement.md#204-protected-paths)).
- **A3.** Given `licenses.yaml` and the root dependency lockfiles, when
  `tools/repo gen-acknowledgements` runs, then generated Acknowledgements
  match every approved dependency notice and fail on a missing or unattributed
  entry (`GEN-01`).

## Seeded deviations

On disposable branches:

- Exempt a model-weight file extension: B2 fails.
- Accept an unknown license status: B3 fails.
- Point the local hygiene check at another plugin tag than CI: A1 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1 to A3 and the deviations above.
