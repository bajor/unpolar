---
id: "063"
trail: H
repository: github.com/bajor/unpolar
depends_on: ["062a", "P17", "071g", "082a"]
status: Planned
---
# 063. Add R1 release-scope validation to the delivery pipelines

**[design choice]** All release evidence must describe the same verified payload.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Release payload](../../24-github-actions-automation.md#241-workflows)
- [Native archive verification](../../22-apple-verification.md#225-release-evidence-and-acceptance)
- [REL-01 scope](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Extend task P17's sealed delivery payloads (`unpolar-ios-delivery` and
   `unpolar-macos-delivery`, invoking `.github/workflows/release.yml` per platform,
   using `tools/repo release-payload fetch --component <name>` / `--manifest-only`
   to avoid multi-gigabyte duplicate GGUF downloads) with
   `target_release: R1`, `make release-verify` (enforcing `REL-01` and
   `BUDGET-04` bounds), `tools/repo check-release`
   (`REL-01`), `make check-security MODE=r1-release PAYLOAD=...` (`SEC-01`,
   automatically inspecting the sealed archive's entitlements for zero
   iCloud/CloudKit and zero `com.apple.security.network.client` plus zero
   diagnostic leaks), `make check-device-caps` (`DEV-01`),
   `make check-conformance` (`DEC-01`), `make model-size-built` (`MODEL-02`
   wired into release pipelines here after `071a`), `make check-apple-submission`
   (`APP-01`), `make legal-verify` (`LEGAL-01`), `make check-website` (`WEB-01`),
   `make check-licenses MODE=release` (`LIC-01`), `make check-models MODE=release`
   (`MODEL-04`, `MODEL-08`, `DEC-02`, `BUDGET-03`, `TOK-01`),
   `make check-artifact PROFILE=<ios-decision|macos-decision> PAYLOAD=build/release`
   (`MODEL-05`, routing `ios-decision` through `decisions-reference` on
   `macos-26` and `macos-decision` on `device-lab` `floor-mac`),
   `tools/repo check-pins --mode=release` (covering both `DecisionKit` and
   `@unpolar/sites`), plus `@release`
   `BDD-01` verification in `release-verify` (matching
   `docs/specs/release.example.yml`). Do not build a second release
   pipeline or rebuild a payload.
2. Select the complete R1 release cases, measured budgets and required device rows,
   including human approval blocks. Do not copy full-R2 model/training steps.
3. Inspect actual packaged modules, resources and entitlements for forbidden
   `feedback-collection`, `device-sync`, `training-export`, CloudKit/iCloud
   (`@REQ-CONFIG-SYNC`), training and Premium dependencies, verify
   `"optional_host_permissions": ["https://*/*"]` (exact single entry) and
   `SITE-02`/`URL-01` checks ([ADR-0098](../../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)),
   and reject any model asset other than the platform's single
   scheduled prebuilt default (`@REQ-MODEL-CHOICE`) in
   `UnpolarBundledModel.framework` (`MODEL-02`, `REL-01`, `SITE-01`,
   [ADR-0034](../../adr/0034-inference-ships-in-r1.md),
   [ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
   [ADR-0064](../../adr/0064-architecture-review-hardening.md),
   [ADR-0077](../../adr/0077-r1-post-training-repo-bf16-q4-quantization-and-hf-publication.md)
   for the qualified 4-bit iOS `pico-t` bundled from public Hugging Face via `071g`).
   Require both `x` and `instagram` in the generated catalog and sealed
   extension, built from the pinned `github.com/bajor/unpolar-sites`
   release (`@unpolar/sites`, `ADR-0062`, `ADR-0068`) with zero local
   `features/content-filtering/sites/` directory (`REL-01`). A
   shortened registry must not let either plugin or another mandatory R1
   capability disappear from release coverage.
4. Revalidate FREE-01/OSS-01 against actual dependencies/build inputs, PKG-01
   approval for dependency changes, and task 020a's fixture-host/resource exclusion
   against the sealed payload. Require task 017c's isolated signing-worker readiness.
   Refresh that worker, toolchain and signing-route evidence for this exact
   candidate; early inventory alone cannot satisfy the release prerequisite.
5. Run PERF-09's applicable release cases and Stage-R device benchmarks from
   `079` (`make perf-engine`, `make perf-scroll`, `make perf-sustained`, and
   `make check-filter-latency` covering `PERF-01`, `PERF-02`, `PERF-09`,
   `PERF-10`) against the sealed candidate and validate
   physical comparison identities, extending `make perf-summary` (from `079`)
   with `TIER=release TARGET=... PAYLOAD=build/release` to verify every row's
   sealed payload digest and fail on mismatch or missing required platform row
   (`063-bdd` B2). Do not reuse task 020a's differently configured
   test build as evidence for the release binary.

## Verification and evidence

Validate changed GitHub Actions workflow YAML officially, then seed a mismatched payload/result,
missing R1 case and forbidden future dependency. Prove each fails. Confirm
`P17`'s verified archive/device-lab/TestFlight export identity parity holds on
this release candidate before accepting result reuse.

## Stop conditions

Do not bypass signing access, mix evidence from another build, count a rebuild as
the same payload or use a second upload route to evade a failed gate.

## Acceptance

Release validation is bound to one immutable R1 payload and rejects mismatched,
incomplete or out-of-scope candidates before external TestFlight beta publication
is authorized ([ADR-0069](../../adr/0069-r1-testflight-beta-and-website-invitations.md)).
