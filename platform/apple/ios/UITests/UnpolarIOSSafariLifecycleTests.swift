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

    /// @device @task-045a @task-050 @REQ-SITE-CHOICE @entry-platform-apple-ios-20261229-02
    /// @entry-platform-apple-ios-20270101-03 @entry-platform-web-extension-20261229-03
    /// @entry-platform-web-extension-20270101-02 @entry-content-filtering-20261229-02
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

        // Paired bidirectional X <-> Instagram isolation on the 020a loopback route (045a + 050 B5):
        // isolate each direction in a clean Safari session with both peer and broken tabs open so
        // tab titles stay unique and broken markup never degrades the open peer tab.
        let pairs: [PairedScenario] = [
            PairedScenario(
                peerSiteId: "instagram",
                peerPath: "/fixture-045a/instagram/?probe045a=1", peerTitle: "Instagram Fixture",
                peerExpected: "unpolar-045a:instagram:active:ok",
                brokenPath: "/fixture-045a/x/home?mode=broken&probe045a=1",
                brokenExpected: "unpolar-045a:x:active:degraded"
            ),
            PairedScenario(
                peerSiteId: "x",
                peerPath: "/fixture-045a/x/home?probe045a=1", peerTitle: "X Fixture",
                peerExpected: "unpolar-045a:x:active:ok",
                brokenPath: "/fixture-045a/instagram/?mode=broken&probe045a=1",
                brokenExpected: "unpolar-045a:instagram:active:degraded"
            ),
        ]
        for pair in pairs {
            try assertPairedIsolation(safari: safari, endpoint: endpoint, pair: pair)
        }
        try assertFixtureTab(
            safari: safari, endpoint: endpoint,
            path: "/fixture-045a/instagram/explore/?probe045a=1",
            expected: "unpolar-045a:instagram:active:idle"
        )

        let requests = await host.recordedRequests()
        await host.stop()
        XCTAssertFalse(requests.isEmpty)
        XCTAssertTrue(requests.allSatisfy { $0.isLoopbackHost && !$0.hasRequestBody })
    }

    private struct PairedScenario {
        let peerSiteId: String
        let peerPath: String
        let peerTitle: String
        let peerExpected: String
        let brokenPath: String
        let brokenExpected: String
    }

    @MainActor private func assertPairedIsolation(
        safari: XCUIApplication,
        endpoint: FixtureLoopbackEndpoint,
        pair: PairedScenario
    ) throws {
        safari.terminate()
        try assertFixtureTab(
            safari: safari, endpoint: endpoint, path: pair.peerPath, expected: pair.peerExpected
        )
        let baseline = waitForBatchSeq(safari: safari, siteId: pair.peerSiteId, minimum: 1)
        XCTAssertGreaterThanOrEqual(
            baseline, 1,
            "Expected peer tab '\(pair.peerTitle)' to complete an accepted ItemBatch before switch"
        )
        try assertFixtureTab(
            safari: safari, endpoint: endpoint, path: pair.brokenPath, expected: pair.brokenExpected
        )
        assertOpenPeerTabReobserves(safari: safari, pair: pair, baselineSeq: baseline)
    }

    @MainActor private func assertFixtureTab(
        safari: XCUIApplication,
        endpoint: FixtureLoopbackEndpoint,
        path: String,
        expected: String
    ) throws {
        let pageURL = try endpoint.pageURL(path: path)
        safari.open(pageURL)
        let marker = safari.webViews.staticTexts[expected].firstMatch
        XCTAssertTrue(
            marker.waitForExistence(timeout: 20),
            "Expected Safari marker '\(expected)' on \(pageURL)"
        )
    }

    @MainActor private func waitForBatchSeq(
        safari: XCUIApplication,
        siteId: String,
        minimum: Int
    ) -> Int {
        let prefix = "unpolar-045a-obs:\(siteId):"
        let deadline = Date().addingTimeInterval(20)
        while Date() < deadline {
            let pred = NSPredicate(format: "label BEGINSWITH %@", prefix)
            let match = safari.webViews.staticTexts.matching(pred).firstMatch
            if match.exists, let seq = Int(match.label.dropFirst(prefix.count)), seq >= minimum {
                return seq
            }
            RunLoop.current.run(until: Date().addingTimeInterval(0.2))
        }
        return 0
    }

    @MainActor private func assertOpenPeerTabReobserves(
        safari: XCUIApplication,
        pair: PairedScenario,
        baselineSeq: Int
    ) {
        let peerTab = safari.buttons[pair.peerTitle].firstMatch
        XCTAssertTrue(
            peerTab.waitForExistence(timeout: 10),
            "Expected open peer tab '\(pair.peerTitle)' to stay visible in Safari tab bar"
        )
        peerTab.tap()
        let nextSeq = waitForBatchSeq(
            safari: safari, siteId: pair.peerSiteId, minimum: baselineSeq + 1
        )
        XCTAssertGreaterThan(
            nextSeq, baselineSeq,
            "Expected existing peer tab '\(pair.peerTitle)' to submit a fresh accepted ItemBatch (> \(baselineSeq))"
        )
    }
}
