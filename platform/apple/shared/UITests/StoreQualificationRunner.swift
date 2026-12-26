import Foundation
import XCTest

/// Shared cross-process App Group store qualification runner for Task 030 (`B1`–`B5`, zero held FDs).
/// Exercises the real containing app process (`Unpolar.app`) and real Safari extension process (`.appex`)
/// sharing one App Group container over the isolated `127.0.0.1:41973` loopback route (`020a`).
enum StoreQualificationRunner {
    struct PlatformConfig {
        let platformLabel: String
        let safariBundleIdentifier: String
        let appBundleIdentifier: String
        let terminateSafariBeforeOpen: Bool
        let activateAfterOpen: Bool
    }

    /// B1: Both processes write and read concurrently; neither sees partial/torn records, extPid != appPid, FDs == 0.
    @MainActor static func runB1ConcurrentAppAndExtension(
        in testCase: XCTestCase,
        config: PlatformConfig
    ) async throws {
        let runId = makeRunId()
        let app = launchApp(args: ["--unpolar-030-store-ui", "--unpolar-030-seed"])
        let seedStatus = readStatus(app)
        XCTAssertTrue(seedStatus.contains("unpolar-030-app:seeded:"), "Seed failed: \(seedStatus)")
        XCTAssertTrue(seedStatus.contains(":fds=0"), "App leaked FDs during seed: \(seedStatus)")
        let appPid = extractIntField(from: seedStatus, key: "pid")

        let endpoint = try FixtureLoopbackEndpoint.defaultEndpoint()
        let b1URL = try endpoint.pageURL(path: "/lifecycle-canary?scenario=store-b1&run=\(runId)")
        let host = SafariFixtureHost(endpoint: endpoint)
        try await host.start()

        let safari = XCUIApplication(bundleIdentifier: config.safariBundleIdentifier)
        if config.terminateSafariBeforeOpen {
            safari.terminate()
        }

        // Arm containing-app barrier listener inside a background activity, then open Safari so
        // `.appex` trips the barrier and both processes execute concurrent CAS bursts simultaneously.
        tapButton(app, identifier: "unpolar.030.store.b1")
        let safariMarker = await openAndWaitForMarker(
            safari: safari,
            url: b1URL,
            activate: config.activateAfterOpen,
            prefix: "unpolar-023-state:active:"
        )

        app.activate()
        let appBurst = await waitForAppStatus(app, prefix: "unpolar-030-app:b1:", timeout: 30)
        tapButton(app, identifier: "unpolar.030.store.dump-ext")
        let extReport = readElementText(app, identifier: "unpolar.030.store.ext-report", timeout: 10) ?? ""

        let requests = await host.recordedRequests()
        await host.stop()
        cleanupApp(app)

        attachText(appBurst, name: "\(config.platformLabel)-030-b1-app.txt", to: testCase)
        attachText(safariMarker ?? "missing", name: "\(config.platformLabel)-030-b1-safari.txt", to: testCase)
        attachText(extReport, name: "\(config.platformLabel)-030-b1-ext-report.txt", to: testCase)

        assertB1OverlapAndLinearizability(
            appPid: appPid,
            appBurst: appBurst,
            safariMarker: safariMarker,
            extReport: extReport,
            requests: requests
        )
    }

