---
id: "071c"
trail: I
repository: github.com/bajor/unpolar-post-training
depends_on: ["066a", "071b"]
owner_gate: true
status: Planned
---
# 071c. Create `github.com/bajor/unpolar-post-training` repository, contract pin, and RunPod runner

**[user requirement, 2026-12-19 UTC; ADR-0077]** Bring up the standalone
Apache-2.0 post-training repository in late R1 for weight-preserving operations
only (BF16 vocabulary trimming, single-step quantization on `runpod.com`, and
Mac-side Hugging Face publication), while keeping fine-tuning (`scrub`,
`train`, `measure`) out of R1 ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md),
[ADR-0077](../../adr/0077-r1-post-training-repo-bf16-q4-quantization-and-hf-publication.md)).

## Read first

- [Agent protocol](../agent-protocol.md)
- [ADR-0077](../../adr/0077-r1-post-training-repo-bf16-q4-quantization-and-hf-publication.md)
- [ADR-0036](../../adr/0036-separate-training-repository.md), [ADR-0050](../../adr/0050-runpod-training-and-device-tests.md), and [ADR-0070](../../adr/0070-github-hosting-and-github-actions-cicd.md)
- [Repository set](../../05-monorepo.md#51-repository-set)
- Its agent template, [agents/unpolar-post-training/AGENTS.md](../../../agents/unpolar-post-training/AGENTS.md)

## Deliver

1. With explicit owner authorization, create public Apache-2.0 repository
   `github.com/bajor/unpolar-post-training` (`rebase`-only, linear history,
   GitHub Actions CI `ci-gate`, GitHub Environment `protected-paths` with
   `tools/protected-paths.yaml`, `.github/CODEOWNERS`, and `policy-gate` /
   `policy-approval` jobs matching `POL-01`, Entire mirror + Trails on
   `gh/bajor`, matching [ADR-0070](../../adr/0070-github-hosting-and-github-actions-cicd.md)). Seed
   `LICENSE` (Apache-2.0), `NOTICE`, `AGENTS.md` (from
   `agents/unpolar-post-training/AGENTS.md`), `CLAUDE.md`, `Makefile`,
   `pyproject.toml` + `uv.lock` (`ruff`, `pyright` strict, `pytest`),
   protected `licenses.yaml` (`LIC-01`, listing `Remek/basal-omni-pico`
   `f5984597`, `Remek/basal-omni-pico-GGUF` `f13a8cd5`, and `llama.cpp`
   `b12110`), `skills.lock.json` (`simplicity-and-reuse`), `.githooks/`
   (`HYG-01` pinned to `github.com/bajor/github-workflows` `v1.0.0`), and
   pre-push `.agents/skills/verify-performance-sync/` (`--branch-safe`).
2. Add protected `model-import.lock.json` pinning the tagged
   `github.com/bajor/unpolar-inference` release (`VERSION` + contract tree
   hashes, `MODEL-08`) and a check verifying that `unpolar-post-training` never
   reimplements `DecisionKit` admission or benchmark gates (invoking
   `decisions check` / `decisions benchmark-quant` from the pinned inference
   tag).
3. Establish the canonical home of the author-written Apache-2.0 bilingual
   PL+EN evaluation dataset (`datasets/picot-golden-pl-en.jsonl`, `200–300`
   realistic posts with Polish diacritics, matching
   [picot-benchmark-golden.schema.json](../../specs/picot-benchmark-golden.schema.json))
   with SHA-256 verification against `071b`'s fixture so one authoritative
   dataset feeds both `071b` and `071e` (zero scraped text, zero user data,
   zero model weights in git `HYG-01`).
4. Implement the R1 `ops/runpod/` runner following
   [ADR-0050](../../adr/0050-runpod-training-and-device-tests.md) decisions 3–6:
   - Protected `ops/runpod/image.lock.json` pinning the exact Linux container
     digest holding pinned `llama.cpp` `b12110` (`convert_hf_to_gguf.py` +
     `llama-quantize`) and the Python post-training environment;
   - Explicit run manifest schema (`inputs`, `command`, `compute_type`,
     `budget_hours`, `expected_outputs`);
   - Allowlisted pod environment rejecting any Hugging Face write token or
     repository write credential before pod launch;
   - Guaranteed pod **termination** (never stop-only) on success, failure,
     budget overrun, or signal, plus append-only run-ledger rows (numbers and
     digests only, zero text/secrets);
   - Full unit tests against a fake RunPod HTTP API.
5. Keep R1 strictly free of fine-tuning: no `scrub`, `cluster`, `train`,
   `measure`, LoRA/SFT training loops, or user-export code enters the
   repository in R1 (`ADR-0055`, `ADR-0077`).

## Verification and evidence

- Inline behavioral tests (`071c-bdd`, `@task-071c`, `@REQ-OPEN-SOURCE`,
  `@REQ-COMMERCIAL-USE`, `@REQ-ONE-TRAINING`) executed via `make check`
  (`ruff`, `pyright`, `pytest`, `HYG-01`, `LIC-01`, `MODEL-08`).
- Green GitHub Actions `ci-gate` on `github.com/bajor/unpolar-post-training`
  `main`, Entire Trail enabled, and `verify_performance_sync.py --branch-safe`.

## Stop conditions

Do not create the GitHub repository without explicit owner authorization
(`owner_gate: true`). Never commit model weights (`HYG-01`), never allow write
credentials into pod environments, and never add fine-tuning commands in R1
(R6 extends `unpolar-post-training` with fine-tuning, ADR-0081 / ADR-0084).

## Acceptance

`github.com/bajor/unpolar-post-training` exists on GitHub with green CI,
locked `model-import.lock.json`, canonical Apache-2.0 PL+EN dataset, and
tested `ops/runpod/` runner ready for `071d`.
