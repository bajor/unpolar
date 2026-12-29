import Foundation
import XCTest

/// Shared physical-Safari lifecycle qualification runner for Task 023 (`B1`–`B6`, `A3`).
/// Uses only the isolated `127.0.0.1:41973` synthetic loopback host (`020a`) and `#if DEBUG` canary controls.
enum SafariLifecycleCanaryRunner {
    struct PlatformConfig {
        let platformLabel: String
        let safariBundleIdentifier: String
        let appBundleIdentifier: String
        let terminateSafariBeforeOpen: Bool
        let activateAfterOpen: Bool
    }

    @MainActor static func runB1PermissionsAndBadge(
        in testCase: XCTestCase,
        config: PlatformConfig
    ) async throws {
        let runId = makeRunId()
        let endpoint = try FixtureLoopbackEndpoint.defaultEndpoint()
        let probeURL = try endpoint.pageURL(
            path: "/lifecycle-canary?scenario=b1-permissions-badge&keepBadge=1&run=\(runId)"
        )
        let clearURL = try endpoint.pageURL(path: "/lifecycle-canary?scenario=clear-badge&run=\(runId)")
        let host = SafariFixtureHost(endpoint: endpoint)
        try await host.start()
        var traceText: String?
        var popupText: String?
        var popupTrace: String?
        let safari = XCUIApplication(bundleIdentifier: config.safariBundleIdentifier)
        if config.terminateSafariBeforeOpen {
            safari.terminate()
        }
        openInSafari(safari, url: probeURL, activate: config.activateAfterOpen)

        let doneText = await waitForText(in: safari.webViews, prefix: "unpolar-023-b1-done", timeout: 20)
        let b1Completed = doneText != nil
        if b1Completed {
            traceText = await waitForText(in: safari.webViews, prefix: "unpolar-023-b1:", timeout: 10)
            attachScreen(name: "\(config.platformLabel)-023-b1-badge-screen.png", to: testCase)

            popupText = await openExtensionPopup(
                in: safari, platformLabel: config.platformLabel, testCase: testCase)
            let dumpURL = try endpoint.pageURL(path: "/lifecycle-canary?scenario=dump-trace&run=\(runId)")
            openInSafari(safari, url: dumpURL, activate: config.activateAfterOpen)
            popupTrace = await waitForText(in: safari.webViews, prefix: "unpolar-023-trace:", timeout: 15)

            openInSafari(safari, url: clearURL, activate: config.activateAfterOpen)
            _ = await waitForText(in: safari.webViews, prefix: "unpolar-023-badge-cleared", timeout: 15)
            #if os(iOS)
                try await verifyB5UnsupportedTabPopup(
                    in: safari, endpoint: endpoint, platformLabel: config.platformLabel, testCase: testCase
                )
            #endif
        }
        let requests = await host.recordedRequests()
        await host.stop()
        let outcome = B1Outcome(
            probeURL: probeURL,
            completed: b1Completed,
            traceText: traceText,
            popupText: popupText,
            popupTrace: popupTrace,
            requests: requests
        )
        try assertB1Results(outcome, config: config, in: testCase)
    }

    private struct B1Outcome {
        let probeURL: URL
        let completed: Bool
        let traceText: String?
        let popupText: String?
        let popupTrace: String?
        let requests: [FixtureRequestRecord]
    }

    @MainActor private static func assertB1Results(
        _ outcome: B1Outcome,
        config: PlatformConfig,
        in testCase: XCTestCase
    ) throws {
        attachText(
            outcome.traceText ?? "missing", name: "\(config.platformLabel)-023-b1-trace.txt", to: testCase)
        attachText(
            outcome.popupText ?? "missing", name: "\(config.platformLabel)-023-b1-popup.txt", to: testCase)
        attachText(
            outcome.popupTrace ?? "missing",
            name: "\(config.platformLabel)-023-b1-popup-trace.txt",
            to: testCase
        )
        attachRequests(outcome.requests, name: "\(config.platformLabel)-023-b1-requests.json", to: testCase)
        XCTAssertTrue(outcome.completed, "B1 canary did not complete on \(outcome.probeURL)")
        let unwrapped = try XCTUnwrap(outcome.traceText, "Missing B1 permissions/badge trace")
        XCTAssertTrue(
            unwrapped.contains("\"manifestHasOptionalHostPermissions\":false"),
            "R1 manifest must not declare optional host grants: \(unwrapped)"
        )
        XCTAssertTrue(
            unwrapped.contains("\"hasPermissionsContains\":true"),
            "Expected permissions.contains API in Safari: \(unwrapped)"
        )
        #if os(iOS)
            XCTAssertTrue(
                (outcome.popupTrace ?? "").contains("\"popupOpenedCount\":1")
                    || (outcome.popupText ?? "").hasPrefix("unpolar-023-popup:"),
                "Expected live Safari popup probe on \(config.platformLabel); popup=\(outcome.popupText ?? "nil")"
            )
        #endif
        assertLoopbackSyntheticOnly(outcome.requests)
    }

