import XCTest

/// Physical iPadOS cross-process App Group store qualification suite (Task 030, B1–B5).
/// @task-030 @REQ-SENSITIVE-BY-DEFAULT @entry-platform-apple-ios-20261226-01 @entry-platform-apple-20261226-01
final class UnpolarIOSStoreQualificationTests: XCTestCase {
    private let config = StoreQualificationRunner.PlatformConfig(
        platformLabel: "ipados",
        safariBundleIdentifier: "com.apple.mobilesafari",
        appBundleIdentifier: "app.unpolar.ios",
        terminateSafariBeforeOpen: true,
        activateAfterOpen: false
    )

    override func setUpWithError() throws {
        continueAfterFailure = true
    }

    /// @device @task-030 @REQ-SENSITIVE-BY-DEFAULT @entry-platform-apple-ios-20261226-01
    @MainActor func testB1ConcurrentWritesAndReadsAcrossAppAndExtensionOnIPadOS() async throws {
        try await StoreQualificationRunner.runB1ConcurrentAppAndExtension(in: self, config: config)
    }

    /// @device @task-030 @REQ-SENSITIVE-BY-DEFAULT @entry-platform-apple-ios-20261226-01
    @MainActor func testB2InterruptedCommitKillAndReopenOnIPadOS() async throws {
        try await StoreQualificationRunner.runB2InterruptedCommitKillAndReopen(in: self, config: config)
    }

    /// @device @task-030 @REQ-SENSITIVE-BY-DEFAULT @entry-platform-apple-ios-20261226-01
    @MainActor func testB3B4B5RestartUnavailableAndBoundedReadsOnIPadOS() async throws {
        try await StoreQualificationRunner.runB3B4B5RestartUnavailableAndBoundedReads(
            in: self, config: config)
    }
}