    private static func assertB1OverlapAndLinearizability(
        appPid: Int?,
        appBurst: String,
        safariMarker: String?,
        extReport: String,
        requests: [FixtureRequestRecord]
    ) {
        XCTAssertTrue(appBurst.contains("unpolar-030-app:b1:"), "App B1 failed: \(appBurst)")
        XCTAssertTrue(appBurst.contains(":torn=0:fds=0"), "App saw torn reads or FD leak: \(appBurst)")
        let appCommitted = extractIntField(from: appBurst, key: "committed") ?? 0
        let appMaxRev = extractIntField(from: appBurst, key: "maxRev") ?? 0
        let appStartMs = extractIntField(from: appBurst, key: "startMs") ?? 0
        let appEndMs = extractIntField(from: appBurst, key: "endMs") ?? 0
        let appRetries = extractIntField(from: appBurst, key: "retries") ?? 0
        let appForeign = extractIntField(from: appBurst, key: "foreign") ?? 0

        let extCommitted = extractJSONInt(from: extReport, key: "committedCount") ?? 0
        let extMaxRev = extractJSONInt(from: extReport, key: "observedRevision") ?? 0
        let extStartMs = extractJSONInt(from: extReport, key: "startEpochMs") ?? 0
        let extEndMs = extractJSONInt(from: extReport, key: "endEpochMs") ?? 0
        let extRetries = extractJSONInt(from: extReport, key: "conflictRetries") ?? 0
        let extForeign = extractJSONInt(from: extReport, key: "foreignObserved") ?? 0
        let extPid = extractJSONInt(from: extReport, key: "extPid")

        XCTAssertEqual(appCommitted, 25, "App B1 lost commits: \(appBurst)")
        XCTAssertEqual(extCommitted, 25, "Extension B1 lost commits: \(extReport)")
        XCTAssertEqual(max(appMaxRev, extMaxRev), 51, "Expected 1 seed + 25 app + 25 ext = rev 51")
        XCTAssertTrue(
            appStartMs < extEndMs && extStartMs < appEndMs,
            "B1 intervals did not overlap: app=[\(appStartMs),\(appEndMs)] ext=[\(extStartMs),\(extEndMs)]"
        )
        XCTAssertGreaterThan(
            appRetries + extRetries + appForeign + extForeign,
            0,
            "B1 processes never observed contention or foreign writes"
        )
        XCTAssertNotNil(safariMarker, "Missing Safari B1 completion marker")
        XCTAssertTrue(extReport.contains("\"passed\":true"), "Extension report failed: \(extReport)")
        XCTAssertTrue(extReport.contains("\"tornReads\":0"), "Extension saw torn reads: \(extReport)")
        XCTAssertTrue(
            extReport.contains("\"openFDsInsideContainer\":0"), "Extension leaked FDs: \(extReport)")
        XCTAssertNotNil(appPid)
        XCTAssertNotNil(extPid)
        XCTAssertNotEqual(appPid, extPid, "B1 must execute across distinct app and .appex processes")
        assertLoopbackSyntheticOnly(requests)
    }

    /// B2: Kill writing containing-app process mid-burst (`SIGKILL`) with staged partial temp file;
    /// reopening in `.appex` and restarted app observes whole committed records with zero corruption.
    @MainActor static func runB2InterruptedCommitKillAndReopen(
        in testCase: XCTestCase,
        config: PlatformConfig
    ) async throws {
        let runId = makeRunId()
        let seedApp = launchApp(args: ["--unpolar-030-store-ui", "--unpolar-030-seed"])
        let seedStatus = readStatus(seedApp)
        XCTAssertTrue(seedStatus.contains("unpolar-030-app:seeded:"), "Seed failed: \(seedStatus)")

        // Launch containing app into an active write loop + staged partial temp file, then kill it (`SIGKILL`).
        let writerApp = launchApp(args: ["--unpolar-030-store-ui", "--unpolar-030-b2-interrupt"])
        let runningStatus = readStatus(writerApp)
        XCTAssertTrue(
            runningStatus.contains("unpolar-030-app:b2-running:"), "B2 start failed: \(runningStatus)")
        try? await Task.sleep(for: .milliseconds(300))
        writerApp.terminate()

        let endpoint = try FixtureLoopbackEndpoint.defaultEndpoint()
        let b2URL = try endpoint.pageURL(path: "/lifecycle-canary?scenario=store-b2&run=\(runId)")
        let host = SafariFixtureHost(endpoint: endpoint)
        try await host.start()

        let safari = XCUIApplication(bundleIdentifier: config.safariBundleIdentifier)
        if config.terminateSafariBeforeOpen {
            safari.terminate()
        }
        let safariMarker = await openAndWaitForMarker(
            safari: safari,
            url: b2URL,
            activate: config.activateAfterOpen,
            prefix: "unpolar-023-state:active:"
        )

        let reopenedApp = launchApp(args: ["--unpolar-030-store-ui", "--unpolar-030-b2-verify"])
        let verifyStatus = readStatus(reopenedApp)
        tapButton(reopenedApp, identifier: "unpolar.030.store.dump-ext")
        let extReport =
            readElementText(reopenedApp, identifier: "unpolar.030.store.ext-report", timeout: 10) ?? ""

        let requests = await host.recordedRequests()
        await host.stop()
        cleanupApp(reopenedApp)

        attachText(verifyStatus, name: "\(config.platformLabel)-030-b2-reopen-app.txt", to: testCase)
        attachText(extReport, name: "\(config.platformLabel)-030-b2-ext-report.txt", to: testCase)
        try assertB2DurabilityResults(
            verifyStatus: verifyStatus,
            safariMarker: safariMarker,
            extReport: extReport,
            requests: requests
        )
    }