    @MainActor static func runB2ConcurrentAndWindowIds(
        in testCase: XCTestCase,
        config: PlatformConfig
    ) async throws {
        let runId = makeRunId()
        let app = launchSeededCanaryApp(runId: runId)
        let (host, urls) = try await startHostOrCleanup(
            app: app,
            paths: [
                "/lifecycle-canary?scenario=b2-concurrent&holdMs=800&run=\(runId)",
                "/lifecycle-canary?scenario=dump-trace&run=\(runId)",
            ]
        )

        let safari = XCUIApplication(bundleIdentifier: config.safariBundleIdentifier)
        if config.terminateSafariBeforeOpen {
            safari.terminate()
        }
        openInSafari(safari, url: urls[0], activate: config.activateAfterOpen)

        let jsTrace = await waitForText(in: safari.webViews, prefix: "unpolar-023-b2:", timeout: 25)
        attachText(jsTrace ?? "missing", name: "\(config.platformLabel)-023-b2-js-trace.txt", to: testCase)

        app.activate()
        tapButton(app, identifier: "unpolar.023.canary.dump-trace")
        let nativeTrace = readElementText(app, identifier: "unpolar.023.canary.trace", timeout: 10)
        attachText(
            nativeTrace ?? "missing", name: "\(config.platformLabel)-023-b2-native-trace.txt", to: testCase)

        openInSafari(safari, url: urls[1], activate: config.activateAfterOpen)
        let bgTrace = await waitForText(in: safari.webViews, prefix: "unpolar-023-trace:", timeout: 15)
        attachText(
            bgTrace ?? "missing", name: "\(config.platformLabel)-023-b2-window-trace.txt", to: testCase)

        let requests = await host.recordedRequests()
        await host.stop()
        cleanupAndAssertZeroLeftovers(app)

        let unwrappedJS = try XCTUnwrap(jsTrace, "Missing B2 concurrent native messaging trace")
        XCTAssertTrue(
            unwrappedJS.contains("\"observedConcurrency\":\"concurrent\"")
                || unwrappedJS.contains("\"observedConcurrency\":\"serialized\""),
            "Expected definitive concurrency classification, got: \(unwrappedJS)"
        )
        XCTAssertTrue(
            (nativeTrace ?? "").contains("req-023-b2-warmup-\(runId)"),
            "Expected native beginRequest trace for Warmup, got: \(nativeTrace ?? "nil")"
        )
        assertLoopbackSyntheticOnly(requests)
    }

