---
id: "077-bdd"
trail: I
repository: github.com/bajor/unpolar
depends_on: ["077"]
verifies: "077"
status: Deferred
---
# 077-bdd. Gherkin scenarios for 077: Model import, choice and rollback

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R2, which ships after R1 and before the owner's talk in June 2027 ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and does not run in R1.

**[user requirement, 2026-11-29 UTC]** Show with Gherkin scenarios that the
merged task [077](077-model-import-and-rollback.md) lets a user import,
choose, activate and roll back a model offline under the same checks as a
bundled artifact, and that a failed activation keeps the previous tuple,
under the [follow-up protocol](../bdd-follow-ups.md).

## Read first

- [Follow-up protocol](../bdd-follow-ups.md)
- [Task 077](077-model-import-and-rollback.md) and the sources its Read
  first lists

## Behavior scenarios

Every scenario carries `@task-077`; B1 and B2 also carry `@REQ-USER-MODELS`,
B3 `@REQ-MODEL-CHOICE`, and B4 and B5 `@REQ-MODEL-ATOMIC`.

- **B1.** Given a valid signed fixture model release in a file, when the
  user imports it offline, then it passes the pinned `ArtifactValidation`
  and can be activated (MODEL-03).
- **B2.** Given an unsigned, a tampered, an oversized, a wrong-profile and a
  non-basal fixture release, when each is imported, then each is refused
  with its reason and the active tuple is unchanged (MODEL-06).
- **B3.** Given a chosen Mac model and a chosen iPhone and iPad model, when
  the user changes one platform's model, then the other platform's choice is
  unchanged.
- **B4.** Given an activation interrupted once before and once after its
  commit, when the app restarts each time, then the first keeps the previous
  tuple active and usable, the second activates the new one, and no mixed
  tuple is ever active (FORM-01).
- **B5.** Given an activated imported model, when the user rolls back to the
  previous tuple, and then to the starting model, then each activates
  atomically on that device.
- **B6.** Given a release fetched from a URL, when it is downloaded, then the
  download follows section 32's rules, and a plaintext or untrusted source is
  refused (SEC-02, REQ-ENCRYPTED-TRANSIT).

## Architecture scenarios

- **A1.** Given an import, when it runs, then it needs no training CLI,
  producer report or project account, and it starts no training (REQ-FREE).
- **A2.** Given a fixture for each refusal reason of the pinned
  `ModelAdmission`, when each is imported, then the app reports that same
  reason, so it holds no validation of its own (MODEL-03).
- **A3.** Given a change under `features/model-management/trust/`, when the
  protected-path policy runs on it, then the build waits for a maintainer
  ([section 20.4](../../20-enforcement.md#204-protected-paths)).

## Seeded deviations

On disposable branches:

- Admit an unsigned release: B2 fails.
- Apply one platform's model change to both platforms: B3 fails.
- Overwrite the active version's tokenizer in place before the commit: B4 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B6, A1 to A3 and the deviations above.
