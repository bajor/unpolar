import XCTest

/// Physical macOS cross-process protected App Group storage suite (Task 031, B1, B3, B4, A3).
/// @task-031 @REQ-SENSITIVE-BY-DEFAULT @entry-platform-apple-macos-20261226-02 @entry-platform-apple-20261226-02
final class UnpolarMacOSProtectedStorageTests: XCTestCase {
    private let config = ProtectedStorageRunner.PlatformConfig(
        platformLabel: "macos",
        safariBundleIdentifier: "com.apple.Safari",
        terminateSafariBeforeOpen: false,
        activateAfterOpen: true,
        expectIOSProtectionClasses: false
    )

    override func setUpWithError() throws {
        continueAfterFailure = true
    }

    /// @device @task-031 @REQ-SENSITIVE-BY-DEFAULT @entry-platform-apple-macos-20261226-02
    @MainActor func testB1B3CrossProcessBackupExclusionAndReopenOnMacOS() async throws {
        try await ProtectedStorageRunner.runB1B2B3CrossProcessProtectionAndReopen(
            in: self, config: config
        )
    }

    /// @device @task-031 @REQ-SENSITIVE-BY-DEFAULT @entry-platform-apple-macos-20261226-02
    @MainActor func testB4LockedAndUnavailableBoundariesWithCleanDiagnosticsOnMacOS() async throws {
        try await ProtectedStorageRunner.runB4LockedAndUnavailableBoundary(
            in: self, config: config
        )
    }
}