    @MainActor static func runB3SideBySideMacOS(
        in testCase: XCTestCase,
        config: PlatformConfig
    ) async throws {
        let runId = makeRunId()
        let app = launchSeededCanaryApp(runId: runId)
        let (host, urls) = try await startHostOrCleanup(
            app: app,
            paths: [
                "/lifecycle-canary?scenario=b3&run=\(runId)",
                "/lifecycle-canary?scenario=b3-stale-batch&staleRev=1&run=\(runId)",
                "/lifecycle-canary?scenario=dump-trace&run=\(runId)",
            ]
        )
        let (b3URL, staleBatchURL, dumpURL) = (urls[0], urls[1], urls[2])

        let safari = XCUIApplication(bundleIdentifier: config.safariBundleIdentifier)
        openInSafari(safari, url: b3URL, activate: config.activateAfterOpen)
        let initial = await waitForText(
            in: safari.webViews, prefix: "unpolar-023-state:active:rev=1:on:", timeout: 20)

        var refreshed: String?
        var staleResult: String?
        var bgTrace: String?
        if initial != nil {
            app.activate()
            tapButton(app, identifier: "unpolar.023.canary.site-off")
            assertAppStatus(app, contains: "unpolar-023-app:wrote:rev=2:siteOn=false")

            safari.activate()
            refreshed = await waitForText(
                in: safari.webViews, prefix: "unpolar-023-state:inert:rev=2:off:", timeout: 15)
            openInSafari(safari, url: staleBatchURL, activate: config.activateAfterOpen)
            staleResult = await waitForText(
                in: safari.webViews,
                prefix: "unpolar-023-b3-stale-done:stopAndReveal:rev=2",
                timeout: 15
            )
            openInSafari(safari, url: dumpURL, activate: config.activateAfterOpen)
            bgTrace = await waitForText(in: safari.webViews, prefix: "unpolar-023-trace:", timeout: 15)
        }
        let requests = await host.recordedRequests()
        await host.stop()
        cleanupAndAssertZeroLeftovers(app)

        attachText(refreshed ?? "missing", name: "\(config.platformLabel)-023-b3-refresh.txt", to: testCase)
        attachText(bgTrace ?? "missing", name: "\(config.platformLabel)-023-b3-trace.txt", to: testCase)
        XCTAssertNotNil(initial, "B3 initial fixture page must become active at rev=1")
        XCTAssertNotNil(refreshed, "B3 Safari page did not refresh to inert rev=2 on focus return")
        XCTAssertNotNil(staleResult, "B3 native stale ItemBatch must return stopAndReveal and rev=2")
        assertLoopbackSyntheticOnly(requests)
    }
}

extension SafariLifecycleCanaryRunner {
    @MainActor static func runB4CachedBackgroundNewTab(
        in testCase: XCTestCase,
        config: PlatformConfig
    ) async throws {
        let runId = makeRunId()
        let app = launchSeededCanaryApp(runId: runId)
        let (host, urls) = try await startHostOrCleanup(
            app: app,
            paths: [
                "/lifecycle-canary?scenario=b4-t1&run=\(runId)",
                "/lifecycle-canary?scenario=b4-t2&run=\(runId)",
            ]
        )
        let (tab1URL, tab2URL) = (urls[0], urls[1])

        let safari = XCUIApplication(bundleIdentifier: config.safariBundleIdentifier)
        if config.terminateSafariBeforeOpen {
            safari.terminate()
        }
        openInSafari(safari, url: tab1URL, activate: config.activateAfterOpen)
        let tab1State = await waitForText(
            in: safari.webViews, prefix: "unpolar-023-state:active:rev=1:on:", timeout: 20)
        var tab2State: String?
        if tab1State != nil {
            app.activate()
            tapButton(app, identifier: "unpolar.023.canary.site-off")
            assertAppStatus(app, contains: "unpolar-023-app:wrote:rev=2:siteOn=false")
            openInSafari(safari, url: tab2URL, activate: config.activateAfterOpen)
            tab2State = await waitForText(
                in: safari.webViews, prefix: "unpolar-023-state:inert:rev=2:off:", timeout: 20)
        }
        let requests = await host.recordedRequests()
        await host.stop()
        cleanupAndAssertZeroLeftovers(app)

        attachText(tab1State ?? "missing", name: "\(config.platformLabel)-023-b4-tab1.txt", to: testCase)
        attachText(tab2State ?? "missing", name: "\(config.platformLabel)-023-b4-tab2.txt", to: testCase)
        let tab1Text = try XCTUnwrap(tab1State, "B4 Tab 1 must start active at rev=1")
        let tab2Text = try XCTUnwrap(tab2State, "B4 Tab 2 must read durable rev=2 (off), not cached rev=1")
        let bg1 = extractField(from: tab1Text, key: "bg")
        let bg2 = extractField(from: tab2Text, key: "bg")
        attachText(
            "bg1=\(bg1 ?? "nil") bg2=\(bg2 ?? "nil")",
            name: "\(config.platformLabel)-023-b4-bgids.txt",
            to: testCase
        )
        XCTAssertNotNil(bg1, "B4 Tab 1 must report a live background instance ID")
        XCTAssertEqual(bg1, bg2, "B4 requires the same live cached background across Tab 1 and Tab 2")
        assertLoopbackSyntheticOnly(requests)
    }

