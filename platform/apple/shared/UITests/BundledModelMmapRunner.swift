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
        XCTAssertNotNil(marker, "Extension mmap071a probe failed or did not complete")

        let appRaw = launchAndRead(args: ["--unpolar-030-store-ui", "--unpolar-071a-mmap-audit"])
        let extRaw = launchAndRead(args: ["--unpolar-030-store-ui", "--unpolar-071a-dump-ext"])
        let cleanupRaw = launchAndRead(args: ["--unpolar-030-store-ui", "--unpolar-071a-cleanup"])
        let requests = await host.recordedRequests()

        attachText(appRaw, name: "\(config.platformLabel)-071a-app-mmap.txt", to: testCase)
        attachText(extRaw, name: "\(config.platformLabel)-071a-ext-mmap.txt", to: testCase)
        attachText(cleanupRaw, name: "\(config.platformLabel)-071a-cleanup.txt", to: testCase)

        let appReport = try XCTUnwrap(decodeReport(appRaw, prefix: "unpolar-071a-app:"))
        let extReport = try XCTUnwrap(decodeReport(extRaw, prefix: "unpolar-071a-ext:"))

        XCTAssertTrue(appReport.passed, "App mmap probe failed: \(appRaw)")
        XCTAssertTrue(extReport.passed, "Extension mmap probe failed: \(extRaw)")
        XCTAssertNotEqual(appReport.pid, extReport.pid, "App and .appex must be distinct OS processes")
        XCTAssertEqual(appReport.filename, config.expectedFilename)
        XCTAssertEqual(extReport.filename, config.expectedFilename)
        XCTAssertEqual(appReport.byteCount, config.expectedByteCount)
        XCTAssertEqual(extReport.byteCount, config.expectedByteCount)
        XCTAssertEqual(appReport.deviceId, extReport.deviceId, "App and .appex must map the same device")
        XCTAssertEqual(appReport.inode, extReport.inode, "App and .appex must map the exact same GGUF inode")
        XCTAssertEqual(appReport.magicHeaderASCII, "GGUF")
        XCTAssertEqual(extReport.magicHeaderASCII, "GGUF")
        XCTAssertTrue(appReport.isInsideBundledFramework)
        XCTAssertTrue(extReport.isInsideBundledFramework)
        XCTAssertEqual(appReport.manifestProfile, config.expectedProfile)
        XCTAssertEqual(extReport.manifestProfile, config.expectedProfile)
        XCTAssertEqual(appReport.appGroupGgufCount, 0)
        XCTAssertEqual(extReport.appGroupGgufCount, 0)
        XCTAssertEqual(appReport.appGroupGgufBytes, 0)
        XCTAssertEqual(extReport.appGroupGgufBytes, 0)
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
        app.launchArguments = args
        app.launch()
        let status = app.staticTexts["unpolar.030.store.status"].firstMatch
        let exists = status.waitForExistence(timeout: 15)
        let text = exists ? ((status.value as? String) ?? status.label) : "missing-status"
        app.terminate()
        return text
    }

    @MainActor private static func openAndWaitForMarker(
        safari: XCUIApplication,
        url: URL,
        activate: Bool,
        prefix: String
    ) async -> String? {
        safari.open(url)
        if activate { safari.activate() }
        let predicate = NSPredicate(format: "label BEGINSWITH %@ OR value BEGINSWITH %@", prefix, prefix)
        let match = safari.webViews.staticTexts.matching(predicate).firstMatch
        guard match.waitForExistence(timeout: 25) else { return nil }
        return (match.value as? String) ?? match.label
    }

    @MainActor private static func attachText(_ text: String, name: String, to testCase: XCTestCase) {
        let attachment = XCTAttachment(string: text)
        attachment.name = name
        attachment.lifetime = .keepAlways
        testCase.add(attachment)
    }
}