    private static func assertB2DurabilityResults(
        verifyStatus: String,
        safariMarker: String?,
        extReport: String,
        requests: [FixtureRequestRecord]
    ) throws {
        XCTAssertTrue(
            verifyStatus.contains("unpolar-030-app:b2-verified:"), "Reopened app failed: \(verifyStatus)")
        XCTAssertTrue(verifyStatus.contains(":fds=0"), "Reopened app leaked FDs: \(verifyStatus)")
        let appRev = extractIntField(from: verifyStatus, key: "rev") ?? 0
        let appMaxAcked = extractIntField(from: verifyStatus, key: "maxAcked") ?? 0
        XCTAssertGreaterThanOrEqual(appMaxAcked, 2, "Killed writer must acknowledge >= 2 commits before kill")
        XCTAssertGreaterThanOrEqual(appRev, appMaxAcked, "Reopened app lost an acknowledged revision")
        let unwrappedSafari = try XCTUnwrap(safariMarker, "Missing Safari B2 marker")
        XCTAssertTrue(unwrappedSafari.contains(":active:"), "Extension B2 check failed: \(unwrappedSafari)")
        XCTAssertTrue(extReport.contains("\"passed\":true"), "Extension B2 report failed: \(extReport)")
        XCTAssertTrue(extReport.contains("\"tornReads\":0"), "Extension B2 saw corruption: \(extReport)")
        let extRev = extractJSONInt(from: extReport, key: "observedRevision") ?? 0
        let extMaxAcked = extractJSONInt(from: extReport, key: "maxAckedRevision") ?? 0
        XCTAssertGreaterThanOrEqual(extMaxAcked, 2)
        XCTAssertGreaterThanOrEqual(extRev, extMaxAcked, "Extension B2 lost an acknowledged revision")
        XCTAssertTrue(
            extReport.contains("\"openFDsInsideContainer\":0"), "Extension B2 leaked FDs: \(extReport)")
        assertLoopbackSyntheticOnly(requests)
    }

    /// B3, B4, B5: Acknowledged records survive restart of both processes; unavailable storage fails typed;
    /// bounded reads cap returned records in both containing app and real `.appex`.
    @MainActor static func runB3B4B5RestartUnavailableAndBoundedReads(
        in testCase: XCTestCase,
        config: PlatformConfig
    ) async throws {
        let runId = makeRunId()
        let seedApp = launchApp(args: ["--unpolar-030-store-ui", "--unpolar-030-seed"])
        let seedStatus = readStatus(seedApp)
        XCTAssertTrue(seedStatus.contains("unpolar-030-app:seeded:"), "Seed failed: \(seedStatus)")
        let seedPid = extractIntField(from: seedStatus, key: "pid")
        seedApp.terminate()

        let endpoint = try FixtureLoopbackEndpoint.defaultEndpoint()
        let host = SafariFixtureHost(endpoint: endpoint)
        try await host.start()
        let markers = try await probeB3B4B5InSafari(endpoint: endpoint, runId: runId, config: config)

        let restartedApp = launchApp(args: ["--unpolar-030-store-ui", "--unpolar-030-verify"])
        let verifyStatus = readStatus(restartedApp)
        let restartedPid = extractIntField(from: verifyStatus, key: "pid")

        tapButton(restartedApp, identifier: "unpolar.030.store.b4b5")
        let b4b5Status = readStatus(restartedApp)

        tapButton(restartedApp, identifier: "unpolar.030.store.dump-ext")
        let extReport =
            readElementText(restartedApp, identifier: "unpolar.030.store.ext-report", timeout: 10) ?? ""

        let requests = await host.recordedRequests()
        await host.stop()
        cleanupApp(restartedApp)

        let outcome = B3B4B5Outcome(
            seedPid: seedPid,
            restartedPid: restartedPid,
            verifyStatus: verifyStatus,
            b4b5Status: b4b5Status,
            b3Marker: markers.b3Marker,
            b4Marker: markers.b4Marker,
            b5Marker: markers.b5Marker,
            extReport: extReport,
            requests: requests
        )
        assertB3B4B5Results(outcome, config: config, in: testCase)
    }
}

