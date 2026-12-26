import Foundation
import XCTest

/// Shared cross-process protected App Group storage verification runner for Task 031 (`B1`–`B4`, `A3`).
/// Exercises the real containing app (`Unpolar.app`) and real Safari extension (`.appex`)
/// over the isolated `127.0.0.1:41973` loopback fixture route (`020a`).
enum ProtectedStorageRunner {
    struct PlatformConfig {
        let platformLabel: String
        let safariBundleIdentifier: String
        let terminateSafariBeforeOpen: Bool
        let activateAfterOpen: Bool
        let expectIOSProtectionClasses: Bool
    }

    /// B1 + B2/B3: Extension writes synthetic sensitive records + RuntimeState crash marker;
    /// containing app reads exact same records (`appPid != extPid`), inspects real protection/backup flags
    /// on directories, committed files, and live staging temp files before and after reopening both
    /// processes, verifies 041a reset leaves ConsentRecord + PreparationStamp intact, and cleans up.
    @MainActor static func runB1B2B3CrossProcessProtectionAndReopen(
        in testCase: XCTestCase,
        config: PlatformConfig
    ) async throws {
        let runId = makeRunId()
        let endpoint = try FixtureLoopbackEndpoint.defaultEndpoint()
        let host = SafariFixtureHost(endpoint: endpoint)
        try await host.start()
        defer { Task { await host.stop() } }

        let safari = XCUIApplication(bundleIdentifier: config.safariBundleIdentifier)
        if config.terminateSafariBeforeOpen { safari.terminate() }
        // Launch the containing app briefly so freshly installed `.appex` is registered before Safari opens.
        _ = launchAndRead(args: ["--unpolar-030-store-ui", "--unpolar-031-cleanup"])

        let writeURL = try endpoint.pageURL(path: "/lifecycle-canary?scenario=prot-write&run=\(runId)")
        let writeMarker = await openAndWaitForMarker(
            safari: safari, url: writeURL, activate: config.activateAfterOpen,
            prefix: "unpolar-023-state:active:rev=311:on:"
        )
        XCTAssertNotNil(writeMarker, "Extension prot-write failed or did not complete")

        let appBefore = launchAndRead(args: ["--unpolar-030-store-ui", "--unpolar-031-b1-audit"])
        let extWriteDump = launchAndRead(args: ["--unpolar-030-store-ui", "--unpolar-031-dump-ext"])

        safari.terminate()
        let auditURL = try endpoint.pageURL(path: "/lifecycle-canary?scenario=prot-audit&run=\(runId)")
        let reopenMarker = await openAndWaitForMarker(
            safari: safari, url: auditURL, activate: config.activateAfterOpen,
            prefix: "unpolar-023-state:active:rev=311:on:"
        )
        XCTAssertNotNil(reopenMarker, "Extension prot-audit after reopen failed")

        let extAfterDump = launchAndRead(args: ["--unpolar-030-store-ui", "--unpolar-031-dump-ext"])
        let appAfter = launchAndRead(args: ["--unpolar-030-store-ui", "--unpolar-031-b2-reopen-reset"])
        let cleanupStatus = launchAndRead(args: ["--unpolar-030-store-ui", "--unpolar-031-cleanup"])

        let requests = await host.recordedRequests()

        attachText(extWriteDump, name: "\(config.platformLabel)-031-ext-write.txt", to: testCase)
        attachText(appBefore, name: "\(config.platformLabel)-031-app-before.txt", to: testCase)
        attachText(extAfterDump, name: "\(config.platformLabel)-031-ext-after.txt", to: testCase)
        attachText(appAfter, name: "\(config.platformLabel)-031-app-after.txt", to: testCase)
        attachText(cleanupStatus, name: "\(config.platformLabel)-031-cleanup.txt", to: testCase)

        assertCrossProcessProtectionReports(
            CrossProcessReports(
                extWriteDump: extWriteDump,
                appBefore: appBefore,
                extAfterDump: extAfterDump,
                appAfter: appAfter,
                cleanupStatus: cleanupStatus
            ),
            expectIOSProtectionClasses: config.expectIOSProtectionClasses,
            requests: requests
        )
    }

    private struct CrossProcessReports {
        let extWriteDump: String
        let appBefore: String
        let extAfterDump: String
        let appAfter: String
        let cleanupStatus: String
    }

