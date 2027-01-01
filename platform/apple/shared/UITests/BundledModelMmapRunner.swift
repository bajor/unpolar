import Foundation
import XCTest

/// Shared cross-process read-only `mmap` verification runner for Task 071a (`B3`, `@device`).
/// Proves the containing app (`Unpolar.app`) and sandboxed `SafariWebExtensionHandler` (`.appex`)
/// open and `mmap` the exact same physical GGUF file (`st_dev`, `st_ino`, `"GGUF"` header) from
/// `UnpolarBundledModel.framework` with zero weight bytes copied into the raw App Group container.
enum BundledModelMmapRunner {
    struct PlatformConfig {
        let platformLabel: String
        let safariBundleIdentifier: String
        let expectedProfile: String
        let expectedFilename: String
        let expectedByteCount: Int64
        let terminateSafariBeforeOpen: Bool
        let activateAfterOpen: Bool
    }

    private struct DecodedReport: Decodable {
        let processRole: String
        let pid: Int32
        let passed: Bool
        let filename: String
        let byteCount: Int64
        let deviceId: UInt64
        let inode: UInt64
        let magicHeaderASCII: String
        let isInsideBundledFramework: Bool
        let manifestProfile: String
        let manifestModelId: String
        let appGroupGgufCount: Int
        let appGroupGgufBytes: Int64
        let detail: String
    }

    @MainActor static func runB3CrossProcessReadOnlyMmap(
        in testCase: XCTestCase,
        config: PlatformConfig
    ) async throws {
        let runId = UUID().uuidString.prefix(8).lowercased()
        let endpoint = try FixtureLoopbackEndpoint.defaultEndpoint()
        let host = SafariFixtureHost(endpoint: endpoint)
        try await host.start()
        defer { Task { await host.stop() } }

        let safari = XCUIApplication(bundleIdentifier: config.safariBundleIdentifier)
        if config.terminateSafariBeforeOpen { safari.terminate() }
        _ = launchAndRead(args: ["--unpolar-030-store-ui", "--unpolar-071a-cleanup"])

        let probeURL = try endpoint.pageURL(path: "/lifecycle-canary?scenario=mmap071a&run=\(runId)")
        let marker = await openAndWaitForMarker(
            safari: safari,
            url: probeURL,
            activate: config.activateAfterOpen,
            prefix: "unpolar-023-state:active:rev=711:on:"
        )

        let appRaw = launchAndRead(args: ["--unpolar-030-store-ui", "--unpolar-071a-mmap-audit"])
        let extRaw = launchAndRead(args: ["--unpolar-030-store-ui", "--unpolar-071a-dump-ext"])
        let cleanupRaw = launchAndRead(args: ["--unpolar-030-store-ui", "--unpolar-071a-cleanup"])
        let requests = await host.recordedRequests()

        attachText(appRaw, name: "\(config.platformLabel)-071a-app-mmap.txt", to: testCase)
        attachText(extRaw, name: "\(config.platformLabel)-071a-ext-mmap.txt", to: testCase)
        attachText(cleanupRaw, name: "\(config.platformLabel)-071a-cleanup.txt", to: testCase)

        let appReport = try XCTUnwrap(decodeReport(appRaw, prefix: "unpolar-071a-app:"))
        let extReport = try XCTUnwrap(decodeReport(extRaw, prefix: "unpolar-071a-ext:"))

        if marker == nil {
            XCTAssertTrue(
                extReport.detail.contains(String(runId)),
                "Extension mmap071a probe neither rendered DOM marker nor recorded runId=\(runId): \(extRaw)"
            )
        }
        XCTAssertTrue(extReport.detail.contains(String(runId)), "Stale extension report: \(extRaw)")

        XCTAssertTrue(appReport.passed, "App mmap probe failed: \(appRaw)")
        XCTAssertTrue(extReport.passed, "Extension mmap probe failed: \(extRaw)")
        XCTAssertNotEqual(appReport.pid, extReport.pid, "App and .appex must be distinct OS processes")
        XCTAssertEqual(appReport.deviceId, extReport.deviceId, "App and .appex must map the same device")
        XCTAssertEqual(appReport.inode, extReport.inode, "App and .appex must map the exact same GGUF inode")
        for report in [appReport, extReport] {
            XCTAssertEqual(report.filename, config.expectedFilename)
            XCTAssertEqual(report.byteCount, config.expectedByteCount)
            XCTAssertEqual(report.magicHeaderASCII, "GGUF")
            XCTAssertTrue(report.isInsideBundledFramework)
            XCTAssertEqual(report.manifestProfile, config.expectedProfile)
            XCTAssertEqual(report.appGroupGgufCount, 0)
            XCTAssertEqual(report.appGroupGgufBytes, 0)
        }
        XCTAssertTrue(cleanupRaw.contains("leftover=0"), "Cleanup leftover: \(cleanupRaw)")
        XCTAssertFalse(requests.isEmpty)
        XCTAssertTrue(requests.allSatisfy { $0.isLoopbackHost && !$0.hasRequestBody })
    }

