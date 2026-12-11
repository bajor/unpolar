---
id: "O04"
trail: O
repository: github.com/bajor/unpolar-inference
depends_on: ["O01"]
status: Planned
week: "T08, 2027-01-25"
---
# O04. Account for the peak in the real handler, step by step

**Question.** Where do the `113.13 MB` (`33.4` handler on `floor-ipad`) /
`119.16 MB` (`floor-iphone` app) go in the Safari extension handler, and which
entries could give margin back?

## Read first

- [Section 29.4](../../29-device-performance.md#294-memory-ledger-and-weight-mapping): the `ADR-0064` ledger (`119.18 MB` engine ledger sum + `2.0 MB` `result-cache` = `121.18 MB` conservative mobile total, with `33.4` handler passing at `113.13 MB`)
- [Experiment 33.4](../../33-r1-experiments.md#334-the-engine-in-a-safari-extension-handler): `33.4` ran in `SafariWebExtensionHandler` on `floor-ipad` at `107.89 MiB` (`113.13 MB`) peak (`M-2026-12-09`)
- [`llama-memory-hybrid.cpp` at `b12110`](https://github.com/ggml-org/llama.cpp/blob/b12110/src/llama-memory-hybrid.cpp): the KV cache of 6 layers beside the recurrent state of 18

## Predict

The `ADR-0064` ledger's `steady` entries: recurrent state `40.4`, vocabulary
`14.7`, KV cache `12.6`, allocator `13.4`, compute buffer `9.9`, `ggml-blas`
scratch `26.9` (`steady` while model is loaded, freed on unload per
`M-2026-12-09`). Predict the production Swift handler delta against the
`M-2026-12-09` `33.4` C harness (`113.13 MB`) and `M-2026-11-27` app peak.

## Deliver

1. The footprint after each step in the handler (idle, tokenizer, model map,
   context, first micro-batch, end of the item) and the kernel peak, three
   fresh processes.
2. Each step matched to a ledger entry; any unexplained amount named as such.
3. A ranked list of entries by margin they could free, each with the card
   that would test it (O07, O10, O11).

## Acceptance

A record that either confirms the ledger within the noise threshold or
corrects it, with the corrections proposed for `contract/profiles.yaml`.