    /// B4 + A3: Locked and unavailable group boundaries return typed outcomes with zero private-container
    /// writes and zero synthetic record text in diagnostics in both containing app and `.appex`.
    @MainActor static func runB4LockedAndUnavailableBoundary(
        in testCase: XCTestCase,
        config: PlatformConfig
    ) async throws {
        let runId = makeRunId()
        let endpoint = try FixtureLoopbackEndpoint.defaultEndpoint()
        let host = SafariFixtureHost(endpoint: endpoint)
        try await host.start()
        defer { Task { await host.stop() } }

        let safari = XCUIApplication(bundleIdentifier: config.safariBundleIdentifier)
        if config.terminateSafariBeforeOpen {
            safari.terminate()
        }

        let b4URL = try endpoint.pageURL(path: "/lifecycle-canary?scenario=prot-b4&run=\(runId)")
        let b4Marker = await openAndWaitForMarker(
            safari: safari,
            url: b4URL,
            activate: config.activateAfterOpen,
            prefix: "unpolar-023-state:active:rev=311:on:"
        )
        XCTAssertNotNil(b4Marker, "Extension prot-b4 failed")

        let extB4 = launchAndRead(args: ["--unpolar-030-store-ui", "--unpolar-031-dump-ext"])
        let appB4 = launchAndRead(args: ["--unpolar-030-store-ui", "--unpolar-031-b4"])
        let cleanupStatus = launchAndRead(args: ["--unpolar-030-store-ui", "--unpolar-031-cleanup"])
        let requests = await host.recordedRequests()

        attachText(extB4, name: "\(config.platformLabel)-031-ext-b4.txt", to: testCase)
        attachText(appB4, name: "\(config.platformLabel)-031-app-b4.txt", to: testCase)

        for label in [extB4, appB4] {
            XCTAssertTrue(label.contains("\"passed\":true"), "B4 failed: \(label)")
            XCTAssertTrue(label.contains("\"diagnosticsClean\":true"), "A3 failed: \(label)")
            XCTAssertTrue(
                label.contains("\"privateContainerViolations\":[]"), "B4 leaked private file: \(label)")
            XCTAssertTrue(label.contains("\"openFDsInsideContainer\":0"), "B4 leaked FDs: \(label)")
            XCTAssertFalse(
                label.contains("synthetic-031-secret.example"), "A3 diagnostic text leak: \(label)")
            XCTAssertFalse(label.contains("r1-synthetic-031-v1"), "A3 diagnostic text leak: \(label)")
        }
        XCTAssertTrue(cleanupStatus.contains("leftover=0"), "Cleanup leftover: \(cleanupStatus)")
        assertLoopbackSyntheticOnly(requests)
    }

    private static func assertCrossProcessProtectionReports(
        _ reports: CrossProcessReports,
        expectIOSProtectionClasses: Bool,
        requests: [FixtureRequestRecord]
    ) {
        for report in [reports.extWriteDump, reports.appBefore, reports.extAfterDump, reports.appAfter] {
            XCTAssertTrue(report.contains("\"passed\":true"), "Protected storage audit failed: \(report)")
            XCTAssertTrue(
                report.contains("\"allExcludedFromBackup\":true"), "Missing backup exclusion: \(report)")
            XCTAssertTrue(report.contains("\"zeroSQLiteSidecars\":true"), "SQLite sidecar found: \(report)")
            XCTAssertTrue(report.contains("\"privateContainerViolations\":[]"), "Private leak: \(report)")
            XCTAssertTrue(report.contains("\"openFDsInsideContainer\":0"), "Open FD leak: \(report)")
            if expectIOSProtectionClasses {
                XCTAssertTrue(
                    report.contains("\"allSensitiveCompleteOnIOS\":true"),
                    "Sensitive/ missing NSFileProtectionComplete: \(report)"
                )
                XCTAssertTrue(
                    report.contains("\"allRuntimeStateAfterFirstUnlockOnIOS\":true"),
                    "RuntimeState/ missing CompleteUntilFirstUserAuthentication: \(report)"
                )
            } else {
                XCTAssertTrue(
                    report.contains("\"claimsIOSProtectionOnMacOS\":false"),
                    "macOS must not claim iOS protection classes: \(report)"
                )
            }
        }

        let extPid = extractJSONInt(from: reports.extWriteDump, key: "extPid")
        let appBeforePid = extractJSONInt(from: reports.appBefore, key: "appPid")
        let observedMarkerPid = extractJSONInt(from: reports.appBefore, key: "observedMarkerPid")
        let appAfterPid = extractJSONInt(from: reports.appAfter, key: "appPid")

        XCTAssertNotNil(extPid)
        XCTAssertNotNil(appBeforePid)
        XCTAssertNotEqual(extPid, appBeforePid, "B1 must span distinct .appex and containing-app PIDs")
        XCTAssertEqual(observedMarkerPid, extPid, "Containing app must read exact .appex-written marker")
        XCTAssertNotEqual(appBeforePid, appAfterPid, "B2 reopen must restart containing app process")
        XCTAssertTrue(
            reports.appAfter.contains("\"consentRevision\":1"), "041a reset must keep ConsentRecord")
        XCTAssertTrue(
            reports.appAfter.contains("\"stampRevision\":1"), "041a reset must keep PreparationStamp")
        XCTAssertTrue(reports.appAfter.contains("\"prefsRevision\":2"), "041a reset must advance prefs to 2")
        XCTAssertTrue(
            reports.appAfter.contains("\"filterRevision\":2"), "041a reset must advance filters to 2")
        XCTAssertTrue(
            reports.appAfter.contains("\"decisionRevision\":2"), "041a reset must advance decision to 2")
        XCTAssertTrue(
            reports.appAfter.contains("\"siteStateRevision\":2"), "041a reset must advance siteState to 2")
        XCTAssertTrue(
            reports.cleanupStatus.contains("leftover=0"), "Cleanup leftover: \(reports.cleanupStatus)")
        assertLoopbackSyntheticOnly(requests)
    }
}

