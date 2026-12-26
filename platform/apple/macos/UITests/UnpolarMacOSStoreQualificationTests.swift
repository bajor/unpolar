import XCTest

/// Physical macOS cross-process App Group store qualification suite (Task 030, B1–B5).
/// @task-030 @REQ-SENSITIVE-BY-DEFAULT @entry-platform-apple-macos-20261226-01 @entry-platform-apple-20261226-01
final class UnpolarMacOSStoreQualificationTests: XCTestCase {
    private let config = StoreQualificationRunner.PlatformConfig(
        platformLabel: "macos",
        safariBundleIdentifier: "com.apple.Safari",
        appBundleIdentifier: "app.unpolar.macos",
        terminateSafariBeforeOpen: false,
        activateAfterOpen: true
    )

    override func setUpWithError() throws {
        continueAfterFailure = true
    }

    /// @device @task-030 @REQ-SENSITIVE-BY-DEFAULT @entry-platform-apple-macos-20261226-01
    @MainActor func testB1ConcurrentWritesAndReadsAcrossAppAndExtensionOnMacOS() async throws {
        try await StoreQualificationRunner.runB1ConcurrentAppAndExtension(in: self, config: config)
    }

    /// @device @task-030 @REQ-SENSITIVE-BY-DEFAULT @entry-platform-apple-macos-20261226-01
    @MainActor func testB2InterruptedCommitKillAndReopenOnMacOS() async throws {
        try await StoreQualificationRunner.runB2InterruptedCommitKillAndReopen(in: self, config: config)
    }

    /// @device @task-030 @REQ-SENSITIVE-BY-DEFAULT @entry-platform-apple-macos-20261226-01
    @MainActor func testB3B4B5RestartUnavailableAndBoundedReadsOnMacOS() async throws {
        try await StoreQualificationRunner.runB3B4B5RestartUnavailableAndBoundedReads(
            in: self, config: config)
    }
}