    @MainActor static func runB5ReturnToSafariMobile(
        in testCase: XCTestCase,
        config: PlatformConfig
    ) async throws {
        let runId = makeRunId()
        let app = launchSeededCanaryApp(runId: runId)
        let (host, urls) = try await startHostOrCleanup(
            app: app,
            paths: [
                "/lifecycle-canary?scenario=b5&run=\(runId)",
                "/lifecycle-canary?scenario=dump-trace&run=\(runId)",
            ]
        )
        let (b5URL, dumpURL) = (urls[0], urls[1])

        let safari = XCUIApplication(bundleIdentifier: config.safariBundleIdentifier)
        if config.terminateSafariBeforeOpen {
            safari.terminate()
        }
        openInSafari(safari, url: b5URL, activate: config.activateAfterOpen)
        let initial = await waitForText(
            in: safari.webViews, prefix: "unpolar-023-state:active:rev=1:on:", timeout: 20)
        var refreshed: String?
        var trace: String?
        if initial != nil {
            app.activate()
            tapButton(app, identifier: "unpolar.023.canary.site-off")
            assertAppStatus(app, contains: "unpolar-023-app:wrote:rev=2:siteOn=false")

            safari.activate()
            refreshed = await waitForText(
                in: safari.webViews, prefix: "unpolar-023-state:inert:rev=2:off:", timeout: 20)
            openInSafari(safari, url: dumpURL, activate: config.activateAfterOpen)
            trace = await waitForText(in: safari.webViews, prefix: "unpolar-023-trace:", timeout: 15)
        }
        let requests = await host.recordedRequests()
        await host.stop()
        cleanupAndAssertZeroLeftovers(app)

        attachText(refreshed ?? "missing", name: "\(config.platformLabel)-023-b5-refresh.txt", to: testCase)
        attachText(trace ?? "missing", name: "\(config.platformLabel)-023-b5-trace.txt", to: testCase)
        XCTAssertNotNil(initial, "B5 page must start active at rev=1")
        XCTAssertNotNil(refreshed, "B5 mobile return-to-Safari did not refresh page to inert rev=2")
        assertLoopbackSyntheticOnly(requests)
    }

    @MainActor private static func verifyB5UnsupportedTabPopup(
        in safari: XCUIApplication,
        endpoint: FixtureLoopbackEndpoint,
        platformLabel: String,
        testCase: XCTestCase
    ) async throws {
        let feedURL = try endpoint.pageURL(path: "/feed")
        openInSafari(safari, url: feedURL, activate: false)
        let heading = safari.webViews.staticTexts[SafariFixtureHost.syntheticHeading].firstMatch
        XCTAssertTrue(heading.waitForExistence(timeout: 20), "Expected synthetic page at \(feedURL)")
        let (button, summary) = findUnpolarButton(in: safari)
        attachText(summary, name: "\(platformLabel)-039-b5-toolbar-buttons.txt", to: testCase)
        let unwrappedButton = try XCTUnwrap(button, "Missing unpolar Safari toolbar button for 039 B5")
        unwrappedButton.tap()
        let unsupportedPrefixes = [
            "This page is not supported by unpolar.",
            "Ta strona nie jest obsługiwana przez unpolar.",
        ]
        let unsupportedText = await waitForAnyText(
            in: safari.webViews,
            prefixes: unsupportedPrefixes,
            timeout: 8
        )
        let hasCurrentSite =
            safari.webViews.staticTexts["Current site"].exists
            || safari.webViews.staticTexts["Bieżąca strona"].exists
        attachScreen(name: "\(platformLabel)-039-b5-popup-screen.png", to: testCase)
        attachText(unsupportedText ?? "missing", name: "\(platformLabel)-039-b5-popup-text.txt", to: testCase)
        let observed = try XCTUnwrap(
            unsupportedText,
            "Expected real Safari popup on unsupported tab to display unsupported-page message (039 B5)"
        )
        XCTAssertTrue(
            unsupportedPrefixes.contains { observed.contains($0) },
            "Unexpected unsupported-page text: \(observed)"
        )
        XCTAssertFalse(hasCurrentSite, "Unsupported tab popup must not show a current-site entry (039 B5)")
    }

