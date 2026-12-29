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

    /// @device @task-045a @REQ-SITE-CHOICE @entry-platform-apple-ios-20261229-02
    /// @entry-platform-web-extension-20261229-03 @entry-content-filtering-20261229-02
    @MainActor func test045aBundledXAndInstagramOnIPadOS() async throws {
        let app = XCUIApplication()
        app.launchArguments = ["--unpolar-045a-arm-stub"]
        app.launch()
        app.terminate()
        defer {
            let cleanup = XCUIApplication()
            cleanup.launchArguments = ["--unpolar-045a-disarm-stub"]
            cleanup.launch()
            cleanup.terminate()
        }

        let endpoint = try FixtureLoopbackEndpoint.defaultEndpoint()
        let host = SafariFixtureHost(endpoint: endpoint)
        try await host.start()
        let safari = XCUIApplication(bundleIdentifier: config.safariBundleIdentifier)
        safari.terminate()

        let checks: [(path: String, expected: String)] = [
            ("/fixture-045a/x/home?probe045a=1", "unpolar-045a:x:active:ok"),
            ("/fixture-045a/x/home?mode=broken&probe045a=1", "unpolar-045a:x:active:degraded"),
            ("/fixture-045a/instagram/?probe045a=1", "unpolar-045a:instagram:active:ok"),
            ("/fixture-045a/instagram/?mode=broken&probe045a=1", "unpolar-045a:instagram:active:degraded"),
            ("/fixture-045a/instagram/explore/?probe045a=1", "unpolar-045a:instagram:active:idle"),
        ]
        for check in checks {
            let pageURL = try endpoint.pageURL(path: check.path)
            safari.open(pageURL)
            let marker = safari.webViews.staticTexts[check.expected].firstMatch
            XCTAssertTrue(
                marker.waitForExistence(timeout: 20),
                "Expected Safari marker '\(check.expected)' on \(pageURL)"
            )
        }

        let requests = await host.recordedRequests()
        await host.stop()
        XCTAssertFalse(requests.isEmpty)
        XCTAssertTrue(requests.allSatisfy { $0.isLoopbackHost && !$0.hasRequestBody })
    }
}