extension StoreQualificationRunner {
    private struct B3B4B5SafariMarkers {
        let b3Marker: String?
        let b4Marker: String?
        let b5Marker: String?
    }

    @MainActor private static func probeB3B4B5InSafari(
        endpoint: FixtureLoopbackEndpoint,
        runId: String,
        config: PlatformConfig
    ) async throws -> B3B4B5SafariMarkers {
        let b3URL = try endpoint.pageURL(path: "/lifecycle-canary?scenario=store-b3&run=\(runId)")
        let b4URL = try endpoint.pageURL(path: "/lifecycle-canary?scenario=store-b4&run=\(runId)")
        let b5URL = try endpoint.pageURL(path: "/lifecycle-canary?scenario=store-b5&run=\(runId)")
        let safari = XCUIApplication(bundleIdentifier: config.safariBundleIdentifier)
        safari.terminate()
        let b3Marker = await openAndWaitForMarker(
            safari: safari,
            url: b3URL,
            activate: config.activateAfterOpen,
            prefix: "unpolar-023-state:active:rev=1:on:"
        )
        let b4Marker = await openAndWaitForMarker(
            safari: safari,
            url: b4URL,
            activate: config.activateAfterOpen,
            prefix: "unpolar-023-state:active:rev=404:on:"
        )
        let b5Marker = await openAndWaitForMarker(
            safari: safari,
            url: b5URL,
            activate: config.activateAfterOpen,
            prefix: "unpolar-023-state:active:rev=505:on:"
        )
        return B3B4B5SafariMarkers(b3Marker: b3Marker, b4Marker: b4Marker, b5Marker: b5Marker)
    }

    private struct B3B4B5Outcome {
        let seedPid: Int?
        let restartedPid: Int?
        let verifyStatus: String
        let b4b5Status: String
        let b3Marker: String?
        let b4Marker: String?
        let b5Marker: String?
        let extReport: String
        let requests: [FixtureRequestRecord]
    }

    @MainActor private static func assertB3B4B5Results(
        _ outcome: B3B4B5Outcome,
        config: PlatformConfig,
        in testCase: XCTestCase
    ) {
        attachText(outcome.verifyStatus, name: "\(config.platformLabel)-030-b3-app.txt", to: testCase)
        attachText(outcome.b4b5Status, name: "\(config.platformLabel)-030-b4b5-app.txt", to: testCase)
        attachText(outcome.extReport, name: "\(config.platformLabel)-030-b5-ext-report.txt", to: testCase)

        XCTAssertNotEqual(outcome.seedPid, outcome.restartedPid, "B3 must restart the containing app process")
        XCTAssertTrue(
            outcome.verifyStatus.contains("unpolar-030-app:verified:")
                && outcome.verifyStatus.contains(":filters=12:")
                && outcome.verifyStatus.contains(":siteState=8:")
                && outcome.verifyStatus.contains(":fds=0"),
            "Restarted app B3 verification failed: \(outcome.verifyStatus)"
        )
        XCTAssertTrue(
            outcome.b4b5Status.contains("unpolar-030-app:b4b5:unavail=1:filters=5/12:seen=3/8:fds=0"),
            "App B4/B5 verification failed: \(outcome.b4b5Status)"
        )
        XCTAssertTrue((outcome.b3Marker ?? "").contains(":active:"), "Extension B3 failed")
        XCTAssertTrue((outcome.b4Marker ?? "").contains(":active:"), "Extension B4 failed")
        XCTAssertTrue((outcome.b5Marker ?? "").contains(":active:"), "Extension B5 failed")
        XCTAssertTrue(outcome.extReport.contains("\"passed\":true"), "Extension B5 report failed")
        XCTAssertTrue(
            outcome.extReport.contains("\"boundedFiltersCount\":5"), "Extension B5 filters bound failed")
        XCTAssertTrue(outcome.extReport.contains("\"boundedSeenCount\":3"), "Extension B5 seen bound failed")
        XCTAssertTrue(outcome.extReport.contains("\"openFDsInsideContainer\":0"), "Extension B5 leaked FDs")
        assertLoopbackSyntheticOnly(outcome.requests)
    }
}

