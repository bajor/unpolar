---
id: "080-bdd"
trail: J
repository: github.com/bajor/unpolar-sites
depends_on: ["080"]
verifies: "080"
status: Deferred
release: R5
---
# 080-bdd. Gherkin scenarios for 080: Site document format, validator and fixtures

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R5 (gated by `BYOM-01`, after R2 and the owner's June 2027 talk, or earlier if R2 finishes ahead of schedule; [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md)), and does not run in R1, R2 or R3.

**[user requirement, 2026-11-29 UTC]** Show with Gherkin scenarios that the
merged task [080](080-site-document-contract.md) defines the site document in
one versioned place, and that its validator accepts a document only when it
is completely valid and otherwise names the field and the limit that failed,
under the [follow-up protocol](../bdd-follow-ups.md). The scenarios run on
the runner that [036a-bdd](036a-bdd-sites-repository.md) qualified for this
repository, over the conformance fixtures and synthetic fixture pages,
without a browser.

## Read first

- [Follow-up protocol](../bdd-follow-ups.md)
- [Task 080](080-site-document-contract.md) and the sources its Read first lists
- [The site document](../../06-plugin-architecture.md#the-site-document)

## Behavior scenarios

Every scenario carries `@task-080` and `@REQ-IMPORTED-SITES`.

- **B1.** Given the valid example of the conformance fixtures, when the
  validator decodes it, then it accepts the document with no refusal.
- **B2.** Given each refusal fixture, when the validator decodes it, then it
  refuses the document naming exactly the field and the limit that the
  fixture names.
- **B3.** Given the machine-readable format, when its field limits and
  selector grammar rules are compared with the refusal fixtures, then every
  limit and every rule has at least one refusal fixture, and every fixture
  names a rule the format defines.
- **B4.** Given a document that carries a question, an answer, a threshold or
  prose beyond its name, when the validator decodes it, then it refuses the
  document, because the format defines no such field.
- **B5.** Given a document under `documents/` that fails validation, and
  another whose selectors extract no item from its fixture page, when the
  published-document check runs, then each fails naming the document and the
  reason.

## Architecture scenarios

- **A1.** Given the commit under test, when PURE-01 runs, then the validator
  imports no DOM, network, storage or clock API, so the same bytes always
  give the same result.
- **A2.** Given a document that the validator refuses, when the
  published-document check runs on it, then the check refuses it with the
  same field and limit, because it calls the validator rather than a second
  decoder.
- **A3.** Given a fixture diff that changes the format, a conformance fixture
  or a file under `documents/`, when the repository's protected-path check
  runs on it, then it reports each path as protected, so the build waits for
  a maintainer ([section 20.9](../../20-enforcement.md#209-the-sites-repository)).

## Seeded deviations

On disposable branches:

- Accept a `name` of 61 characters: B2 fails.
- Delete the refusal fixture of the selector length limit: B3 fails.
- Let the published-document check skip extraction: B5 fails.
- Give the published-document check its own lenient decoding: A2 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1 to A3 and the deviations above.
