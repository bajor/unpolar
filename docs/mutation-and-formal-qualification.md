# Mutation (`MUT-01`) and Formal-Check (`FORM-01`) Tooling Qualification (Task 025)

Machine-readable companion record:
[docs/mutation-and-formal-qualification.json](mutation-and-formal-qualification.json).
Authoritative policies:
[section 27.4](architecture/27-functional-core-verification.md#274-mutation-testing-nightly--r2),
[section 23.3](architecture/23-feature-maps-and-formal-verification.md#233-formal-checks-form-01),
and the `MUT-01` and `FORM-01` rows of
[section 20.3](architecture/20-enforcement.md#203-gate-catalog).

Per [ADR-0064](architecture/adr/0064-architecture-review-hardening.md), both
`MUT-01` and the R1 `FORM-01` TLC toolchain canary run in `.github/workflows/nightly.yml`
(stage `N`) and do not block R1 Stage-B PR merges in `.github/workflows/ci.yml`.
To preserve that PR boundary, `tools/repo/tests/test_025_mutation_and_formal_tooling.py`
runs strictly offline deterministic evaluator, contract, pin-parity, `GEN-01`
nightly-drift, and disposable-copy seeded-deviation checks during `make check-fast-portable`
with zero network downloads or mutation-worker timing sensitivity; live pinned
Stryker, Muter, and TLC execution runs in `nightly.yml` (and locally via
`make module-mutation` / `make check-formal-canary`). Training-language mutation
(`mutmut` / Python) is omitted in R1 because no training feature exists in R1 (`ADR-0055`).

## 1. Pinned Tool Versions (`A1`)

All tool versions match [tools/repo/toolchain.json](../tools/repo/toolchain.json),
[package.json](../package.json), [pnpm-lock.yaml](../pnpm-lock.yaml), and
[licenses.yaml](../licenses.yaml):

| Gate | Tool | Pinned Version | Verification / Lock | License | Stage (R1) |
|---|---|---|---|---|---|
| `MUT-01` (TS) | `@stryker-mutator/{core,vitest-runner,typescript-checker}` | `10.2.0` | `pnpm-lock.yaml` + `toolchain.json` | `Apache-2.0` | `N` |
| `MUT-01` (Swift) | `muter` (macOS universal) | `17` | SHA-256 `77d8fd14...54210` in `toolchain.json` | `MIT` | `N` (`continue-on-error: true`) |
| `FORM-01` (TLC) | `tla2tools.jar` (TLC `2.19`) | `1.7.4` | SHA-256 `936a2620...050e88` in `toolchain.json` (matches vendored `statechart` skill) | `MIT` | `N` |
| `FORM-01` (JRE) | Eclipse Temurin OpenJDK 21 JRE | `21.0.13.1+2` | Per-platform SHA-256 in `toolchain.json` | `GPL-2.0-only WITH Classpath-exception-2.0` (`unmodified_external_tool_runtime`, never shipped) | `N` |

## 2. Qualification Findings and Real Tool Limits

### 2.1 TypeScript `MUT-01` — StrykerJS `10.2.0` (**Qualified**)

- **Registered nightly targets:**
  1. `make module-mutation MODULE=shared-contracts LANG=typescript`
     (`shared/contracts/ts/src/schemaVersion.ts`): `31` killed, `4` survived,
     `1` no coverage, `23` `CompileError` (`invalid`, excluded from killed),
     `0` timeouts, `0` runtime errors (`36` valid executed, `86.11%`).
     Replay artifacts: `build/mutation/shared-contracts-typescript-{stryker,summary}.json`.
  2. `make module-mutation MODULE=platform-web-extension LANG=typescript`
     (`platform/web-extension/src/background/revealLru.ts`): `18` killed,
     `11` survived, `3` no coverage, `23` `CompileError` (`invalid`, excluded
     from killed), `0` timeouts, `0` runtime errors (`32` valid executed, `56.25%`).
     Replay artifacts: `build/mutation/platform-web-extension-typescript-{stryker,summary}.json`.
- **Observed tool limits handled by `tools/repo/mutation.py`:**
  1. Under `pnpm` strict isolation, Stryker requires an explicit `plugins` list
     (`@stryker-mutator/vitest-runner`, `@stryker-mutator/typescript-checker`) and
     `ignorePatterns` excluding `.build`/`.venv`/`.git` so Swift build symlinks do
     not cause `ENOTSUP` sandbox copy failures.
  2. Stryker's default score counts `Timeout` as detected and exits `0` (verified on
     a loop timeout probe: `3` killed, `2` timeout, `1` compile error, raw exit `0`).
     `tools/repo/mutation.py` evaluates Stryker's JSON report strictly per section 27.4,
     unlinks stale reports before each run, kills the entire worker process group on
     wall-clock timeout, and fails closed whenever `timeout > 0`, `runtime_error > 0`,
     or `valid_executed == 0`.

### 2.2 Swift `MUT-01` — Muter `17` (**Partially Qualified; Nightly Advisory**)

- **Swift toolchain:** `Apple Swift 6.3.3` with native Swift Testing (`@Test`).
  Live Swift `muter` execution runs on macOS (`nightly-mutation-swift` on `macos-26`
  and local macOS runs) and fails closed on Linux rather than passing as a stub.
- **Registered nightly targets (passing clean signal):**
  1. `make module-mutation MODULE=shared-contracts LANG=swift`
     (`shared/contracts/swift/Sources/ContractSchemaVersion.swift`): `6` killed
     (`failed`), `1` survived (`passed`), `0` invalid, `0` timeouts, `0` runtime
     errors (`7` valid executed, `85.71%`).
  2. `make module-mutation MODULE=consent LANG=swift`
     (`features/consent/swift/Domain/ConsentRecord.swift`): `7` killed (`failed`),
     `1` survived (`passed`), `0` invalid, `0` timeouts, `0` runtime errors
     (`8` valid executed, `87.5%`).
- **Observed domain limits (`features/consent/swift/Domain/AgreementState.swift` and compile-invalid probe):**
  1. **Compile-invalid mutants abort baseline build:** `muter 17` injects mutant
     schemata (`__SwiftMutator.environment[...]`) into source files before the
     baseline test run. On a compile-invalid mutant (`OnlyGreaterThan` lacking `<`),
     Muter aborts baseline compilation (`exit 255`, no JSON report) — never counting
     it as killed.
  2. **`runtimeError` kill-count inflation and exit `0` on timeout:** On
     `AgreementState.swift` (`33` mutants: `23` `failed`, `7` `passed`, `2`
     `runtimeError`, `1` `timeout`), Muter's own summary counted `runtimeError` as
     killed (`25/33`) and exited `0` despite the timeout. `tools/repo/mutation.py`
     ignores Muter's summary total, counts only `failed` as killed, treats
     `buildError` as `invalid`, and fails closed on any `timeout > 0` or
     `runtimeError > 0`.
  3. **Policy outcome:** `nightly-mutation-swift` stays registered in
     `.github/workflows/nightly.yml` with `continue-on-error: true` (matching
     `ADR-0064`, `docs/architecture/specs/nightly.example.yml`, and `025-bdd` B1)
     until Muter handles per-mutant compile isolation and Swift 6 domain loops
     without baseline aborts or unresolved worker traps.

### 2.3 Formal Canary `FORM-01` — TLC `2.19` (`tla2tools.jar 1.7.4`) (**Qualified**)

- **Command:** `make check-formal-canary`
- **Replay artifact:** `build/formal/formal-canary-summary.json`
- **Pinned deterministic flags:** `-workers 1 -fp 0 -lncheck final` (matching
  `.agents/skills/statechart/scripts/run.ts`).
- **Proof bounds (parsed directly from `BoundedGateCanary.cfg`):** `MaxRev = 2`,
  hard wall-clock timeout `120s` per model, download socket timeout `60s`.
- **Observed canary outcomes (`2026-12-27`):**
  1. `tools/repo/formal/BoundedGateCanary.tla`: **PASS** (`5` states generated,
     `3` distinct states, search depth `3`, exit `0`).
  2. `tools/repo/formal/BoundedGateViolationCanary.tla`: **COUNTEREXAMPLE**
     (`exit 12`, violated invariant `AuthRequiresActive`, 3-state counterexample trace;
     also verified with vendored `.agents/skills/statechart/scripts/statechart.ts`).
  3. `tools/repo/formal/ZeroStatesCanary.tla`: **REJECTED** (`0` states generated,
     `0` distinct states). Raw TLC exits `0` on an unsatisfiable `Init`;
     `tools/repo/formal_check.py` fails closed with `status: zero_states`.
- Full production `FORM-01` models (`EngineSessionIsolation.tla` in R2 `FV-03` and
  `ByomJetsamProbe.tla` / `ModelActivationRollback.tla` in R4 `FV-04` / `077`)
  activate in their scheduled releases without custom checkers or runners.

## 3. Nightly Selection and `GEN-01` Enforcement (`B5`)

`tools/repo gen-steps` generates `nightly-formal-canary`, `nightly-mutation-ts`,
and `nightly-mutation-swift` into `.github/workflows/nightly.yml` while keeping
`.github/workflows/ci.yml` free of `MUT-01` and `FORM-01` jobs (`ADR-0064`).
Dropping any registered nightly canary job or step causes `make check-steps`
(`GEN-01`) to fail naming the missing job or step that fresh generation emits.
