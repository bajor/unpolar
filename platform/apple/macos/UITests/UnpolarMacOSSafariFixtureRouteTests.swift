import Foundation
import XCTest

/// Native macOS isolated Safari fixture route qualification tests (Task 020a, B1 & B5).
/// @task-020a @REQ-SITE-CHOICE @entry-platform-apple-macos-20261224-02 @entry-platform-apple-20261224-01
final class UnpolarMacOSSafariFixtureRouteTests: XCTestCase {
    override func setUpWithError() throws {
        continueAfterFailure = false
    }

    /// @task-020a @REQ-SITE-CHOICE @entry-platform-apple-macos-20261224-02 @entry-platform-apple-20261224-01
    @MainActor func testLoopbackFixtureHostServesSyntheticPageAndTearsDownCleanly() async throws {
        XCTAssertThrowsError(try FixtureLoopbackEndpoint(host: "0.0.0.0", port: 41973))
        XCTAssertThrowsError(try FixtureLoopbackEndpoint(host: "127.0.0.1", port: 0))

        let endpoint = try FixtureLoopbackEndpoint.defaultEndpoint()
        let host = SafariFixtureHost(endpoint: endpoint)
        try await host.start()

        let url = try endpoint.pageURL(path: "/feed")
        let (data, response) = try await URLSession.shared.data(from: url)
        let httpResponse = try XCTUnwrap(response as? HTTPURLResponse)
        XCTAssertEqual(httpResponse.statusCode, 200)
        XCTAssertEqual(httpResponse.value(forHTTPHeaderField: "Cache-Control"), "no-store")
        XCTAssertTrue(
            (httpResponse.value(forHTTPHeaderField: "Content-Security-Policy") ?? "")
                .contains("connect-src 'none'")
        )

        let body = String(bytes: data, encoding: .utf8) ?? ""
        XCTAssertTrue(body.contains(SafariFixtureHost.syntheticHeading))
        XCTAssertTrue(body.contains(SafariFixtureHost.syntheticMarkerAttribute))

        let requests = await host.recordedRequests()
        XCTAssertEqual(requests.count, 1)
        XCTAssertTrue(
            requests.allSatisfy { $0.isLoopbackHost && $0.syntheticOnlyResponse && !$0.hasRequestBody })
        await host.stop()

        // Confirm deterministic fixed-port re-bind succeeds after teardown.
        let secondHost = SafariFixtureHost(endpoint: endpoint)
        try await secondHost.start()
        let (_, secondResponse) = try await URLSession.shared.data(from: url)
        XCTAssertEqual((secondResponse as? HTTPURLResponse)?.statusCode, 200)
        await secondHost.stop()
    }

    /// @device @task-020a @REQ-SITE-CHOICE @entry-platform-apple-macos-20261224-02
    @MainActor func testSafariLoadsInertFixtureContentScriptAcrossRepeatedRuns() async throws {
        let endpoint = try FixtureLoopbackEndpoint.defaultEndpoint()
        let host = SafariFixtureHost(endpoint: endpoint)
        try await host.start()

        let safari = XCUIApplication(bundleIdentifier: "com.apple.Safari")
        let feedURL = try endpoint.pageURL(path: "/feed")
        let rootURL = try endpoint.pageURL(path: "/")

        var missingCanaryURL: String?
        for pageURL in [feedURL, rootURL] {
            safari.open(pageURL)
            safari.activate()
            let heading = safari.webViews.staticTexts[SafariFixtureHost.syntheticHeading].firstMatch
            if !heading.waitForExistence(timeout: 20) {
                await host.stop()
                XCTFail("Safari did not render synthetic fixture page at \(pageURL.absoluteString)")
                return
            }
            let inertMarker = safari.webViews.staticTexts[SafariFixtureHost.inertCanaryMarkerText].firstMatch
            if !inertMarker.waitForExistence(timeout: 15) {
                missingCanaryURL = pageURL.absoluteString
                break
            }
        }

        let requests = await host.recordedRequests()
        await host.stop()

        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
        let jsonData = try? encoder.encode(requests)
        if let jsonData, let jsonText = String(bytes: jsonData, encoding: .utf8) {
            let attachment = XCTAttachment(string: jsonText)
            attachment.name = "macos-safari-fixture-requests.json"
            attachment.lifetime = .keepAlways
            add(attachment)
        }

        if let missingCanaryURL {
            XCTFail(
                "Signed Debug extension inert content script did not load on \(missingCanaryURL). "
                    + "Confirm Unpolar Safari extension is enabled and allowed on \(endpoint.hostPortHeader)."
            )
            return
        }

        XCTAssertGreaterThanOrEqual(requests.count, 2)
        XCTAssertTrue(
            requests.allSatisfy { $0.isLoopbackHost && $0.syntheticOnlyResponse && !$0.hasRequestBody },
            "Fixture host observed unexpected non-loopback or non-synthetic traffic: \(requests)"
        )
    }
}