    private static func decodeReport(_ raw: String, prefix: String) -> DecodedReport? {
        guard let range = raw.range(of: prefix) else { return nil }
        let jsonText = String(raw[range.upperBound...])
        return try? JSONDecoder().decode(DecodedReport.self, from: Data(jsonText.utf8))
    }

    @MainActor private static func launchAndRead(args: [String]) -> String {
        let app = XCUIApplication()
        app.terminate()
        app.launchArguments = args
        #if os(macOS)
            // Clear Xcode's test-runner DYLD_FRAMEWORK_PATH override so the containing app loads
            // its own embedded Unpolar.app/Contents/Frameworks/UnpolarBundledModel.framework
            // (matching SafariWebExtensionHandler) rather than BuiltProductsDir's standalone copy.
            app.launchEnvironment = ["DYLD_FRAMEWORK_PATH": "", "DYLD_LIBRARY_PATH": ""]
        #endif
        app.launch()
        let status = app.staticTexts["unpolar.030.store.status"].firstMatch
        let exists = status.waitForExistence(timeout: 15)
        let text: String
        if exists {
            let val = status.value as? String
            text = (val?.isEmpty == false) ? (val ?? status.label) : status.label
        } else {
            text = "missing-status"
        }
        app.terminate()
        return text
    }

    @MainActor private static func openAndWaitForMarker(
        safari: XCUIApplication,
        url: URL,
        activate: Bool,
        prefix: String
    ) async -> String? {
        if activate { safari.activate() }
        safari.open(url)
        if let found = await waitForText(in: safari.webViews, prefix: prefix, timeout: 15) {
            return found
        }
        if activate { safari.activate() }
        safari.open(url)
        if let found = await waitForText(in: safari.webViews, prefix: prefix, timeout: 20) {
            return found
        }
        let seen = safari.webViews.staticTexts.allElementsBoundByIndex.prefix(8).map {
            "label=\($0.label) value=\(($0.value as? String) ?? "")"
        }
        print("[071a-TRACE] waitForText missed '\(prefix)'; seen=\(seen)")
        return nil
    }

    @MainActor private static func waitForText(
        in webViews: XCUIElementQuery,
        prefix: String,
        timeout: TimeInterval
    ) async -> String? {
        let deadline = Date().addingTimeInterval(timeout)
        while Date() < deadline {
            for element in webViews.staticTexts.allElementsBoundByIndex {
                if element.label.hasPrefix(prefix) { return element.label }
                if let value = element.value as? String, value.hasPrefix(prefix) { return value }
            }
            try? await Task.sleep(for: .milliseconds(250))
        }
        return nil
    }
}

extension BundledModelMmapRunner {
    private struct PeakReport072a: Decodable {
        let pid: Int32
        let runTag: String
        let passed: Bool
        let idleBytes: UInt64
        let cacheEntries: Int
        let cacheBytes: Int
        let loadedBytes: UInt64
        let peakBytes: UInt64
        let postUnloadBytes: UInt64
        let headroomUnder124MiBBytes: Int64
        let answeredQuestions: Int
        let detail: String
    }

