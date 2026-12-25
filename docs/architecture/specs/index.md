# Machine-readable design examples

**[design choice, 2026-12-06 UTC; amended 2026-12-21 UTC and 2026-12-24 UTC]**
`modules.example.yaml` is the R3 registry shape, including compliant custom
dense model import and imported site documents
([ADR-0071](../adr/0071-r2-custom-model-import-and-free-local-collection-export.md),
[ADR-0084](../adr/0084-r2-engine-first-type-design-and-hardening.md)).
No release has a collection, sync, export, billing or Premium module
([ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).

These files show the shape of product-repository configuration. They are not
deployed. `null` values are filled by the bootstrap PRs in
[section 25](../25-roadmap.md).
The registry shows R3; `ci.example.yml`, `nightly.example.yml` and
`release.example.yml` declare `UNPOLAR_RELEASE: R1` (while `modules.example.yaml`
shows the R3 module closure). REL-01 requires generated steps and imports
to match `target_release` and `target_tier`, and rejects copying full-target
examples unchanged into R1 or R2.

- [Executable R1 delivery contract](r1-delivery-contract.yaml): task `001`
  machine-readable mapping of R1 core and Group I obligations, excluded later
  obligations, bootstrap gate introduction prerequisites, selection policy, and
  R1 UI defaults (companion prose in
  [r1-delivery-contract.md](../r1-delivery/r1-delivery-contract.md)).
- [Authoritative consent and site-state freshness contract](state-freshness-contract.yaml):
  task `003` machine-readable reconciliation of authorization/revision ownership,
  lifecycle refresh mechanisms, disablement/withdrawal interleavings, separated
  extraction vs inference/dimming vs durable-write gates, aligned `SITE-01` /
  `LEGAL-01` / `PERF-06` message counts, and unverified task `023` Safari
  assumptions (companion prose in
  [section 6](../06-plugin-architecture.md#activation-on-a-page) and
  [section 7](../07-module-catalog-contracts.md#state-machines-and-side-effect-authority)).
- [Local device-lab and `devicectl` readiness record](device-lab-readiness.yaml):
  task `017a` privacy-safe local floor-device readiness (`floor-mobile`,
  `floor-mac`), shared OS lockfile canary, written Safari/Power Profiler manual
  procedures, and `017b`/`017c` CI runner delegations (companion runbook in
  [device-lab-readiness.md](../r1-delivery/device-lab-readiness.md)).
- [Module registry](modules.example.yaml): section 5.4.
- [Generated GitHub Actions CI workflow](ci.example.yml): section 24; passes
  YAML and `actionlint` validation.
- [Nightly workflow](nightly.example.yml), [release workflow](release.example.yml)
  and [model-artifact workflow](model-artifact.example.yml): section 24.1;
  each passes YAML and `actionlint` validation.
- [Sites repository GitHub Actions workflow](sites-ci.example.yml): section 20.9 and section 24; passes YAML and `actionlint` validation.
- [Site plugin manifest](plugin.example.json) and [generated site catalog](site-catalog.example.json): R1 bundled `plugin.json` (in `github.com/bajor/unpolar-sites`, `plugins/<id>/plugin.json`) and generated `shared/contracts/sites/catalog.json` (in `github.com/bajor/unpolar`, `GEN-01`) shapes, [section 6](../06-plugin-architecture.md#site-plugins).
- [Site document](site-document.example.json): the shape a user pastes to
  import a site in R3+, [section 6](../06-plugin-architecture.md#the-site-document).
  The app decodes it strictly, so a real document carries no other key. In R3+,
  the machine-readable format, validator, engine, `documents/`, and conformance
  fixtures are added to `github.com/bajor/unpolar-sites`
  ([ADR-0038](../adr/0038-site-plugins-repository.md),
  [ADR-0055](../adr/0055-inference-only-until-dss-2027.md),
  [ADR-0068](../adr/0068-sites-repository-in-r1-and-github-releases.md)).
- [Skills lock](skills.lock.example.json): section 21.
- [Performance budgets and caps](budgets.example.yaml): section 29.3; the
  product's peak handler footprint caps and budgets.
- [Decision profiles](decision-profiles.example.yaml): `contract/profiles.yaml`
  of `github.com/bajor/unpolar-inference`, sections 29.3, 29.4 and 30.2; the model
  artifact caps, runtime envelopes, engine ledger and engine peaks
  ([ADR-0037](../adr/0037-inference-repository.md)).
- [R2 modular engine build configurator](engine-build-config.example.yaml):
  declarative R2 target-profile build manifest (`ios-decision`, `macos-decision`,
  `macos-cpu-ref`, `windows-cuda`, `linux-cuda`) specifying pluggable backend
  adapters, selectable tokenizer engines, Single Vocab Ownership, iOS embedded
  Rust profile rules, 3-tier tokenizer compatibility checks, and `forbidden_links`
  verification (`BUILD-01`, `TOK-02`, [ADR-0074](../adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md); R2 only, not used in R1).
- [R2 engine configuration matrix](engine-perf-matrix.example.yaml): the device
  pool and every supported engine configuration (profile, backend, tokenizer,
  model, device), each measured against its own baseline (`PERF-13`,
  [ADR-0076](../adr/0076-r2-engine-platforms-and-per-configuration-performance-matrix.md);
  R2 only, not used in R1).
- [R2 hardware TCB residual contract](hardware-tcb.example.yaml):
  `contract/hardware-tcb.yaml` of `github.com/bajor/unpolar-inference`,
  separating deterministic Static Arena memory (validated by `verify_plan`)
  from calibrated OS, driver, and upstream `ggml` kernel residuals enforced
  by blocking gate `TCB-01` ([ADR-0080](../adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md);
  R2 only, not used in R1).
- [Memory ledger](memory-ledger.example.yaml): section 29.4; the product's
  entries plus the pinned engine's, at most each profile's cap in MiB ([ADR-0072](../adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)).
- [`pico-t` quantization and Polish vocabulary benchmark schema](picot-benchmark-golden.schema.json):
  card `071b` bilingual PL/EN golden evaluation record and exported JSON/Markdown
  report contract (`Q8_0` vs `Q5_K_M` vs `Q4_K_M`, [ADR-0072](../adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)).
- [License register entries](licenses.example.yaml): section 14; read by LIC-01.
- [Signed release JSON Schema](secure-delivery.schema.json):
  normative version 1 release wire shape; protocol and semantic checks in
  [section 32.4](../32-secure-training-model-delivery.md#324-signed-release-and-trust).
  The `release` definition belongs to the model import contract, which the
  inference repository publishes. The dataset, snapshot and export shapes were
  removed with collection
  ([ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).
  `model-artifact.example.yml` above is a pipeline, not an artifact manifest.
