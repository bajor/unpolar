import XCTest

/// Physical iPadOS Safari lifecycle qualification suite (Task 023, B1, B2, B4, B5, B6).
/// @task-023 @REQ-SITE-CHOICE @entry-platform-apple-ios-20261225-02 @entry-platform-apple-20261225-02
final class UnpolarIOSSafariLifecycleTests: XCTestCase {
    private let config = SafariLifecycleCanaryRunner.PlatformConfig(
        platformLabel: "ipados",
        safariBundleIdentifier: "com.apple.mobilesafari",
        appBundleIdentifier: "app.unpolar.ios",
        terminateSafariBeforeOpen: true,
        activateAfterOpen: false
    )

    override func setUpWithError() throws {
        continueAfterFailure = true
    }

    /// @device @task-023 @task-039 @REQ-SITE-CHOICE
    /// @entry-platform-apple-ios-20261225-02 @entry-platform-apple-ios-20261227-03
    /// @entry-platform-apple-20261227-04 @entry-platform-web-extension-20261227-02
    @MainActor func testB1PopupPermissionsAndBadgeOnIPadOS() async throws {
        try await SafariLifecycleCanaryRunner.runB1PermissionsAndBadge(in: self, config: config)
    }

    /// @device @task-023 @entry-platform-apple-ios-20261225-02
    @MainActor func testB2ConcurrentNativeMessagesAndWindowIdsOnIPadOS() async throws {
        try await SafariLifecycleCanaryRunner.runB2ConcurrentAndWindowIds(in: self, config: config)
    }

    /// @device @task-023 @task-042 @REQ-SITE-CHOICE @entry-platform-apple-ios-20261225-02
    /// @entry-platform-apple-ios-20261229-01 @entry-platform-apple-20261229-01
    /// @entry-platform-web-extension-20261229-01
    @MainActor func testB4CachedBackgroundNewTabOnIPadOS() async throws {
        try await SafariLifecycleCanaryRunner.runB4CachedBackgroundNewTab(in: self, config: config)
        try await SafariLifecycleCanaryRunner.run042B5CachedBackgroundNewTab(in: self, config: config)
    }

    /// @device @task-023 @REQ-SITE-CHOICE @entry-platform-apple-ios-20261225-02
    @MainActor func testB5ReturnToSafariFromAppOnIPadOS() async throws {
        try await SafariLifecycleCanaryRunner.runB5ReturnToSafariMobile(in: self, config: config)
    }

    /// @device @task-023 @entry-platform-apple-ios-20261225-02
    @MainActor func testB6CanaryBehaviorWithContainingAppClosedOnIPadOS() async throws {
        try await SafariLifecycleCanaryRunner.runB6ContainingAppClosed(in: self, config: config)
    }
}
