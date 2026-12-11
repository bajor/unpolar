// Probe: does NLTagger.requestAssets make a missing name scheme available?
import Foundation
import NaturalLanguage

let done = DispatchSemaphore(value: 0)
let languages: [NLLanguage] = CommandLine.arguments.dropFirst().map { NLLanguage(rawValue: $0) }
for language in languages {
    NLTagger.requestAssets(for: language, tagScheme: .nameType) { result, error in
        let outcome: String
        switch result {
        case .available: outcome = "available"
        case .notAvailable: outcome = "notAvailable"
        case .error: outcome = "error"
        @unknown default: outcome = "unknown"
        }
        print("requestAssets[\(language.rawValue)]:", outcome, error.map { "\($0)" } ?? "")
        done.signal()
    }
    if done.wait(timeout: .now() + 300) == .timedOut { print("requestAssets[\(language.rawValue)]: timed out") }
    let schemes = NLTagger.availableTagSchemes(for: .word, language: language).map(\.rawValue).sorted()
    print("schemes[\(language.rawValue)] after:", schemes)
}
