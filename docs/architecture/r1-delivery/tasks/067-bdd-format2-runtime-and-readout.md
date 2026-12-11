---
id: "067-bdd"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: []
verifies: "067"
status: Merged
merged_into: "067"
---
# 067-bdd. Behavioral spec for 067: Format-2 runtime and readout

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `067` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `067`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that the
merged task [067](067-format2-runtime-and-readout.md) renders basal's
prompts token for token and gives basal's answers, proven against basal's
own renderer and `basal-selfcheck`, under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 067](067-format2-runtime-and-readout.md) and the sources its Read
  first lists

## Behavior checks

Every behavioral check carries `@task-067`; B1 to B4 also carry `@REQ-BASAL-MODELS`,
and B2 carries `@REQ-RUNTIME-PROMPTS`.

- **B1.** Given each vendored DEC-01 golden prompt, when `BasalRuntime`
  renders the same request with that model's files, then its prompt string
  and token IDs equal the golden rendering exactly.
- **B2.** Given a state, a question and an answer that each hold a
  special-token string, when the request is rendered, then it yields only
  ordinary tokens after the zero-width-space neutralization, and it equals
  basal's rendering of the same request.
- **B3.** Given Polish text in NFD, and a request in each language, when each
  is rendered, then it equals its vendored golden case.
- **B4.** Given `decisions serve` running with the shipped pico reference on
  the floor Mac, when the unmodified `basal-selfcheck` at the pinned tag runs
  against it, then it passes with its default gate (`@device`).
- **B5.** Given a model whose option code is not a single token of its
  tokenizer, when `BasalRuntime` loads it, then the load is refused with that
  reason.
- **B6.** Given a dense non-EN/PL Unicode input whose tokenized length exceeds
  the active profile's `n_ctx` while staying within character caps, when the
  runtime renders the prompt for evaluation, then deterministic token-budget
  capping truncates state tokens inside `BUDGET-04`/`DEC-02` bounds without
  exceeding `n_ctx` (`@integration`).

## Architecture checks

- **A1.** Given the golden files under `contract/basal-format2/`, when they
  are compared with the output of basal's own renderer at the pinned tag,
  then they are identical, so no golden file was adjusted to the
  implementation.
- **A2.** Given `decisions serve` started with a tiny fixture model, when its
  listening sockets and routes are listed, then it listens only on
  `127.0.0.1` and serves only `GET /v1/models` and `POST /v1/systemone`
  (REQ-LOCAL-INFERENCE).

## Seeded deviations

On disposable branches:

- Drop the zero-width-space neutralization: B2 fails.
- Disable deterministic token-budget capping on dense non-EN/PL Unicode: B6
  fails.
- Edit one golden prompt to match the runtime's output: A1 fails.
- Bind `decisions serve` to every network interface: A2 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B6, A1, A2 and the deviations above.
