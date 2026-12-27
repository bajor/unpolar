import Foundation
import XCTest

/// Maintained native XCUITest benchmarks for delivered R1 inert-extension load,
/// synthetic loopback native-bridge roundtrip, and repeated lifecycle transitions
/// indirect-risk exploration (Task 026a, PERF-09, B1, B4, A3).
/// Drives Safari and the built application externally over isolated `127.0.0.1:41973`
/// synthetic loopback pages with zero external network access and zero module imports (`DEP-01`).
/// @task-026a @REQ-EFFICIENCY @entry-perf-20261227-01
final class InertExtensionBridgeBenchmarks: XCTestCase {
    private static let measuredIterations = 5
    private static let lifecycleCycles = 5

    private struct PlatformConfig {
        let safariBundleId: String
        let appBundleId: String
        let activateSafari: Bool
    }

    private var platformConfig: PlatformConfig {
        #if os(macOS)
            PlatformConfig(
                safariBundleId: "com.apple.Safari",
                appBundleId: "app.unpolar.macos",
                activateSafari: true
            )
        #else
            PlatformConfig(
                safariBundleId: "com.apple.mobilesafari",
                appBundleId: "app.unpolar.ios",
                activateSafari: false
            )
        #endif
    }

    override func setUpWithError() throws {
        continueAfterFailure = false
    }

    /// @task-026a @REQ-EFFICIENCY @entry-perf-20261227-01 @device
    @MainActor func testInertExtensionLoadSmokeMetric() async throws {
        let endpoint = try FixtureLoopbackEndpoint.defaultEndpoint()
        let host = SafariFixtureHost(endpoint: endpoint)
        try await host.start()
        let safari = XCUIApplication(bundleIdentifier: platformConfig.safariBundleId)
        #if os(iOS)
            safari.terminate()
        #endif

        let runId = makeRunId()
        let warmupURL = try endpoint.pageURL(path: "/feed?warmup=\(runId)")
        openURL(warmupURL, in: safari)
        let warmupMarker = safari.webViews.staticTexts[SafariFixtureHost.inertCanaryMarkerText].firstMatch
        let warmupOk = warmupMarker.waitForExistence(timeout: 20)

        var iterationIndex = 0
        if warmupOk {
            let options = XCTMeasureOptions()
            options.iterationCount = Self.measuredIterations
            options.invocationOptions = [.manuallyStart, .manuallyStop]
            measure(metrics: [XCTClockMetric()], options: options) {
                iterationIndex += 1
                let pageURL = try? endpoint.pageURL(path: "/feed?run=\(runId)-\(iterationIndex)")
                XCTAssertNotNil(pageURL)
                guard let pageURL else { return }
                startMeasuring()
                openURL(pageURL, in: safari)
                let marker = safari.webViews.staticTexts[SafariFixtureHost.inertCanaryMarkerText].firstMatch
                XCTAssertTrue(marker.waitForExistence(timeout: 20))
                stopMeasuring()
            }
        }

        let requests = await host.recordedRequests()
        await host.stop()
        XCTAssertTrue(warmupOk, "Inert extension canary did not load during warmup on \(warmupURL)")
        assertLoopbackSyntheticOnly(requests)
    }

    /// @task-026a @REQ-EFFICIENCY @entry-perf-20261227-01 @device
    @MainActor func testSyntheticBridgeRoundtripSmokeMetric() async throws {
        let app = XCUIApplication()
        app.terminate()
        assertContainingAppClosed(app)

        let endpoint = try FixtureLoopbackEndpoint.defaultEndpoint()
        let host = SafariFixtureHost(endpoint: endpoint)
        try await host.start()
        let safari = XCUIApplication(bundleIdentifier: platformConfig.safariBundleId)
        #if os(iOS)
            safari.terminate()
        #endif

        let runId = makeRunId()
        let warmupSuffix = "w\(runId)"
        let warmupURL = try endpoint.pageURL(path: "/bridge-probe?probeRun=\(warmupSuffix)")
        let warmupExpected = "unpolar-bridge-ok:req-safari-b1-\(warmupSuffix):paused.agreementMissing"
        openURL(warmupURL, in: safari)
        let warmupOk = safari.webViews.staticTexts[warmupExpected].firstMatch.waitForExistence(timeout: 20)

        var iterationIndex = 0
        if warmupOk {
            let options = XCTMeasureOptions()
            options.iterationCount = Self.measuredIterations
            options.invocationOptions = [.manuallyStart, .manuallyStop]
            measure(metrics: [XCTClockMetric()], options: options) {
                iterationIndex += 1
                let suffix = "m\(iterationIndex)\(runId)"
                let probeURL = try? endpoint.pageURL(path: "/bridge-probe?probeRun=\(suffix)")
                XCTAssertNotNil(probeURL)
                guard let probeURL else { return }
                let expected = "unpolar-bridge-ok:req-safari-b1-\(suffix):paused.agreementMissing"
                startMeasuring()
                openURL(probeURL, in: safari)
                XCTAssertTrue(safari.webViews.staticTexts[expected].firstMatch.waitForExistence(timeout: 20))
                stopMeasuring()
            }
        }

        let requests = await host.recordedRequests()
        await host.stop()
        XCTAssertTrue(warmupOk, "Synthetic bridge probe did not complete during warmup on \(warmupURL)")
        assertContainingAppClosed(app)
        assertLoopbackSyntheticOnly(requests)
    }