    @MainActor static func runB6ContainingAppClosed(
        in testCase: XCTestCase,
        config: PlatformConfig
    ) async throws {
        let runId = makeRunId()
        let app = launchSeededCanaryApp(runId: runId)
        app.terminate()
        assertContainingAppClosed(app, bundleIdentifier: config.appBundleIdentifier)

        let endpoint = try FixtureLoopbackEndpoint.defaultEndpoint()
        let b6StateURL = try endpoint.pageURL(path: "/lifecycle-canary?scenario=b6&run=\(runId)")
        let b6ConcurrentURL = try endpoint.pageURL(
            path: "/lifecycle-canary?scenario=b2-concurrent&holdMs=500&run=b6-\(runId)"
        )
        let host = SafariFixtureHost(endpoint: endpoint)
        try await host.start()

        let safari = XCUIApplication(bundleIdentifier: config.safariBundleIdentifier)
        if config.terminateSafariBeforeOpen {
            safari.terminate()
        }
        openInSafari(safari, url: b6StateURL, activate: config.activateAfterOpen)
        let stateText = await waitForText(
            in: safari.webViews, prefix: "unpolar-023-state:active:rev=1:on:", timeout: 20)
        var b2Text: String?
        if stateText != nil {
            openInSafari(safari, url: b6ConcurrentURL, activate: config.activateAfterOpen)
            b2Text = await waitForText(in: safari.webViews, prefix: "unpolar-023-b2:", timeout: 20)
        }
        let requests = await host.recordedRequests()
        await host.stop()

        assertContainingAppClosed(app, bundleIdentifier: config.appBundleIdentifier)
        let cleanupApp = launchCanaryApp(args: ["--unpolar-023-canary-ui", "--unpolar-023-canary-cleanup"])
        assertAppStatus(cleanupApp, contains: "unpolar-023-app:cleaned:leftover=0")
        cleanupApp.terminate()

        attachText(stateText ?? "missing", name: "\(config.platformLabel)-023-b6-state.txt", to: testCase)
        attachText(b2Text ?? "missing", name: "\(config.platformLabel)-023-b6-concurrent.txt", to: testCase)
        XCTAssertNotNil(stateText, "B6 page must read durable rev=1 while containing app is closed")
        XCTAssertNotNil(b2Text, "B6 concurrent probe must succeed with containing app closed")
        assertLoopbackSyntheticOnly(requests)
    }
}

extension SafariLifecycleCanaryRunner {
    // MARK: - Private Helpers

    private static func makeRunId() -> String {
        String(UUID().uuidString.prefix(8)).lowercased()
    }

    @MainActor private static func launchSeededCanaryApp(runId: String) -> XCUIApplication {
        let app = launchCanaryApp(
            args: [
                "--unpolar-023-canary-ui",
                "--unpolar-023-canary-write-state",
                "--unpolar-023-rev", "1",
                "--unpolar-023-site-on", "true",
                "--unpolar-023-run-id", runId,
            ]
        )
        assertAppStatus(app, contains: "unpolar-023-app:wrote:rev=1:siteOn=true")
        return app
    }

    @MainActor private static func startHostOrCleanup(
        app: XCUIApplication,
        paths: [String]
    ) async throws -> (SafariFixtureHost, [URL]) {
        do {
            let endpoint = try FixtureLoopbackEndpoint.defaultEndpoint()
            let urls = try paths.map { try endpoint.pageURL(path: $0) }
            let host = SafariFixtureHost(endpoint: endpoint)
            try await host.start()
            return (host, urls)
        } catch {
            cleanupAndAssertZeroLeftovers(app)
            throw error
        }
    }

