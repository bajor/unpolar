import Foundation
import XCTest

private struct InvalidDecisionFields {
    let timeout: String
    let window: String
    let cache: String
}

/// Shared accessibility-tree XCUITest journey runner for task 040 across iOS/iPadOS and macOS
/// (`040-bdd` B1–B6, A1–A2). Drives the real containing app through native accessibility APIs
/// against an isolated per-test sandbox App Group directory and fixture site catalog.
enum SiteSettingsJourneyRunner {
    enum Platform {
        case ios
        case macos
    }

    private static let fixtureCatalogJSON = #"""
        {
          "schema": 1,
          "sites": [
            {
              "siteId": "alpha",
              "name": "Alpha",
              "matches": [
                {
                  "pattern": "https://alpha.example/*",
                  "registrableDomain": "alpha.example",
                  "canonicalDomain": "alpha.example"
                }
              ],
              "reads": ["post text"]
            },
            {
              "siteId": "beta",
              "name": "Beta",
              "matches": [
                {
                  "pattern": "https://beta.example/*",
                  "registrableDomain": "beta.example",
                  "canonicalDomain": "beta.example"
                }
              ],
              "reads": ["post captions"]
            }
          ]
        }
        """#

    private static let betaFilterRevisionJSON =
        #"{"filterRevision":1,"filters":[{"active":true,"domain":"beta.example","#
        + #""filterId":"flt-beta","questionIds":["q-1"]}],"schemaVersion":1}"#

    private static let popupRev3JSON =
        #"{"globalFilteringEnabled":true,"preferencesRevision":3,"schemaVersion":1,"#
        + #""siteChoices":[{"enabled":true,"siteId":"alpha"},{"enabled":false,"siteId":"beta"}]}"#

    private static let invalidDecisionCases: [InvalidDecisionFields] = [
        InvalidDecisionFields(timeout: "2", window: "10", cache: "2000"),
        InvalidDecisionFields(timeout: "9223372036854776", window: "10", cache: "2000"),
        InvalidDecisionFields(timeout: "5", window: "11", cache: "2000"),
        InvalidDecisionFields(timeout: "5", window: "10", cache: "10001"),
    ]

    /// B1, B2, B3, B5, A1, A2: Site toggles, extension-role conflict recovery, relaunch
    /// persistence after termination, and zero immediate-push claim.
    @MainActor static func runSiteSwitchesConflictAndRelaunch(platform: Platform) throws {
        let sandboxSubdir = makeSandboxSubdir("b1-b3-b5")
        let launchArgs =
            baseArgs(sandboxSubdir: sandboxSubdir, safariAccess: "alpha:granted,beta:granted")
            + ["--unpolar-fixture-popup-commit-after-rev=1:beta:off"]
        let app = launchAndOpenSettings(args: launchArgs, platform: platform)
        defer { app.terminate() }

        assertTextContains(
            app, id: "unpolar.sites.reads.alpha", expected: "Reads: post text", platform: platform)
        assertTextContains(
            app, id: "unpolar.settings.preferencesRevision", expected: "Revision 0", platform: platform)

        verifyB1ToggleAndB5Copy(app: app, platform: platform)
        verifyB3ConflictRecovery(app: app, platform: platform)

        // B2 & A2: Terminate app (assert 0 running app processes), popup commits rev 3, relaunch.
        app.terminate()
        XCTAssertEqual(app.state, .notRunning, "A2: containing app must not remain running after terminate")
        let relaunchArgs =
            baseArgs(sandboxSubdir: sandboxSubdir, safariAccess: "alpha:granted,beta:granted")
            + [
                "--unpolar-fixture-cleanup-on-done",
                seedSensitiveArg(
                    fileName: slotFileName(stem: "user-preferences.v1", slot: 3),
                    json: popupRev3JSON
                ),
            ]
        let relaunched = launchAndOpenSettings(args: relaunchArgs, platform: platform)
        defer { relaunched.terminate() }
        waitForText(
            relaunched, id: "unpolar.settings.preferencesRevision", expected: "Revision 3", platform: platform
        )
        assertTextContains(
            relaunched, id: "unpolar.sites.status.beta", expected: "Off. unpolar reads nothing here.",
            platform: platform)
        tapButton(relaunched, id: "unpolar.settings.done", platform: platform)
    }

    /// B4: Denied and unknown Safari access show the same wording and Safari guidance as the popup.
    @MainActor static func runSafariAccessGuidance(platform: Platform) throws {
        let sandboxSubdir = makeSandboxSubdir("b4")
        let launchArgs =
            baseArgs(sandboxSubdir: sandboxSubdir, safariAccess: "alpha:notGranted,beta:unknown")
            + [
                "--unpolar-fixture-cleanup-on-done",
                seedSensitiveArg(
                    fileName: slotFileName(stem: "filter-revision.v1", slot: 1),
                    json: betaFilterRevisionJSON
                ),
            ]
        let app = launchAndOpenSettings(args: launchArgs, platform: platform)
        defer { app.terminate() }

        assertTextContains(
            app, id: "unpolar.sites.status.alpha",
            expected: "On, but Safari has not allowed unpolar here. Allow it in Safari to start.",
            platform: platform
        )
        assertTextContains(
            app, id: "unpolar.sites.guidance.alpha", expected: "Allow unpolar in Safari Settings",
            platform: platform)
        assertTextContains(
            app, id: "unpolar.sites.status.beta", expected: "On where Safari allows unpolar.",
            platform: platform)
        assertTextContains(
            app, id: "unpolar.settings.safariGuidance", expected: "Allow unpolar in Safari Settings",
            platform: platform)
        tapButton(app, id: "unpolar.settings.done", platform: platform)
    }

    /// B6: Fresh DecisionSettings defaults, out-of-range refusal, window=3 commit + relaunch
    /// persistence, zero sync/collection, and accessible info sheets explaining timeout,
    /// lookahead/idle prefetch, and cache bounds/eviction.
    @MainActor static func runDecisionSettingsValidationAndInfo(platform: Platform) throws {
        let sandboxSubdir = makeSandboxSubdir("b6")
        let launchArgs = baseArgs(sandboxSubdir: sandboxSubdir, safariAccess: "alpha:granted,beta:granted")
        let app = launchAndOpenSettings(args: launchArgs, platform: platform)
        defer { app.terminate() }

        scrollToElement(app, id: "unpolar.settings.decisionWait.save", platform: platform)
        assertB6InitialDefaultsAndNoCollection(app: app, platform: platform)
        assertB6OutOfRangeRefusals(app: app, platform: platform)
        assertB6ValidWindowCommitAndInfoSheets(app: app, platform: platform)

        // Verify DecisionSettings revision 1 + window=3 persist across relaunch in Sensitive/.
        app.terminate()
        let relaunched = launchAndOpenSettings(
            args: launchArgs + ["--unpolar-fixture-cleanup-on-done"], platform: platform)
        defer { relaunched.terminate() }
        scrollToElement(relaunched, id: "unpolar.settings.decisionWait.save", platform: platform)
        XCTAssertEqual(readFieldValue(relaunched, id: "unpolar.settings.decisionWait.timeout.field"), "5")
        XCTAssertEqual(readFieldValue(relaunched, id: "unpolar.settings.decisionWait.window.field"), "3")
        XCTAssertEqual(readFieldValue(relaunched, id: "unpolar.settings.decisionWait.cache.field"), "2000")
        assertTextContains(
            relaunched, id: "unpolar.settings.decisionWait.revision",
            expected: "Device settings revision 1", platform: platform
        )
        tapButton(relaunched, id: "unpolar.settings.done", platform: platform)
    }
}

extension SiteSettingsJourneyRunner {
    @MainActor private static func verifyB1ToggleAndB5Copy(
        app: XCUIApplication,
        platform: Platform
    ) {
        toggleControl(app, id: "unpolar.sites.toggle.alpha", platform: platform)
        waitForText(
            app, id: "unpolar.settings.preferencesRevision", expected: "Revision 1", platform: platform)
        assertTextContains(
            app, id: "unpolar.sites.status.alpha", expected: "Off. unpolar reads nothing here.",
            platform: platform)

        let activationText = readText(app, id: "unpolar.settings.activationNote", platform: platform)
            .lowercased()
        let offText = readText(app, id: "unpolar.sites.status.alpha", platform: platform).lowercased()
        for forbidden in ["at once", "immediately", "instantly", "right away"] {
            XCTAssertFalse(activationText.contains(forbidden), "Forbidden immediate claim: \(activationText)")
            XCTAssertFalse(offText.contains(forbidden), "Forbidden immediate claim: \(offText)")
        }
    }

    @MainActor private static func verifyB3ConflictRecovery(
        app: XCUIApplication,
        platform: Platform
    ) {
        // The extension-role hook already committed rev 2 (beta: off) in Sensitive/ while Settings
        // remained at rev 1; toggling Alpha now submits expectedRevision=1 and must hit conflict.
        toggleControl(app, id: "unpolar.sites.toggle.alpha", platform: platform)
        waitForText(
            app, id: "unpolar.settings.conflict.banner", expected: "revision 2", platform: platform)
        assertTextContains(
            app, id: "unpolar.settings.preferencesRevision", expected: "Revision 2", platform: platform)
        assertTextContains(
            app, id: "unpolar.sites.status.alpha", expected: "Off. unpolar reads nothing here.",
            platform: platform)
        assertTextContains(
            app, id: "unpolar.sites.status.beta", expected: "Off. unpolar reads nothing here.",
            platform: platform)
    }

    @MainActor private static func assertB6InitialDefaultsAndNoCollection(
        app: XCUIApplication,
        platform: Platform
    ) {
        XCTAssertEqual(readFieldValue(app, id: "unpolar.settings.decisionWait.timeout.field"), "5")
        XCTAssertEqual(readFieldValue(app, id: "unpolar.settings.decisionWait.window.field"), "10")
        XCTAssertEqual(readFieldValue(app, id: "unpolar.settings.decisionWait.cache.field"), "2000")
        assertTextContains(
            app, id: "unpolar.settings.decisionWait.revision", expected: "Device settings revision 0",
            platform: platform)
        assertTextContains(
            app, id: "unpolar.settings.decisionWait.deviceOnly", expected: "never synced",
            platform: platform)
        for switchEl in app.switches.allElementsBoundByIndex {
            XCTAssertFalse(
                switchEl.label.lowercased().contains("collect"),
                "Forbidden collection switch found: \(switchEl.label)"
            )
        }
    }

    @MainActor private static func assertB6OutOfRangeRefusals(
        app: XCUIApplication,
        platform: Platform
    ) {
        for invalid in invalidDecisionCases {
            replaceField(
                app, id: "unpolar.settings.decisionWait.timeout.field", value: invalid.timeout,
                platform: platform)
            replaceField(
                app, id: "unpolar.settings.decisionWait.window.field", value: invalid.window,
                platform: platform)
            replaceField(
                app, id: "unpolar.settings.decisionWait.cache.field", value: invalid.cache,
                platform: platform)
            tapButton(app, id: "unpolar.settings.decisionWait.save", platform: platform)
            waitForText(
                app, id: "unpolar.settings.decisionWait.error", expected: "Refused", platform: platform)
            assertTextContains(
                app, id: "unpolar.settings.decisionWait.revision", expected: "Device settings revision 0",
                platform: platform)
        }
    }

    @MainActor private static func assertB6ValidWindowCommitAndInfoSheets(
        app: XCUIApplication,
        platform: Platform
    ) {
        replaceField(app, id: "unpolar.settings.decisionWait.timeout.field", value: "5", platform: platform)
        replaceField(app, id: "unpolar.settings.decisionWait.window.field", value: "3", platform: platform)
        replaceField(app, id: "unpolar.settings.decisionWait.cache.field", value: "2000", platform: platform)
        tapButton(app, id: "unpolar.settings.decisionWait.save", platform: platform)
        waitForText(
            app, id: "unpolar.settings.decisionWait.revision", expected: "Device settings revision 1",
            platform: platform)

        verifyInfoButton(
            app, id: "unpolar.settings.decisionWait.timeout.info",
            requiredSubstrings: ["expired", "late result"], platform: platform)
        verifyInfoButton(
            app, id: "unpolar.settings.decisionWait.window.info",
            requiredSubstrings: ["visible", "3", "idle"], platform: platform)
        verifyInfoButton(
            app, id: "unpolar.settings.decisionWait.cache.info",
            requiredSubstrings: ["2.0 mib", "evict"], platform: platform)
    }

    private static func slotFileName(stem: String, slot: Int64) -> String {
        let digits = String(slot)
        let padCount = max(0, 20 - digits.count)
        return "\(stem).r\(String(repeating: "0", count: padCount))\(digits).json"
    }

    private static func makeSandboxSubdir(_ suffix: String) -> String {
        "unpolar-040-ui-\(suffix)-\(UUID().uuidString)"
    }

    private static func seedSensitiveArg(fileName: String, json: String) -> String {
        let b64 = Data(json.utf8).base64EncodedString()
        return "--unpolar-fixture-seed-sensitive=\(fileName):\(b64)"
    }

    private static func baseArgs(sandboxSubdir: String, safariAccess: String) -> [String] {
        let catalogB64 = Data(fixtureCatalogJSON.utf8).base64EncodedString()
        return [
            "-AppleLanguages", "(en)",
            "--unpolar-fixture-mode",
            "--unpolar-app-group-sandbox-subdir=\(sandboxSubdir)",
            "--unpolar-fixture-catalog-base64=\(catalogB64)",
            "--unpolar-fixture-accept-consent",
            "--unpolar-fixture-model-readiness=ready",
            "--unpolar-fixture-safari-access=\(safariAccess)",
        ]
    }

    @MainActor private static func launchAndOpenSettings(
        args: [String],
        platform: Platform
    ) -> XCUIApplication {
        let app = XCUIApplication()
        app.launchArguments = args
        app.launch()
        #if os(macOS)
            app.activate()
        #endif
        tapButton(app, id: "unpolar.settings.open", platform: platform)
        let root = app.descendants(matching: .any)["unpolar.settings.root"]
        XCTAssertTrue(
            root.waitForExistence(timeout: 15),
            "Settings screen did not appear. Hierarchy:\n\(app.debugDescription)"
        )
        return app
    }

    @MainActor private static func tapButton(_ app: XCUIApplication, id: String, platform: Platform) {
        let button = app.buttons[id].firstMatch
        scrollToElement(app, id: id, platform: platform)
        XCTAssertTrue(button.waitForExistence(timeout: 10), "Missing button '\(id)'")
        #if os(macOS)
            button.click()
        #else
            button.tap()
        #endif
    }

    @MainActor private static func toggleControl(_ app: XCUIApplication, id: String, platform: Platform) {
        scrollToElement(app, id: id, platform: platform)
        let target =
            app.switches[id].firstMatch.exists ? app.switches[id].firstMatch : app.checkBoxes[id].firstMatch
        XCTAssertTrue(target.waitForExistence(timeout: 10), "Missing toggle '\(id)'")
        #if os(macOS)
            target.click()
        #else
            let nested = target.switches.firstMatch
            if nested.exists {
                nested.tap()
            } else {
                target.coordinate(withNormalizedOffset: CGVector(dx: 1.0, dy: 0.5))
                    .withOffset(CGVector(dx: -26, dy: 0))
                    .tap()
            }
        #endif
    }

    @MainActor private static func replaceField(
        _ app: XCUIApplication,
        id: String,
        value: String,
        platform: Platform
    ) {
        scrollToElement(app, id: id, platform: platform)
        let field = app.textFields[id].firstMatch
        XCTAssertTrue(field.waitForExistence(timeout: 10), "Missing textField '\(id)'")
        #if os(macOS)
            field.click()
            field.typeKey("a", modifierFlags: .command)
            field.typeText(value)
        #else
            field.tap()
            let existing = (field.value as? String) ?? ""
            if !existing.isEmpty {
                let deletes = String(repeating: XCUIKeyboardKey.delete.rawValue, count: existing.count + 2)
                field.typeText(deletes)
            }
            field.typeText(value)
        #endif
    }

    @MainActor private static func readFieldValue(_ app: XCUIApplication, id: String) -> String {
        let field = app.textFields[id].firstMatch
        XCTAssertTrue(
            field.waitForExistence(timeout: 10),
            "Missing textField '\(id)'. Hierarchy:\n\(app.debugDescription)"
        )
        return ((field.value as? String) ?? field.label).trimmingCharacters(in: .whitespacesAndNewlines)
    }

    @MainActor private static func readText(
        _ app: XCUIApplication,
        id: String,
        platform: Platform
    ) -> String {
        scrollToElement(app, id: id, platform: platform)
        let textElement = app.staticTexts[id].firstMatch
        XCTAssertTrue(
            textElement.waitForExistence(timeout: 10),
            "Missing staticText '\(id)'. Hierarchy:\n\(app.debugDescription)"
        )
        return platform == .macos ? ((textElement.value as? String) ?? textElement.label) : textElement.label
    }

    @MainActor private static func assertTextContains(
        _ app: XCUIApplication,
        id: String,
        expected: String,
        platform: Platform
    ) {
        let text = readText(app, id: id, platform: platform)
        XCTAssertTrue(text.contains(expected), "Expected '\(id)' to contain '\(expected)', got '\(text)'")
    }

    @MainActor private static func waitForText(
        _ app: XCUIApplication,
        id: String,
        expected: String,
        platform: Platform
    ) {
        scrollToElement(app, id: id, platform: platform)
        let textElement = app.staticTexts[id].firstMatch
        XCTAssertTrue(textElement.waitForExistence(timeout: 10), "Missing staticText '\(id)'")
        let deadline = Date().addingTimeInterval(10)
        while Date() < deadline {
            let text = (platform == .macos ? (textElement.value as? String) : nil) ?? textElement.label
            if text.contains(expected) { return }
            RunLoop.current.run(until: Date().addingTimeInterval(0.1))
        }
        let finalText = (platform == .macos ? (textElement.value as? String) : nil) ?? textElement.label
        XCTFail("Timed out waiting for '\(id)' to contain '\(expected)', got '\(finalText)'")
    }

    @MainActor private static func scrollToElement(
        _ app: XCUIApplication,
        id: String,
        platform: Platform
    ) {
        let targetElement = app.descendants(matching: .any)[id].firstMatch
        #if os(iOS)
            scrollIOSToElement(app, targetElement: targetElement)
        #else
            _ = platform
            scrollMacOSToElement(app, targetElement: targetElement, id: id)
        #endif
    }

    #if os(iOS)
        @MainActor private static func scrollIOSToElement(
            _ app: XCUIApplication,
            targetElement: XCUIElement
        ) {
            if targetElement.exists && targetElement.isHittable { return }
            for _ in 0..<5 {
                if targetElement.exists && targetElement.isHittable { return }
                app.swipeUp()
            }
            for _ in 0..<5 {
                if targetElement.exists && targetElement.isHittable { return }
                app.swipeDown()
            }
        }
    #else
        @MainActor private static func scrollMacOSToElement(
            _ app: XCUIApplication,
            targetElement: XCUIElement,
            id: String
        ) {
            let scrollView = app.scrollViews.firstMatch
            guard scrollView.exists else { return }
            for deltaY in [CGFloat(-300), CGFloat(300)] {
                for _ in 0..<6 {
                    if isVisibleInsideMacOSScrollView(targetElement, id: id, scrollView: scrollView) {
                        return
                    }
                    scrollView.scroll(byDeltaX: 0, deltaY: deltaY)
                }
            }
        }

        @MainActor private static func isVisibleInsideMacOSScrollView(
            _ targetElement: XCUIElement,
            id: String,
            scrollView: XCUIElement
        ) -> Bool {
            guard targetElement.exists && targetElement.isHittable else { return false }
            guard scrollView.descendants(matching: .any)[id].firstMatch.exists else { return true }
            let scrollFrame = scrollView.frame
            let targetFrame = targetElement.frame
            return targetFrame.minY >= scrollFrame.minY && targetFrame.maxY <= scrollFrame.maxY
        }
    #endif

    @MainActor private static func verifyInfoButton(
        _ app: XCUIApplication,
        id: String,
        requiredSubstrings: [String],
        platform: Platform
    ) {
        tapButton(app, id: id, platform: platform)
        let body = readText(app, id: "unpolar.settings.info.body", platform: platform).lowercased()
        for sub in requiredSubstrings {
            XCTAssertTrue(body.contains(sub), "Info sheet for '\(id)' missing '\(sub)': \(body)")
        }
        tapButton(app, id: "unpolar.settings.info.done", platform: platform)
    }
}
