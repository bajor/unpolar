import XCTest

/// Physical macOS Safari lifecycle qualification suite (Task 023, B1, B2, B3, B4, B6).
/// @task-023 @REQ-SITE-CHOICE @entry-platform-apple-macos-20261225-02 @entry-platform-apple-20261225-02
final class UnpolarMacOSSafariLifecycleTests: XCTestCase {
    private let config = SafariLifecycleCanaryRunner.PlatformConfig(
        platformLabel: "macos",
        safariBundleIdentifier: "com.apple.Safari",
        appBundleIdentifier: "app.unpolar.macos",
        terminateSafariBeforeOpen: false,
        activateAfterOpen: true
    )

    override func setUpWithError() throws {
        continueAfterFailure = true
    }

    /// @device @task-023 @entry-platform-apple-macos-20261225-02
    @MainActor func testB1PopupPermissionsAndBadgeOnMacOS() async throws {
        try await SafariLifecycleCanaryRunner.runB1PermissionsAndBadge(in: self, config: config)
    }

    /// @device @task-023 @entry-platform-apple-macos-20261225-02
    @MainActor func testB2ConcurrentNativeMessagesAndWindowIdsOnMacOS() async throws {
        try await SafariLifecycleCanaryRunner.runB2ConcurrentAndWindowIds(in: self, config: config)
    }

    /// @device @task-023 @task-042 @REQ-SITE-CHOICE @entry-platform-apple-macos-20261225-02
    /// @entry-platform-apple-macos-20261229-01 @entry-platform-apple-20261229-01
    /// @entry-platform-web-extension-20261229-01
    @MainActor func testB3SideBySideFocusAndStaleBatchOnMacOS() async throws {
        try await SafariLifecycleCanaryRunner.runB3SideBySideMacOS(in: self, config: config)
        try await SafariLifecycleCanaryRunner.run042B4SideBySideMacOS(in: self, config: config)
    }

    /// @device @task-023 @task-042 @REQ-SITE-CHOICE @entry-platform-apple-macos-20261225-02
    /// @entry-platform-apple-macos-20261229-01 @entry-platform-apple-20261229-01
    /// @entry-platform-web-extension-20261229-01
    @MainActor func testB4CachedBackgroundNewTabOnMacOS() async throws {
        try await SafariLifecycleCanaryRunner.runB4CachedBackgroundNewTab(in: self, config: config)
        try await SafariLifecycleCanaryRunner.run042B5CachedBackgroundNewTab(in: self, config: config)
    }

    /// @device @task-023 @entry-platform-apple-macos-20261225-02
    @MainActor func testB6CanaryBehaviorWithContainingAppClosedOnMacOS() async throws {
        try await SafariLifecycleCanaryRunner.runB6ContainingAppClosed(in: self, config: config)
    }
}