    @MainActor private static func launchCanaryApp(args: [String]) -> XCUIApplication {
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

    @MainActor private static func assertAppStatus(_ app: XCUIApplication, contains expected: String) {
        let text = readElementText(app, identifier: "unpolar.023.canary.status", timeout: 10) ?? ""
        XCTAssertTrue(
            text.contains(expected), "Expected canary status containing '\(expected)', got '\(text)'")
    }

    @MainActor private static func tapButton(_ app: XCUIApplication, identifier: String) {
        let button = app.buttons[identifier].firstMatch
        XCTAssertTrue(button.waitForExistence(timeout: 10), "Missing canary button '\(identifier)'")
        button.tap()
    }

    @MainActor private static func cleanupAndAssertZeroLeftovers(_ app: XCUIApplication) {
        app.activate()
        tapButton(app, identifier: "unpolar.023.canary.cleanup")
        assertAppStatus(app, contains: "unpolar-023-app:cleaned:leftover=0")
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
        await waitForAnyText(in: webViews, prefixes: [prefix], timeout: timeout)
    }

    @MainActor private static func waitForAnyText(
        in webViews: XCUIElementQuery,
        prefixes: [String],
        timeout: TimeInterval
    ) async -> String? {
        let deadline = Date().addingTimeInterval(timeout)
        let hasPrefix: (String) -> Bool = { text in prefixes.contains(where: { text.hasPrefix($0) }) }
        while Date() < deadline {
            for element in webViews.staticTexts.allElementsBoundByIndex {
                #if os(macOS)
                    if let value = element.value as? String, hasPrefix(value) {
                        return value
                    }
                #endif
                let label = element.label
                if hasPrefix(label) {
                    return label
                }
                if let value = element.value as? String, hasPrefix(value) {
                    return value
                }
            }
            try? await Task.sleep(for: .milliseconds(250))
        }
        return nil
    }

    private static func extractField(from marker: String, key: String) -> String? {
        let token = "\(key)="
        for part in marker.split(separator: ":") where part.hasPrefix(token) {
            return String(part.dropFirst(token.count))
        }
        return nil
    }

    @MainActor private static func assertContainingAppClosed(
        _ containingApp: XCUIApplication,
        bundleIdentifier: String
    ) {
        XCTAssertEqual(containingApp.state, .notRunning, "Containing app must remain closed (B6).")
        #if os(macOS)
            XCTAssertTrue(
                NSRunningApplication.runningApplications(withBundleIdentifier: bundleIdentifier).isEmpty,
                "Containing macOS app process must remain closed (B6)."
            )
        #endif
    }

    private static func assertLoopbackSyntheticOnly(_ requests: [FixtureRequestRecord]) {
        XCTAssertFalse(requests.isEmpty, "Fixture host must record loopback requests")
        XCTAssertTrue(
            requests.allSatisfy { $0.isLoopbackHost && !$0.hasRequestBody },
            "Unexpected non-loopback or non-synthetic traffic: \(requests)"
        )
    }

    @MainActor private static func attachScreen(name: String, to testCase: XCTestCase) {
        let screenshot = XCUIScreen.main.screenshot()
        let imgAttachment = XCTAttachment(screenshot: screenshot)
        imgAttachment.name = name
        imgAttachment.lifetime = .keepAlways
        testCase.add(imgAttachment)
    }

    @MainActor private static func findUnpolarButton(in safari: XCUIApplication) -> (XCUIElement?, String) {
        #if os(macOS)
            let candidates = safari.windows.firstMatch.toolbars.buttons.allElementsBoundByIndex
        #else
            let candidates = safari.buttons.allElementsBoundByIndex
        #endif
        var labels: [String] = []
        var match: XCUIElement?
        for button in candidates {
            let label = button.label
            let title = button.title
            let id = button.identifier
            labels.append("[\(label)|\(title)|\(id)]")
            if match == nil, matchesUnpolar(label: label, title: title, id: id) {
                match = button
            }
        }
        return (match, labels.joined(separator: ", "))
    }

    private static func matchesUnpolar(label: String, title: String, id: String) -> Bool {
        label.localizedCaseInsensitiveContains("unpolar")
            || title.localizedCaseInsensitiveContains("unpolar")
            || id.localizedCaseInsensitiveContains("unpolar")
    }

    @MainActor private static func openExtensionPopup(
        in safari: XCUIApplication,
        platformLabel: String,
        testCase: XCTestCase
    ) async -> String? {
        let (button, summary) = findUnpolarButton(in: safari)
        attachText(summary, name: "\(platformLabel)-023-b1-toolbar-buttons.txt", to: testCase)
        guard let button, button.exists else { return nil }
        #if os(macOS)
            button.click()
        #else
            button.tap()
        #endif
        let popupText = await waitForText(in: safari.webViews, prefix: "unpolar-023-popup:", timeout: 6)
        attachScreen(name: "\(platformLabel)-023-b1-popup-screen.png", to: testCase)
        #if os(macOS)
            safari.typeKey(.escape, modifierFlags: [])
        #endif
        return popupText
    }

    @MainActor private static func attachText(_ text: String, name: String, to testCase: XCTestCase) {
        print("[023-TRACE] \(name): \(text)")
        let attachment = XCTAttachment(string: text)
        attachment.name = name
        attachment.lifetime = .keepAlways
        testCase.add(attachment)
    }

    @MainActor private static func attachRequests(
        _ requests: [FixtureRequestRecord],
        name: String,
        to testCase: XCTestCase
    ) {
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
        guard let data = try? encoder.encode(requests), let text = String(bytes: data, encoding: .utf8) else {
            return
        }
        attachText(text, name: name, to: testCase)
    }
}

extension SafariLifecycleCanaryRunner {
    @MainActor static func run042B4SideBySideMacOS(
        in testCase: XCTestCase,
        config: PlatformConfig
    ) async throws {
        let runId = makeRunId()
        let app = launchSeededCanaryApp(runId: runId)
        let (host, urls) = try await startHostOrCleanup(
            app: app,
            paths: ["/page-activation-canary?scenario=b4&run=\(runId)"]
        )

        let safari = XCUIApplication(bundleIdentifier: config.safariBundleIdentifier)
        openInSafari(safari, url: urls[0], activate: config.activateAfterOpen)
        let initial = await waitForText(
            in: safari.webViews,
            prefix: "unpolar-042-state:active:rev=1:reads=1:obs=1:ctrl=1:post=0:",
            timeout: 20
        )

        var refreshed: String?
        if initial != nil {
            app.activate()
            tapButton(app, identifier: "unpolar.023.canary.site-off")
            assertAppStatus(app, contains: "unpolar-023-app:wrote:rev=2:siteOn=false")
            safari.activate()
            refreshed = await waitForText(
                in: safari.webViews,
                prefix: "unpolar-042-state:inert:rev=2:reads=1:obs=0:ctrl=0:post=0:",
                timeout: 15
            )
        }
        let requests = await host.recordedRequests()
        await host.stop()
        cleanupAndAssertZeroLeftovers(app)

        attachText(initial ?? "missing", name: "\(config.platformLabel)-042-b4-initial.txt", to: testCase)
        attachText(refreshed ?? "missing", name: "\(config.platformLabel)-042-b4-refreshed.txt", to: testCase)
        XCTAssertNotNil(initial, "042 B4 fixture page must activate at rev=1 with 1 read and 1 control")
        XCTAssertNotNil(refreshed, "042 B4 Safari page must drop to inert rev=2 with 0 post-refresh reads")
        assertLoopbackSyntheticOnly(requests)
    }

