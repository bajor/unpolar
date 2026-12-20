import PropertyBased
import SharedContracts
import Testing

@Suite("SharedContracts value invariants @task-017 @entry-shared-contracts-20261220-01")
struct SharedContractsPropertyTests {
    @Test("ContractSchemaVersion canonicalString round-trips and preserves total order")
    func contractSchemaVersionRoundTripsAndOrders() async throws {
        let sampleCount = try PropertyTestBudget.sampleCount()
        let versionGen = zip(
            Gen.int(in: 1...50),
            Gen.int(in: 0...100),
            Gen.int(in: 0...100)
        )
        await propertyCheck(count: sampleCount, input: zip(versionGen, versionGen)) { lhsRaw, rhsRaw in
            let lhs = try ContractSchemaVersion(major: lhsRaw.0, minor: lhsRaw.1, patch: lhsRaw.2)
            let rhs = try ContractSchemaVersion(major: rhsRaw.0, minor: rhsRaw.1, patch: rhsRaw.2)
            let reparsed = try ContractSchemaVersion.parse(lhs.canonicalString)
            #expect(reparsed == lhs)
            #expect(reparsed.canonicalString == "\(lhsRaw.0).\(lhsRaw.1).\(lhsRaw.2)")
            #expect((lhs < rhs) == (lhsRaw < rhsRaw))
            #expect(!(lhs < lhs))
        }
    }

    @Test("ContractSchemaVersion rejects non-positive major and negative minor or patch components")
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

        let negativeGen = zip(
            Gen.int(in: 1...50),
            Gen.int(in: -50 ... -1),
            Gen.int(in: 0...50),
            Gen.bool
        )
        await propertyCheck(count: sampleCount, input: negativeGen) { major, neg, good, negMinor in
            let minor = negMinor ? neg : good
            let patch = negMinor ? good : neg
            #expect(throws: ContractSchemaVersionError.negativeComponent) {
                _ = try ContractSchemaVersion(major: major, minor: minor, patch: patch)
            }
        }
    }

    @Test("PropertyTestBudget expands sample count for nightly runs and rejects unknown budgets")
    func propertyTestBudgetExpandsForNightly() throws {
        #expect(try PropertyTestBudget.sampleCount(environment: [:]) == 100)
        #expect(try PropertyTestBudget.sampleCount(environment: ["PROP_BUDGET": "nightly"]) == 1000)
        #expect(throws: PropertyTestBudgetError.unsupportedBudget("invalid")) {
            _ = try PropertyTestBudget.sampleCount(environment: ["PROP_BUDGET": "invalid"])
        }
    }
}
