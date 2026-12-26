import XCTest

/// Physical iPadOS cross-process protected App Group storage suite (Task 031, B1, B2, B4, A3).
/// @task-031 @REQ-SENSITIVE-BY-DEFAULT @entry-platform-apple-ios-20261226-02 @entry-platform-apple-20261226-02
final class UnpolarIOSProtectedStorageTests: XCTestCase {
    private let config = ProtectedStorageRunner.PlatformConfig(
        platformLabel: "ipados",
        safariBundleIdentifier: "com.apple.mobilesafari",
        terminateSafariBeforeOpen: true,
        activateAfterOpen: false,
        expectIOSProtectionClasses: true
    )

    override func setUpWithError() throws {
        continueAfterFailure = true
    }

    /// @device @task-031 @REQ-SENSITIVE-BY-DEFAULT @entry-platform-apple-ios-20261226-02
    @MainActor func testB1B2CrossProcessProtectionClassesBackupExclusionAndReopenOnIPadOS() async throws {
        try await ProtectedStorageRunner.runB1B2B3CrossProcessProtectionAndReopen(
            in: self, config: config
        )
    }

    /// @device @task-031 @REQ-SENSITIVE-BY-DEFAULT @entry-platform-apple-ios-20261226-02
    @MainActor func testB4LockedAndUnavailableBoundariesWithCleanDiagnosticsOnIPadOS() async throws {
        try await ProtectedStorageRunner.runB4LockedAndUnavailableBoundary(
            in: self, config: config
        )
    }
}
