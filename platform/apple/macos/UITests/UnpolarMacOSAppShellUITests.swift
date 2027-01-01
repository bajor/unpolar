import XCTest

/// Native macOS accessibility-tree XCUITests for task `041a` (`B1`–`B4`).
/// @task-041a @REQ-INFORMED-CONSENT @REQ-AGENCY @REQ-SENSITIVE-BY-DEFAULT
/// @entry-platform-apple-20270101-02 @entry-platform-apple-macos-20270101-02
final class UnpolarMacOSAppShellUITests: XCTestCase {
    override func setUpWithError() throws {
        continueAfterFailure = false
    }

    /// @task-041a @REQ-INFORMED-CONSENT @REQ-AGENCY
    /// @entry-platform-apple-20270101-02 @entry-platform-apple-macos-20270101-02
    @MainActor func testB1AndB4FreshShellOnboardingModelPrepAndLegalAbout() throws {
        try AppShellJourneyRunner.runFreshShellOnboardingModelPrepAndLegalAbout()
    }

    /// @task-041a @REQ-INFORMED-CONSENT @REQ-SENSITIVE-BY-DEFAULT
    /// @entry-platform-apple-20270101-02 @entry-platform-apple-macos-20270101-02
    @MainActor func testB2AndB3WithdrawalLocalResetAndDefaultRestore() throws {
        try AppShellJourneyRunner.runWithdrawalLocalResetAndDefaultRestore()
    }
}