    @MainActor static func run072aThreePIDHandlerPeak(
        in testCase: XCTestCase,
        config: PlatformConfig
    ) async throws {
        let endpoint = try FixtureLoopbackEndpoint.defaultEndpoint()
        let host = SafariFixtureHost(endpoint: endpoint)
        try await host.start()
        defer { Task { await host.stop() } }

        let safari = XCUIApplication(bundleIdentifier: config.safariBundleIdentifier)
        safari.terminate()
        _ = launchAndRead(args: ["--unpolar-030-store-ui", "--unpolar-071a-cleanup"])

        let prepRaw = launchAndWaitPrefix(
            args: ["--unpolar-030-store-ui", "--unpolar-072a-prepare"],
            waitPrefixes: [
                "unpolar-072a-prep:ready:",
                "unpolar-072a-prep:locked",
                "unpolar-072a-prep:unavailable:",
            ],
            timeout: 60
        )
        attachText(prepRaw, name: "\(config.platformLabel)-072a-prepare.txt", to: testCase)
        XCTAssertTrue(prepRaw.hasPrefix("unpolar-072a-prep:ready:"), "Preparation failed: \(prepRaw)")

        var seenPids: Set<Int32> = []
        var peakMax: UInt64 = 0
        var postUnloadMax: UInt64 = 0
        for runIndex in 1...3 {
            let report = try await runSingle072aPeakPID(
                runIndex: runIndex, safari: safari, endpoint: endpoint, config: config, testCase: testCase
            )
            seenPids.insert(report.pid)
            peakMax = max(peakMax, report.peakBytes)
            postUnloadMax = max(postUnloadMax, report.postUnloadBytes)
        }
        let cleanupRaw = launchAndRead(args: ["--unpolar-030-store-ui", "--unpolar-071a-cleanup"])
        attachText(cleanupRaw, name: "\(config.platformLabel)-072a-cleanup.txt", to: testCase)
        let summary =
            "072a-3pid-summary: distinct_pids=\(seenPids.count) "
            + "peak_max_bytes=\(peakMax) post_unload_max_bytes=\(postUnloadMax)"
        attachText(summary, name: "\(config.platformLabel)-072a-summary.txt", to: testCase)
        XCTAssertEqual(seenPids.count, 3, "Expected 3 distinct fresh .appex PIDs, saw \(seenPids)")
    }

    @MainActor private static func runSingle072aPeakPID(
        runIndex: Int,
        safari: XCUIApplication,
        endpoint: FixtureLoopbackEndpoint,
        config: PlatformConfig,
        testCase: XCTestCase
    ) async throws -> PeakReport072a {
        safari.terminate()
        try? await Task.sleep(for: .seconds(1))
        let runId = "\(UUID().uuidString.prefix(6).lowercased())-r\(runIndex)"
        let probeURL = try endpoint.pageURL(path: "/lifecycle-canary?scenario=peak072a&run=\(runId)")
        _ = await openAndWaitForMarker(
            safari: safari,
            url: probeURL,
            activate: config.activateAfterOpen,
            prefix: "unpolar-023-state:active:rev=721:on:"
        )
        let extRaw = launchAndRead(args: ["--unpolar-030-store-ui", "--unpolar-072a-dump-ext"])
        attachText(extRaw, name: "\(config.platformLabel)-072a-pid\(runIndex).txt", to: testCase)
        let report = try XCTUnwrap(decodePeakReport(extRaw, prefix: "unpolar-072a-ext:"))
        XCTAssertTrue(report.runTag.contains(runId), "Stale report for run \(runIndex): \(extRaw)")
        XCTAssertTrue(report.passed, "Peak probe \(runIndex) failed: \(extRaw)")
        XCTAssertGreaterThanOrEqual(
            report.headroomUnder124MiBBytes,
            6 * 1024 * 1024,
            "Headroom < 6 MiB: \(extRaw)"
        )
        XCTAssertEqual(report.answeredQuestions, 3, "Expected 3 answered questions: \(extRaw)")
        return report
    }

    private static func decodePeakReport(_ raw: String, prefix: String) -> PeakReport072a? {
        guard let range = raw.range(of: prefix) else { return nil }
        let jsonText = String(raw[range.upperBound...])
        return try? JSONDecoder().decode(PeakReport072a.self, from: Data(jsonText.utf8))
    }

    @MainActor private static func launchAndWaitPrefix(
        args: [String],
        waitPrefixes: [String],
        timeout: TimeInterval
    ) -> String {
        let app = XCUIApplication()
        app.terminate()
        app.launchArguments = args
        app.launch()
        let status = app.staticTexts["unpolar.030.store.status"].firstMatch
        var lastText = "missing-status"
        let deadline = Date().addingTimeInterval(timeout)
        while Date() < deadline {
            if status.exists {
                let val = status.value as? String
                let current = (val?.isEmpty == false) ? (val ?? status.label) : status.label
                lastText = current
                if waitPrefixes.contains(where: { current.hasPrefix($0) }) {
                    break
                }
            }
            RunLoop.current.run(until: Date().addingTimeInterval(0.25))
        }
        app.terminate()
        return lastText
    }

    @MainActor private static func attachText(_ text: String, name: String, to testCase: XCTestCase) {
        print("[071a-TRACE] \(name): \(text)")
        let attachment = XCTAttachment(string: text)
        attachment.name = name
        attachment.lifetime = .keepAlways
        testCase.add(attachment)
    }
}
