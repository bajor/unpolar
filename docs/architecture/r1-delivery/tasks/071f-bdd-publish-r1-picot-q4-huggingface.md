---
id: "071f-bdd"
trail: I
repository: github.com/bajor/unpolar-post-training
depends_on: []
verifies: "071f"
status: Merged
merged_into: "071f"
---
# 071f-bdd. Behavioral spec for 071f: Publish qualified R1 `pico-t` on public Hugging Face

**[inline behavioral spec]** Implement the `B*`/`A*` behavioral tests directly
inside card `071f`'s PR under the [inline test protocol](../bdd-follow-ups.md).

## Behavior checks

Every behavioral check carries `@task-071f`; B1–B3 also carry
`@REQ-OPEN-SOURCE`, `@REQ-COMMERCIAL-USE`, and `@REQ-ONE-TRAINING`.

- **B1.** Given a qualified `071e` manifest and matching local files against a
  fake Hugging Face API on macOS, when `ops/publish-hf` runs, then it renders a
  model card containing Apache-2.0 license, `NOTICE`, `Remek/basal-omni-pico`
  (`f5984597`) + `Qwen3.5-0.8B-Base` attribution, `071b`/`071e` metrics, and
  SHA-256 digests, uploads the files, tags an immutable revision, and passes
  anonymous download verification.
- **B2.** Given (a) a 1-byte tampered GGUF, (b) an unlisted file, (c) a missing
  license/attribution section in the card, or (d) execution on a non-macOS host
  (e.g. Linux pod), when `ops/publish-hf` runs, then it fails before issuing
  any upload request.
- **B3.** Given a real published R1 revision on Hugging Face, anonymous HTTPS
  fetch without any bearer token returns HTTP 200 and byte-identical SHA-256
  digests for every bundled file.

## Architecture checks

- **A1.** Zero write tokens appear in logs, fixtures, or git (`HYG-01`), and
  zero model weight binaries enter git.

## Seeded deviations

- Tamper 1 byte of the GGUF or strip `Qwen3.5-0.8B-Base` attribution from the
  generated card: **B2** fails before upload.
- Simulate `sys.platform == "linux"` in `ops/publish-hf`: **B2** fails before
  upload.

## Acceptance

All `B1`–`B3`, `A1`, and seeded deviations pass under `make check`, and the
public Hugging Face URL + immutable revision SHA are verified anonymously.