extension ProtectedStorageRunner {
    private static func makeRunId() -> String {
        String(UUID().uuidString.prefix(8)).lowercased()
    }

    @MainActor private static func launchApp(args: [String]) -> XCUIApplication {
        let app = XCUIApplication()
        app.terminate()
        app.launchArguments = args
        app.launch()
        return app
    }

    @MainActor private static func launchAndRead(args: [String]) -> String {
        let app = launchApp(args: args)
        let status = readStatus(app)
        app.terminate()
        return status
    }

    @MainActor private static func readStatus(_ app: XCUIApplication) -> String {
        let element = app.staticTexts["unpolar.030.store.status"].firstMatch
        guard element.waitForExistence(timeout: 15) else { return "" }
        #if os(macOS)
            if let value = element.value as? String, !value.isEmpty {
                return value
            }
        #endif
        return element.label
    }

    @MainActor private static func openAndWaitForMarker(
        safari: XCUIApplication,
        url: URL,
        activate: Bool,
        prefix: String
    ) async -> String? {
        safari.open(url)
        if activate { safari.activate() }
        if let found = await waitForText(in: safari.webViews, prefix: prefix, timeout: 15) {
            return found
        }
        safari.open(url)
        if activate { safari.activate() }
        return await waitForText(in: safari.webViews, prefix: prefix, timeout: 20)
    }

    @MainActor private static func waitForText(
        in webViews: XCUIElementQuery,
        prefix: String,
        timeout: TimeInterval
    ) async -> String? {
        let deadline = Date().addingTimeInterval(timeout)
        while Date() < deadline {
            for element in webViews.staticTexts.allElementsBoundByIndex {
                #if os(macOS)
                    if let value = element.value as? String, value.hasPrefix(prefix) {
                        return value
                    }
                #endif
                if element.label.hasPrefix(prefix) { return element.label }
                if let value = element.value as? String, value.hasPrefix(prefix) { return value }
            }
            try? await Task.sleep(for: .milliseconds(250))
        }
        return nil
    }

    private static func extractJSONInt(from text: String, key: String) -> Int? {
        let marker = "\"\(key)\":"
        guard let range = text.range(of: marker) else { return nil }
        let digits = text[range.upperBound...].prefix { $0.isNumber }
        return Int(digits)
    }

    private static func assertLoopbackSyntheticOnly(_ requests: [FixtureRequestRecord]) {
        XCTAssertFalse(requests.isEmpty, "Fixture host must record loopback requests")
        XCTAssertTrue(
            requests.allSatisfy { $0.isLoopbackHost && !$0.hasRequestBody },
            "Unexpected non-loopback or non-synthetic traffic: \(requests)"
        )
    }

    @MainActor private static func attachText(_ text: String, name: String, to testCase: XCTestCase) {
        print("[031-TRACE] \(name): \(text)")
        let attachment = XCTAttachment(string: text)
        attachment.name = name
        attachment.lifetime = .keepAlways
        testCase.add(attachment)
    }
}
