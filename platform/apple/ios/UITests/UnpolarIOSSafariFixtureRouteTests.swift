import XCTest

/// Native iOS/iPadOS isolated Safari fixture route qualification tests (Task 020a, B1 & B5).
/// @task-020a @REQ-SITE-CHOICE @entry-platform-apple-ios-20261224-02 @entry-platform-apple-20261224-01
final class UnpolarIOSSafariFixtureRouteTests: XCTestCase {
    override func setUpWithError() throws {
        continueAfterFailure = false
    }

    /// @task-020a @REQ-SITE-CHOICE @entry-platform-apple-ios-20261224-02 @entry-platform-apple-20261224-01
    @MainActor func testLoopbackFixtureHostServesSyntheticPageAndTearsDownCleanly() async throws {
        try await SafariFixtureRouteRunner.verifyLoopbackHostLifecycle()
    }

    /// @device @task-020a @REQ-SITE-CHOICE @entry-platform-apple-ios-20261224-02
    @MainActor func testSafariLoadsInertFixtureContentScriptAcrossRepeatedRuns() async throws {
        try await SafariFixtureRouteRunner.verifyRealSafariInertCanary(
            in: self,
            safariBundleIdentifier: "com.apple.mobilesafari",
            terminateBeforeOpen: true,
            activateAfterOpen: false,
            attachmentName: "ios-safari-fixture-requests.json"
        )
    }

    /// @device @task-021 @REQ-SITE-CHOICE @entry-platform-apple-ios-20261224-03
    @MainActor func testSafariNativeBridgeRoundTripAndOriginMismatchWithAppClosed() async throws {
        try await SafariFixtureRouteRunner.verifyRealSafariNativeBridgeWithAppClosed(
            in: self,
            config: .init(
                safariBundleIdentifier: "com.apple.mobilesafari",
                appBundleIdentifier: "app.unpolar.ios",
                terminateSafariBeforeOpen: true,
                activateAfterOpen: false,
                attachmentName: "ios-safari-bridge-requests.json"
            )
        )
    }
}