    /// Indirect-risk exploration: repeated inert-extension lifecycle transitions measuring
    /// retained memory and exact synthetic bridge message counts (`026a-bdd` B4).
    /// @task-026a @REQ-EFFICIENCY @entry-perf-20261227-01 @device
    @MainActor func testRepeatedInertExtensionLifecycleTransitionsExploration() async throws {
        let app = XCUIApplication()
        app.launch()
        defer { app.terminate() }
        let statusContainer = app.descendants(matching: .any)["unpolar.inert.status"].firstMatch
        XCTAssertTrue(statusContainer.waitForExistence(timeout: 15))

        let endpoint = try FixtureLoopbackEndpoint.defaultEndpoint()
        let host = SafariFixtureHost(endpoint: endpoint)
        try await host.start()
        let safari = XCUIApplication(bundleIdentifier: platformConfig.safariBundleId)
        #if os(iOS)
            safari.terminate()
        #endif

        let context = LifecycleCycleContext(
            runId: makeRunId(),
            endpoint: endpoint,
            safari: safari,
            app: app,
            statusContainer: statusContainer
        )
        var counts = LifecycleTransitionCounts()
        let options = XCTMeasureOptions()
        options.iterationCount = Self.lifecycleCycles
        measure(metrics: [XCTMemoryMetric(application: app)], options: options) {
            counts.cyclesCompleted += 1
            runSingleLifecycleCycle(cycle: counts.cyclesCompleted, context: context, counts: &counts)
        }

        let requests = await host.recordedRequests()
        await host.stop()
        assertLoopbackSyntheticOnly(requests)

        let bridgeRequests = requests.filter { $0.path == "/bridge-probe" }.count
        XCTAssertEqual(counts.bridgeRepliesObserved, counts.cyclesCompleted)
        XCTAssertEqual(counts.inertLoadsObserved, counts.cyclesCompleted)
        XCTAssertEqual(bridgeRequests, counts.cyclesCompleted)
        attachExplorationSummary(
            cycles: counts.cyclesCompleted,
            bridgeMessageCount: counts.bridgeRepliesObserved,
            expectedMessageCount: counts.cyclesCompleted,
            inertLoadCount: counts.inertLoadsObserved,
            httpRequestCount: requests.count
        )
    }

    private struct LifecycleCycleContext {
        let runId: String
        let endpoint: FixtureLoopbackEndpoint
        let safari: XCUIApplication
        let app: XCUIApplication
        let statusContainer: XCUIElement
    }

    private struct LifecycleTransitionCounts {
        var cyclesCompleted = 0
        var bridgeRepliesObserved = 0
        var inertLoadsObserved = 0
    }

    @MainActor private func runSingleLifecycleCycle(
        cycle: Int,
        context: LifecycleCycleContext,
        counts: inout LifecycleTransitionCounts
    ) {
        let suffix = "lc\(cycle)\(context.runId)"
        guard
            let probeURL = try? context.endpoint.pageURL(path: "/bridge-probe?probeRun=\(suffix)"),
            let feedURL = try? context.endpoint.pageURL(path: "/feed?cycle=\(cycle)-\(context.runId)")
        else {
            XCTFail("Failed to build loopback URLs for lifecycle cycle \(cycle)")
            return
        }
        let expectedReply = "unpolar-bridge-ok:req-safari-b1-\(suffix):paused.agreementMissing"
        openURL(probeURL, in: context.safari)
        if context.safari.webViews.staticTexts[expectedReply].firstMatch.waitForExistence(timeout: 20) {
            counts.bridgeRepliesObserved += 1
        }
        openURL(feedURL, in: context.safari)
        let inertMarker = context.safari.webViews.staticTexts[SafariFixtureHost.inertCanaryMarkerText]
            .firstMatch
        if inertMarker.waitForExistence(timeout: 20) {
            counts.inertLoadsObserved += 1
        }
        context.app.activate()
        XCTAssertTrue(context.statusContainer.waitForExistence(timeout: 10))
    }

    private func makeRunId() -> String {
        String(UUID().uuidString.prefix(6)).lowercased()
    }

    @MainActor private func openURL(_ url: URL, in safari: XCUIApplication) {
        safari.open(url)
        if platformConfig.activateSafari {
            safari.activate()
        }
    }

    @MainActor private func assertContainingAppClosed(_ app: XCUIApplication) {
        XCTAssertEqual(app.state, .notRunning, "Containing app must remain closed during bridge benchmark.")
        #if os(macOS)
            XCTAssertTrue(
                NSRunningApplication.runningApplications(withBundleIdentifier: platformConfig.appBundleId)
                    .isEmpty,
                "Containing macOS app must remain closed during bridge benchmark."
            )
        #endif
    }

    private func assertLoopbackSyntheticOnly(_ requests: [FixtureRequestRecord]) {
        XCTAssertFalse(requests.isEmpty, "Fixture host must record loopback requests")
        XCTAssertTrue(
            requests.allSatisfy { $0.isLoopbackHost && !$0.hasRequestBody },
            "Unexpected non-loopback or non-synthetic traffic: \(requests)"
        )
    }

    @MainActor private func attachExplorationSummary(
        cycles: Int,
        bridgeMessageCount: Int,
        expectedMessageCount: Int,
        inertLoadCount: Int,
        httpRequestCount: Int
    ) {
        let summary: [String: Any] = [
            "scenario": "repeated_inert_extension_lifecycle_transitions",
            "cycles": cycles,
            "message_count": bridgeMessageCount,
            "expected_message_count": expectedMessageCount,
            "inert_load_count": inertLoadCount,
            "loopback_http_requests": httpRequestCount,
        ]
        guard
            let data = try? JSONSerialization.data(withJSONObject: summary, options: [.sortedKeys]),
            let text = String(bytes: data, encoding: .utf8)
        else {
            return
        }
        print("[026A-EXPLORATION] \(text)")
        let attachment = XCTAttachment(string: text)
        attachment.name = "026a-lifecycle-exploration.json"
        attachment.lifetime = .keepAlways
        add(attachment)
    }
}