extension StoreQualificationRunner {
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

    @MainActor private static func openInSafari(_ safari: XCUIApplication, url: URL, activate: Bool) {
        safari.open(url)
        if activate {
            safari.activate()
        }
    }

    @MainActor private static func openAndWaitForMarker(
        safari: XCUIApplication,
        url: URL,
        activate: Bool,
        prefix: String
    ) async -> String? {
        openInSafari(safari, url: url, activate: activate)
        if let found = await waitForText(in: safari.webViews, prefix: prefix, timeout: 10) {
            return found
        }
        openInSafari(safari, url: url, activate: activate)
        return await waitForText(in: safari.webViews, prefix: prefix, timeout: 15)
    }

    @MainActor private static func readStatus(_ app: XCUIApplication) -> String {
        readElementText(app, identifier: "unpolar.030.store.status", timeout: 15) ?? ""
    }

}

extension StoreQualificationRunner {
    @MainActor private static func waitForAppStatus(
        _ app: XCUIApplication,
        prefix: String,
        timeout: TimeInterval
    ) async -> String {
        let deadline = Date().addingTimeInterval(timeout)
        var latest = ""
        while Date() < deadline {
            latest = readElementText(app, identifier: "unpolar.030.store.status", timeout: 2) ?? ""
            if latest.hasPrefix(prefix) {
                return latest
            }
            try? await Task.sleep(for: .milliseconds(200))
        }
        return latest
    }

    @MainActor private static func tapButton(_ app: XCUIApplication, identifier: String) {
        let button = app.buttons[identifier].firstMatch
        XCTAssertTrue(button.waitForExistence(timeout: 10), "Missing button '\(identifier)'")
        button.tap()
    }

    @MainActor private static func cleanupApp(_ app: XCUIApplication) {
        app.activate()
        tapButton(app, identifier: "unpolar.030.store.cleanup")
        let cleaned = readStatus(app)
        XCTAssertTrue(
            cleaned.contains("unpolar-030-app:cleaned:leftover=0"),
            "Cleanup left unexpected App Group entries: \(cleaned)"
        )
        app.terminate()
    }

    @MainActor private static func readElementText(
        _ app: XCUIApplication,
        identifier: String,
        timeout: TimeInterval
    ) -> String? {
        let element = app.staticTexts[identifier].firstMatch
        guard element.waitForExistence(timeout: timeout) else { return nil }
        #if os(macOS)
            if let value = element.value as? String, !value.isEmpty {
                return value
            }
        #endif
        return element.label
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
                if element.label.hasPrefix(prefix) {
                    return element.label
                }
                if let value = element.value as? String, value.hasPrefix(prefix) {
                    return value
                }
            }
            try? await Task.sleep(for: .milliseconds(250))
        }
        return nil
    }

    private static func extractIntField(from text: String, key: String) -> Int? {
        let token = "\(key)="
        for part in text.split(separator: ":") where part.hasPrefix(token) {
            return Int(part.dropFirst(token.count))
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
        print("[030-TRACE] \(name): \(text)")
        let attachment = XCTAttachment(string: text)
        attachment.name = name
        attachment.lifetime = .keepAlways
        testCase.add(attachment)
    }
}
