---
id: "071g"
trail: I
repository: github.com/bajor/unpolar
depends_on: ["071f", "071a", "072a", "079", "061b"]
status: Planned
---
# 071g. Switch iOS R1 bundle to qualified 4-bit `pico-t` from Hugging Face and link it on the website

**[user requirement, 2026-12-19 UTC; ADR-0077]** Update the product repository
and project website at the end of R1 so iOS/iPadOS ships the qualified,
pinned 4-bit `pico-t` (`Q4_K_M` + 40k trimmed vocabulary, or the `071e`
fallback) directly from its public Hugging Face revision (`071f`), verify
end-to-end 4-bit inference in the real iOS app and Safari extension, and link
the public Hugging Face model card on the website before sealed release
validation (`063`).

## Read first

- [Agent protocol](../agent-protocol.md)
- [ADR-0077](../../adr/0077-r1-post-training-repo-bf16-q4-quantization-and-hf-publication.md)
- [Task 071a](071a-fetch-and-bundle-default-models.md), [Task 071e](071e-ios-4bit-quant-and-runtime-qualification.md), [Task 071f](071f-publish-r1-picot-q4-huggingface.md), and [Task 079](079-inference-performance-qualification.md)
- [Task 061a](061a-project-website.md) and [Task 063](063-sealed-release-pipeline.md)

## Deliver

1. Pin the `071e` `DecisionKit` release tag in `Package.resolved` and update
   protected `perf/bundled-models.lock.json` (`POL-01`) in
   `github.com/bajor/unpolar` so:
   - `ios-decision` fetches the qualified 4-bit `pico-t` (`Q4_K_M` + trimmed
     vocabulary, tokenizer, derivation record, and calibration bundle) over
     public anonymous HTTPS from the immutable Hugging Face revision published
     in `071f` with exact SHA-256 verification;
   - `macos-decision` continues fetching stock `basal-omni-pico-Q8_0` from
     upstream `Remek/basal-omni-pico-GGUF` (`f13a8cd5`) +
     `Remek/basal-omni-pico` (`f5984597`).
2. Update `licenses.yaml` (`LIC-01`), regenerate packaged Acknowledgements via
   `tools/repo gen-acknowledgements`, verify `UnpolarBundledModel.framework`
   and `make model-size-built` (`MODEL-02`: iOS archive carries only the single
   4-bit `pico-t` `<= 572 MiB`, macOS archive carries only `pico Q8_0`
   `<= 858 MiB`, zero `.appex/Frameworks` nesting `ITMS-90206`, zero copies to
   App Group), and verify `decisions check` passes against the updated bundle.
3. Re-run app-level physical verification on `floor-mobile` (`iPad Air M3`,
   `079` scroll + sustained engine check, `PERF-01`/`PERF-02`/`PERF-09`/
   `PERF-10`) confirming that 4-bit `pico-t` inside the full iOS Safari
   extension stays within `<= 124 MiB` peak (`< 115 MiB` admitted >= 8 GB mobile floor real-load gate),
   `<= 5,000 ms` sustained `p95`, and zero fail-open regressions on X and
   Instagram, and record the before/after (`Q8_0` vs `Q4_K_M`) delta in the
   performance report (`PERF-12`, `github.com/bajor/unpolar-performance`).
4. Update the project website generation (`061a`/`061d`, `WEB-01`) so the
   English and Polish licenses/models pages link both public Hugging Face
   repositories and their exact pinned revisions (upstream `Remek/basal-omni-pico-GGUF`
   for macOS and the `071f` public `pico-t` Hugging Face repository for iOS).

## Verification and evidence

- Inline behavioral tests (`071g-bdd`, `@task-071g`, `@REQ-MODEL-ATOMIC`,
  `@REQ-MODEL-CHOICE`, `@REQ-COMMERCIAL-USE`, `@REQ-EFFICIENCY`,
  `@REQ-OPEN-SOURCE`) under `make check`.
- `tools/repo fetch-artifact --from-lock perf/bundled-models.lock.json`
  anonymous fetch + SHA-256 verification, `make model-size-built`, physical
  `floor-mobile` `PERF-09` run log, and `make check-website` (`WEB-01`) pass.

## Stop conditions

Never commit GGUF weights to git (`HYG-01`), never bundle two models into one
platform archive (`MODEL-02`), and never ship a 4-bit artifact that failed
`071e`'s quality or device gates.

## Acceptance

The R1 iOS app bundles the qualified 4-bit `pico-t` from its immutable public
Hugging Face revision, passes `MODEL-02`, `LIC-01`, `WEB-01`, and physical
`floor-mobile` qualification, and unblocks final sealed release validation
(`063`).
