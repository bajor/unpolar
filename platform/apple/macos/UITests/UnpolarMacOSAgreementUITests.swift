import XCTest

/// Native macOS accessibility-tree agreement & withdrawal journeys (`041-bdd` B1–B6, B8, A3).
/// @task-041 @REQ-INFORMED-CONSENT @REQ-SITE-CHOICE
/// @entry-platform-apple-20261231-01 @entry-platform-apple-macos-20261231-01
final class UnpolarMacOSAgreementUITests: XCTestCase {
    override func setUpWithError() throws {
        continueAfterFailure = false
    }

    /// @task-041 @REQ-INFORMED-CONSENT @REQ-SITE-CHOICE
    /// @entry-platform-apple-20261231-01 @entry-platform-apple-macos-20261231-01
    @MainActor func testB1ToB3B5B6B8A3FreshDeclineAcceptOnboardingAndWithdraw() throws {
        try AgreementJourneyRunner.runFreshDeclineAcceptOnboardingAndWithdraw(platform: .macos)
    }

    /// @task-041 @REQ-INFORMED-CONSENT
    /// @entry-platform-apple-20261231-01 @entry-platform-apple-macos-20261231-01
    @MainActor func testB4OutdatedDocumentRePromptsBeforeFiltering() throws {
        try AgreementJourneyRunner.runOutdatedDocumentRePrompts(platform: .macos)
    }
}
