---
id: "071g-bdd"
trail: I
repository: github.com/bajor/unpolar
depends_on: []
verifies: "071g"
status: Merged
merged_into: "071g"
---
# 071g-bdd. Behavioral spec for 071g: Bundle 4-bit `pico-t` from Hugging Face in iOS R1 app

**[inline behavioral spec]** Implement the `B*`/`A*` behavioral tests directly
inside card `071g`'s PR under the [inline test protocol](../bdd-follow-ups.md).

## Behavior checks

Every behavioral check carries `@task-071g`; B1–B3 also carry
`@REQ-MODEL-ATOMIC`, `@REQ-MODEL-CHOICE`, `@REQ-COMMERCIAL-USE`,
`@REQ-EFFICIENCY`, and `@REQ-OPEN-SOURCE`.

- **B1.** Given `perf/bundled-models.lock.json` pointing `ios-decision` at the
  immutable `071f` Hugging Face revision URL and SHA-256, when
  `tools/repo fetch-artifact` runs anonymously, then it downloads and verifies
  the 4-bit `pico-t` bundle and fails closed on any 1-byte SHA-256 mismatch or
  unapproved `licenses.yaml` row.
- **B2.** Given built iOS and macOS archives, when `make model-size-built` runs,
  then iOS bundles only the single 4-bit `pico-t` (`<= 572 MiB`), macOS bundles
  only `basal-omni-pico-Q8_0` (`<= 858 MiB`), zero frameworks nest inside
  `.appex/Frameworks`, and packaged Acknowledgements list both models and
  upstream attributions (`LIC-01`).
- **B3.** Given the generated EN and PL website pages, when `make check-website`
  (`WEB-01`) runs, then the licenses/models page lists the exact Hugging Face
  repository URL and pinned revision for both macOS `pico` and iOS 4-bit
  `pico-t`.
- **B4.** On physical `floor-mobile` (`@device`), the iOS Safari extension runs
  4-bit `pico-t` end-to-end on X and Instagram fixtures within `<= 124 MiB`
  peak and `<= 5,000 ms` sustained `p95` with zero fail-open regressions.

## Architecture checks

- **A1.** Zero GGUF weights enter git (`HYG-01`), zero training or
  collection dependencies enter the R1 app (`REL-01`), and `unpolar` does not
  depend on `unpolar-post-training` at build or runtime (`DEP-01`).

## Seeded deviations

- Tamper 1 byte of the fetched 4-bit GGUF or remove the Hugging Face link from
  the website licenses page: **B1** / **B3** fails.
- Leave both `pico-t-Q8_0` and `pico-t-Q4_K_M` inside the iOS archive: **B2**
  fails.

## Acceptance

All `B1`–`B4`, `A1`, and seeded deviations pass under `make check`, and physical
`floor-mobile` verification passes before `063`.
