import Foundation

/// Resolves property-test sample counts from `PROP_BUDGET` (`pr` default, `nightly` expanded).
enum PropertyTestBudgetError: Error, Equatable, Sendable {
    case unsupportedBudget(String)
}

enum PropertyTestBudget {
    static let prSampleCount = 100
    static let nightlySampleCount = 1000

    static func sampleCount(
        environment: [String: String] = ProcessInfo.processInfo.environment
    ) throws -> Int {
        guard let raw = environment["PROP_BUDGET"]?.trimmingCharacters(in: .whitespacesAndNewlines),
            !raw.isEmpty
        else {
            return prSampleCount
        }
        switch raw {
        case "pr":
            return prSampleCount
        case "nightly":
            return nightlySampleCount
        default:
            throw PropertyTestBudgetError.unsupportedBudget(raw)
        }
    }
}