    @MainActor static func run042B5CachedBackgroundNewTab(
        in testCase: XCTestCase,
        config: PlatformConfig
    ) async throws {
        let runId = makeRunId()
        let app = launchSeededCanaryApp(runId: runId)
        let (host, urls) = try await startHostOrCleanup(
            app: app,
            paths: [
                "/page-activation-canary?scenario=b5-t1&run=\(runId)",
                "/page-activation-canary?scenario=b5-t2&run=\(runId)",
            ]
        )

        let safari = XCUIApplication(bundleIdentifier: config.safariBundleIdentifier)
        if config.terminateSafariBeforeOpen {
            safari.terminate()
        }
        openInSafari(safari, url: urls[0], activate: config.activateAfterOpen)
        let tab1State = await waitForText(
            in: safari.webViews,
            prefix: "unpolar-042-state:active:rev=1:reads=1:obs=1:ctrl=1:post=0:",
            timeout: 20
        )

        var tab2State: String?
        if tab1State != nil {
            app.activate()
            tapButton(app, identifier: "unpolar.023.canary.site-off")
            assertAppStatus(app, contains: "unpolar-023-app:wrote:rev=2:siteOn=false")
            openInSafari(safari, url: urls[1], activate: config.activateAfterOpen)
            tab2State = await waitForText(
                in: safari.webViews,
                prefix: "unpolar-042-state:inert:rev=2:reads=0:obs=0:ctrl=0:post=0:",
                timeout: 20
            )
        }
        let requests = await host.recordedRequests()
        await host.stop()
        cleanupAndAssertZeroLeftovers(app)

        attachText(tab1State ?? "missing", name: "\(config.platformLabel)-042-b5-tab1.txt", to: testCase)
        attachText(tab2State ?? "missing", name: "\(config.platformLabel)-042-b5-tab2.txt", to: testCase)
        let tab1Text = try XCTUnwrap(tab1State, "042 B5 Tab 1 must activate at rev=1")
        let tab2Text = try XCTUnwrap(tab2State, "042 B5 Tab 2 must stay inert at rev=2 with 0 reads")
        let bg1 = extractField(from: tab1Text, key: "bg")
        let bg2 = extractField(from: tab2Text, key: "bg")
        XCTAssertNotNil(bg1, "042 B5 Tab 1 must report a live background instance ID")
        XCTAssertEqual(bg1, bg2, "042 B5 requires the same cached live background across Tab 1 and Tab 2")
        assertLoopbackSyntheticOnly(requests)
    }
}
