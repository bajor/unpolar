# `verify-unpolar` Feature Map

Maintained user-facing verification map for `github.com/bajor/unpolar`. Every
shipped capability has a dedicated feature file below; later R1 cards add their
feature files here when delivered (finalized in task `061`).

| Feature | Status | Verification Entry Point | File |
|---|---|---|---|
| Inert launch and absent-consent state | Active (`018`, `022`) | `make apple-smoke` (`SMK-01`) | [inert-launch-and-consent.md](inert-launch-and-consent.md) |
| Typed `CON-01` native bridge and Safari fixture route | Active (`020a`, `021`, `022`) | `make apple-test` (`APL-01`) & `make apple-smoke` (`SMK-01`) | [native-bridge-and-safari-fixture.md](native-bridge-and-safari-fixture.md) |
| Consent acceptance and withdrawal | `not_yet_built` (`032`, `041`) | Pending card delivery | — |
| Site controls (`x`, `instagram`) | `not_yet_built` (`037`, `042`) | Pending card delivery | — |
| Filter editor and Try it | `not_yet_built` (`073`, `074`) | Pending card delivery | — |
| Bundled platform default models (`MODEL-02`) | Active (`071a`) | `make fetch-models`, `make model-size-built`, `make apple-test` | [bundled-default-models.md](bundled-default-models.md) |
| Local on-device inference (`DecisionKit`) | `not_yet_built` (`072a`, `075`) | Pending card delivery | — |
