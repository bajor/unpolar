import XCTest

/// Native macOS isolated Safari fixture route qualification tests (Task 020a, B1 & B5).
/// @task-020a @REQ-SITE-CHOICE @entry-platform-apple-macos-20261224-02 @entry-platform-apple-20261224-01
final class UnpolarMacOSSafariFixtureRouteTests: XCTestCase {
    override func setUpWithError() throws {
        continueAfterFailure = false
    }

    /// @task-020a @REQ-SITE-CHOICE @entry-platform-apple-macos-20261224-02 @entry-platform-apple-20261224-01
    @MainActor func testLoopbackFixtureHostServesSyntheticPageAndTearsDownCleanly() async throws {
        try await SafariFixtureRouteRunner.verifyLoopbackHostLifecycle()
    }

    /// @device @task-020a @REQ-SITE-CHOICE @entry-platform-apple-macos-20261224-02
    @MainActor func testSafariLoadsInertFixtureContentScriptAcrossRepeatedRuns() async throws {
        try await SafariFixtureRouteRunner.verifyRealSafariInertCanary(
            in: self,
            safariBundleIdentifier: "com.apple.Safari",
            terminateBeforeOpen: false,
            activateAfterOpen: true,
            attachmentName: "macos-safari-fixture-requests.json"
        )
    }
}
