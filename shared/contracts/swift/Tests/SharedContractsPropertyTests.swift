import PropertyBased
import SharedContracts
import Testing

@Suite("SharedContracts value invariants @task-017 @entry-shared-contracts-20261220-01")
struct SharedContractsPropertyTests {
    @Test("ContractSchemaVersion canonicalString round-trips for all valid semantic versions")
    func contractSchemaVersionRoundTrips() async throws {
        let sampleCount = try PropertyTestBudget.sampleCount()
        let versionGen = zip(
            Gen.int(in: 1...50),
            Gen.int(in: 0...100),
            Gen.int(in: 0...100)
        )
        await propertyCheck(count: sampleCount, input: versionGen) { major, minor, patch in
            let version = try ContractSchemaVersion(major: major, minor: minor, patch: patch)
            let reparsed = try ContractSchemaVersion.parse(version.canonicalString)
            #expect(reparsed == version)
            #expect(reparsed.canonicalString == "\(major).\(minor).\(patch)")
        }
    }

    @Test("ContractSchemaVersion rejects non-positive major or negative components")
    func contractSchemaVersionRejectsInvalidComponents() async throws {
        let sampleCount = try PropertyTestBudget.sampleCount()
        let invalidMajorGen = zip(
            Gen.int(in: -50...0),
            Gen.int(in: 0...50),
            Gen.int(in: 0...50)
        )
        await propertyCheck(count: sampleCount, input: invalidMajorGen) { major, minor, patch in
            #expect(throws: ContractSchemaVersionError.nonPositiveMajor) {
                _ = try ContractSchemaVersion(major: major, minor: minor, patch: patch)
            }
        }
    }

    @Test("BoundedText enforces trimming, byte limit, and idempotent construction")
    func boundedTextEnforcesByteLimitAndIdempotence() async throws {
        let sampleCount = try PropertyTestBudget.sampleCount()
        let textGen = Gen.letterOrNumber.string(of: 0...40)
        let paddingGen = Gen.element(of: ["", " ", "\t", "\n", "  \n "])
        let limitGen = Gen.int(in: 1...32)
        let inputGen = zip(paddingGen, textGen, paddingGen, limitGen)

        await propertyCheck(count: sampleCount, input: inputGen) { leading, core, trailing, limit in
            let raw = (leading ?? "") + core + (trailing ?? "")
            let expectedByteCount = core.utf8.count
            if expectedByteCount == 0 {
                #expect(throws: BoundedTextError.empty) {
                    _ = try BoundedText(raw, maxUTF8Bytes: limit)
                }
            } else if expectedByteCount > limit {
                #expect(
                    throws: BoundedTextError.exceedsUTF8ByteLimit(
                        actual: expectedByteCount,
                        limit: limit
                    )
                ) {
                    _ = try BoundedText(raw, maxUTF8Bytes: limit)
                }
            } else {
                let bounded = try BoundedText(raw, maxUTF8Bytes: limit)
                #expect(bounded.value == core)
                #expect(bounded.utf8ByteCount <= limit)
                let reparsed = try BoundedText(bounded.value, maxUTF8Bytes: limit)
                #expect(reparsed == bounded)
            }
        }
    }

    @Test("PropertyTestBudget expands sample count for nightly runs and rejects unknown budgets")
    func propertyTestBudgetExpandsForNightly() throws {
        #expect(try PropertyTestBudget.sampleCount(environment: [:]) == 100)
        #expect(try PropertyTestBudget.sampleCount(environment: ["PROP_BUDGET": "pr"]) == 100)
        #expect(try PropertyTestBudget.sampleCount(environment: ["PROP_BUDGET": "nightly"]) == 1000)
        #expect(throws: PropertyTestBudgetError.unsupportedBudget("invalid")) {
            _ = try PropertyTestBudget.sampleCount(environment: ["PROP_BUDGET": "invalid"])
        }
    }
}
