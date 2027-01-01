import Foundation
import XCTest

private struct InvalidDecisionFields {
    let timeout: String
    let window: String
    let lookahead: String
    let maxVisible: String
    let cap: String
    let cache: String
}

/// Shared accessibility-tree XCUITest journey runner for tasks 040 & 040a across iOS/iPadOS and macOS
/// (`040-bdd` B1–B6, `040a-bdd` B1–B5, A1–A2). Drives the real containing app through native
/// accessibility APIs against an isolated per-test sandbox App Group directory and fixture site catalog.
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

    private static let seededStatsG0JSON =
        #"{"cacheCapacityEntries":2000,"cacheCurrentEntries":400,"cacheEvictions":30,"#
        + #""cacheHits":10,"cacheMisses":25,"capPerMinuteDeferCount":6,"decodedCount":25,"#
        + #""expiredBeforeStartCount":2,"governorStepDownCount":4,"lateCacheOnlyCount":8,"#
        + #""lateDimmedCount":3,"latencyBuckets":[0,2,4,4,4,6,4,1],"memoryCacheDropCount":2,"#
        + #""onTimeCount":14,"prefetchedEnteredViewportCount":2,"prefetchedOffScreenCount":20,"#
        + #""resetGeneration":0,"schemaVersion":1,"thermalOrLowPowerPauseCount":1,"#
        + #""totalDecodeMs":135000,"visibleWaitedForDecodeCount":12}"#

    /// 040 B1, B2, B3, B5, A1, A2: Site toggles, extension-role conflict recovery, relaunch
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
        leaveSettingsForCleanup(relaunched, platform: platform)
    }

    /// 040 B4: Denied and unknown Safari access show the same wording and Safari guidance as the popup.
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
        leaveSettingsForCleanup(app, platform: platform)
    }

    /// 040 B6 + 040a B1, B2, B3: Top-level Settings has zero DecisionSettings fields and shows
    /// `Advanced` (`Default` -> `Custom`); Advanced validates all 7 controls, info sheets,
    /// persistence across relaunch, and confirmation-gated Reset to defaults (Cancel vs Confirm).
    @MainActor static func runDecisionSettingsValidationAndInfo(platform: Platform) throws {
        let sandboxSubdir = makeSandboxSubdir("040a-b1-b3")
        let launchArgs = baseArgs(sandboxSubdir: sandboxSubdir, safariAccess: "alpha:granted,beta:granted")
        let app = launchAndOpenSettings(args: launchArgs, platform: platform)
        defer { app.terminate() }

        // 040a B1: Zero DecisionSettings fields at top level; single Advanced row displays Default.
        XCTAssertFalse(
            app.textFields["unpolar.settings.decisionWait.timeout.field"].exists,
            "040a B1: DecisionSettings fields must not appear at top-level Settings"
        )
        assertAdvancedBadge(app, expected: "Default", platform: platform)
        openAdvanced(app, platform: platform)

        assertInitialDefaultsAndNoCollection(app: app, platform: platform)
        // 040a B5: Fresh install renders empty Tuning Stats with zero hints.
        assertTextContains(
            app, id: "unpolar.settings.tuningStats.empty",
            expected: "No on-device classifications recorded yet", platform: platform)
        XCTAssertFalse(app.staticTexts["unpolar.settings.tuningStats.hint.0"].exists)
        assertOutOfRangeRefusals(app: app, platform: platform)
        assertValidCustomCommitAndInfoSheets(app: app, platform: platform)

        // 040a B1: Navigating back to top-level Settings shows Custom immediately.
        navigateBackFromAdvanced(app, platform: platform)
        assertAdvancedBadge(app, expected: "Custom", platform: platform)

        // Verify MAX endpoints across relaunch, then commit & verify MIN endpoints across relaunch (B1 & B2).
        app.terminate()
        verifyMaxAndCommitMinEndpoints(launchArgs: launchArgs, platform: platform)

        let relaunchedMin = launchAndOpenSettings(
            args: launchArgs + ["--unpolar-fixture-cleanup-on-done"], platform: platform)
        defer { relaunchedMin.terminate() }
        assertAdvancedBadge(relaunchedMin, expected: "Custom", platform: platform)
        openAdvanced(relaunchedMin, platform: platform)
        assertPersistedValues(
            relaunchedMin,
            values: Self.minEndpointValues,
            lateActionLabel: "Keep visible (cache only)",
            expectedRevision: 2,
            platform: platform
        )

        // 040a B3: Confirmation-gated Reset to defaults (Cancel preserves min custom; Restore Defaults resets).
        assertResetToDefaultsConfirmation(app: relaunchedMin, platform: platform)
        navigateBackFromAdvanced(relaunchedMin, platform: platform)
        assertAdvancedBadge(relaunchedMin, expected: "Default", platform: platform)
        leaveSettingsForCleanup(relaunchedMin, platform: platform)
    }

    /// 040a B5: Tuning Stats seeded g0 rendering with <=2 hints, atomic Reset stats
    /// (generation 0 -> 1), and stale g0 flush non-resurrection after relaunch.
    @MainActor static func runTuningStatsAndReset(platform: Platform) throws {
        let sandboxSubdir = makeSandboxSubdir("040a-b5-stats")
        let baseLaunch = baseArgs(sandboxSubdir: sandboxSubdir, safariAccess: "alpha:granted,beta:granted")

        // 1. Seed Sensitive/inference-stats-g0.json with 25 decoded items -> metrics + 2 hints.
        let seededArgs =
            baseLaunch + [seedSensitiveArg(fileName: "inference-stats-g0.json", json: seededStatsG0JSON)]
        let seededApp = launchAndOpenSettings(args: seededArgs, platform: platform)
        openAdvanced(seededApp, platform: platform)
        assertTextContains(
            seededApp, id: "unpolar.settings.tuningStats.speed", expected: "25 decoded", platform: platform)
        assertTextContains(
            seededApp, id: "unpolar.settings.tuningStats.timeliness", expected: "Late (not dimmed): 8",
            platform: platform)
        assertTextContains(
            seededApp, id: "unpolar.settings.tuningStats.prefetch", expected: "Scrolled into view: 10%",
            platform: platform)
        assertTextContains(
            seededApp, id: "unpolar.settings.tuningStats.hint.0", expected: "timeout", platform: platform)
        assertTextContains(
            seededApp, id: "unpolar.settings.tuningStats.hint.1", expected: "Window", platform: platform)
        XCTAssertFalse(
            seededApp.staticTexts["unpolar.settings.tuningStats.hint.2"].exists,
            "040a B5: Tuning Stats must display at most 2 hints"
        )

        // 2. Tap Refresh first -> must keep counters & hints intact (must NOT trigger Reset stats).
        tapButton(seededApp, id: "unpolar.settings.tuningStats.refresh", platform: platform)
        assertTextContains(
            seededApp, id: "unpolar.settings.tuningStats.speed", expected: "25 decoded", platform: platform)
        assertTextContains(
            seededApp, id: "unpolar.settings.tuningStats.hint.0", expected: "timeout", platform: platform)

        // 3. Tap Reset stats -> clears counters immediately & increments statsResetGeneration to 1.
        tapButton(seededApp, id: "unpolar.settings.tuningStats.reset", platform: platform)
        waitForText(
            seededApp, id: "unpolar.settings.tuningStats.empty",
            expected: "No on-device classifications recorded yet", platform: platform)
        seededApp.terminate()

        // 4. Stale .appex g0 flush after reset stays empty + verify Polish (pl) Advanced UI & all 7 (i) sheets.
        let staleFlushArgs =
            baseArgs(sandboxSubdir: sandboxSubdir, safariAccess: "alpha:granted,beta:granted", language: "pl")
            + [
                "--unpolar-fixture-cleanup-on-done",
                seedSensitiveArg(fileName: "inference-stats-g0.json", json: seededStatsG0JSON),
            ]
        let postStaleApp = launchAndOpenSettings(args: staleFlushArgs, platform: platform)
        defer { postStaleApp.terminate() }
        openAdvanced(postStaleApp, platform: platform)
        verifyAllSevenInfoSheets(postStaleApp, polish: true, platform: platform)
        assertTextContains(
            postStaleApp, id: "unpolar.settings.tuningStats.empty",
            expected: "Nie zapisano jeszcze", platform: platform)
        navigateBackFromAdvanced(postStaleApp, platform: platform)
        leaveSettingsForCleanup(postStaleApp, platform: platform)
    }
}

extension SiteSettingsJourneyRunner {
    @MainActor private static func assertAdvancedBadge(
        _ app: XCUIApplication,
        expected: String,
        platform: Platform
    ) {
        scrollToElement(app, id: "unpolar.settings.advanced.link", platform: platform)
        let badge = app.staticTexts["unpolar.settings.advanced.badge"].firstMatch
        if badge.exists {
            let text =
                (platform == .macos ? (badge.value as? String) : nil) ?? badge.label
            XCTAssertTrue(
                text.contains(expected),
                "Expected Advanced badge to contain '\(expected)', got '\(text)'"
            )
            return
        }
        let link = app.buttons["unpolar.settings.advanced.link"].firstMatch
        XCTAssertTrue(
            link.waitForExistence(timeout: 10),
            "Missing Advanced link for badge check. Hierarchy:\n\(app.debugDescription)"
        )
        let combined = "\(link.label) \((link.value as? String) ?? "")"
        XCTAssertTrue(
            combined.contains(expected),
            "Expected Advanced link label/value to contain '\(expected)', got '\(combined)'"
        )
    }

    @MainActor private static func navigateBackFromAdvanced(
        _ app: XCUIApplication,
        platform: Platform
    ) {
        let backCandidates: [XCUIElement] = [
            app.navigationBars.buttons.element(boundBy: 0),
            app.buttons["Settings"].firstMatch,
            app.buttons["Ustawienia"].firstMatch,
            app.buttons["Back"].firstMatch,
            app.buttons["Wróć"].firstMatch,
        ]
        for candidate in backCandidates where candidate.exists && candidate.isHittable {
            #if os(macOS)
                candidate.click()
            #else
                candidate.tap()
            #endif
            let advLink = app.descendants(matching: .any)["unpolar.settings.advanced.link"]
            if advLink.waitForExistence(timeout: 8) {
                return
            }
        }
        XCTFail(
            "Could not navigate back from Advanced to Settings on \(platform). Hierarchy:\n\(app.debugDescription)"
        )
    }

    @MainActor private static func openAdvanced(_ app: XCUIApplication, platform: Platform) {
        scrollToElement(app, id: "unpolar.settings.advanced.link", platform: platform)
        let link = app.buttons["unpolar.settings.advanced.link"].firstMatch
        let fallback = app.descendants(matching: .any)["unpolar.settings.advanced.link"].firstMatch
        let target = link.exists ? link : fallback
        XCTAssertTrue(
            target.waitForExistence(timeout: 10),
            "Missing Advanced navigation link. Hierarchy:\n\(app.debugDescription)"
        )
        #if os(macOS)
            target.click()
        #else
            target.tap()
        #endif
        let advRoot = app.descendants(matching: .any)["unpolar.settings.advanced.root"]
        XCTAssertTrue(
            advRoot.waitForExistence(timeout: 10),
            "Advanced settings screen did not appear. Hierarchy:\n\(app.debugDescription)"
        )
    }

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

    @MainActor private static func assertInitialDefaultsAndNoCollection(
        app: XCUIApplication,
        platform: Platform
    ) {
        XCTAssertEqual(
            readFieldValue(app, id: "unpolar.settings.decisionWait.timeout.field", platform: platform), "5")
        XCTAssertEqual(
            readFieldValue(app, id: "unpolar.settings.decisionWait.window.field", platform: platform), "10")
        XCTAssertEqual(
            readFieldValue(app, id: "unpolar.settings.decisionWait.lookahead.field", platform: platform), "3")
        XCTAssertEqual(
            readFieldValue(app, id: "unpolar.settings.decisionWait.maxVisible.field", platform: platform),
            "16")
        XCTAssertEqual(
            readFieldValue(app, id: "unpolar.settings.decisionWait.cap.field", platform: platform), "60")
        XCTAssertEqual(
            readFieldValue(app, id: "unpolar.settings.decisionWait.cache.field", platform: platform), "2000")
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

    @MainActor private static func assertOutOfRangeRefusals(
        app: XCUIApplication,
        platform: Platform
    ) {
        // B2: timeout = 0 refused leaving revision 0 unchanged.
        replaceField(
            app, id: "unpolar.settings.decisionWait.timeout.field", value: "0", platform: platform)
        tapButton(app, id: "unpolar.settings.decisionWait.save", platform: platform)
        waitForText(
            app, id: "unpolar.settings.decisionWait.error", expected: "Refused", platform: platform)
        assertTextContains(
            app, id: "unpolar.settings.decisionWait.revision", expected: "Device settings revision 0",
            platform: platform)

        // B2: lookahead (3) > window (2) refused leaving revision 0 unchanged.
        replaceField(
            app, id: "unpolar.settings.decisionWait.timeout.field", value: "5", platform: platform)
        replaceField(
            app, id: "unpolar.settings.decisionWait.window.field", value: "2", platform: platform)
        tapButton(app, id: "unpolar.settings.decisionWait.save", platform: platform)
        waitForText(
            app, id: "unpolar.settings.decisionWait.error", expected: "Refused", platform: platform)
        assertTextContains(
            app, id: "unpolar.settings.decisionWait.revision", expected: "Device settings revision 0",
            platform: platform)
    }

    private static let maxEndpointValues = InvalidDecisionFields(
        timeout: "60", window: "20", lookahead: "10", maxVisible: "16", cap: "120", cache: "10000"
    )
    private static let minEndpointValues = InvalidDecisionFields(
        timeout: "1", window: "0", lookahead: "0", maxVisible: "1", cap: "10", cache: "0"
    )

    @MainActor private static func verifyMaxAndCommitMinEndpoints(
        launchArgs: [String],
        platform: Platform
    ) {
        let relaunchedMax = launchAndOpenSettings(args: launchArgs, platform: platform)
        defer { relaunchedMax.terminate() }
        assertAdvancedBadge(relaunchedMax, expected: "Custom", platform: platform)
        openAdvanced(relaunchedMax, platform: platform)
        assertPersistedValues(
            relaunchedMax,
            values: maxEndpointValues,
            lateActionLabel: "Dim when ready",
            expectedRevision: 1,
            platform: platform
        )
        fillNumericControls(relaunchedMax, values: minEndpointValues, platform: platform)
        selectLateDecisionAction(relaunchedMax, label: "Keep visible (cache only)", platform: platform)
        tapButton(relaunchedMax, id: "unpolar.settings.decisionWait.save", platform: platform)
        waitForText(
            relaunchedMax, id: "unpolar.settings.decisionWait.revision",
            expected: "Device settings revision 2", platform: platform)
    }

    @MainActor private static func assertValidCustomCommitAndInfoSheets(
        app: XCUIApplication,
        platform: Platform
    ) {
        // Exercise MAX endpoints across all 7 controls + Dim when ready (rev 1)
        fillNumericControls(app, values: maxEndpointValues, platform: platform)
        selectLateDecisionAction(app, label: "Dim when ready", platform: platform)
        tapButton(app, id: "unpolar.settings.decisionWait.save", platform: platform)
        waitForText(
            app, id: "unpolar.settings.decisionWait.revision", expected: "Device settings revision 1",
            platform: platform)

        verifyAllSevenInfoSheets(app, polish: false, platform: platform)
    }

    @MainActor private static func verifyAllSevenInfoSheets(
        _ app: XCUIApplication,
        polish: Bool,
        platform: Platform
    ) {
        let specs: [(String, [String])] =
            polish
            ? [
                ("unpolar.settings.decisionWait.timeout.info", ["1 do 60"]),
                ("unpolar.settings.decisionWait.lateAction.info", ["limicie czasu"]),
                ("unpolar.settings.decisionWait.window.info", ["widoczne wpisy"]),
                ("unpolar.settings.decisionWait.lookahead.info", ["poniżej ekranu"]),
                ("unpolar.settings.decisionWait.maxVisible.info", ["widocznych wpisów"]),
                ("unpolar.settings.decisionWait.cap.info", ["niebuforowanych"]),
                ("unpolar.settings.decisionWait.cache.info", ["pamięć podręczną"]),
            ]
            : [
                ("unpolar.settings.decisionWait.timeout.info", ["1 to 60", "late result"]),
                ("unpolar.settings.decisionWait.lateAction.info", ["dim when ready", "manual reveals"]),
                ("unpolar.settings.decisionWait.window.info", ["visible posts"]),
                ("unpolar.settings.decisionWait.lookahead.info", ["below the viewport"]),
                ("unpolar.settings.decisionWait.maxVisible.info", ["visible posts"]),
                ("unpolar.settings.decisionWait.cap.info", ["uncached posts"]),
                ("unpolar.settings.decisionWait.cache.info", ["least-recently-used"]),
            ]
        for (id, required) in specs {
            verifyInfoButton(app, id: id, requiredSubstrings: required, platform: platform)
        }
    }

    @MainActor private static func selectLateDecisionAction(
        _ app: XCUIApplication,
        label: String,
        platform: Platform
    ) {
        scrollToElement(app, id: "unpolar.settings.decisionWait.lateAction.picker", platform: platform)
        #if os(macOS)
            let option = app.radioButtons[label].firstMatch
            ensureExists(option, "Missing macOS lateDecisionAction option '\(label)'")
            option.click()
        #else
            let option = app.buttons[label].firstMatch
            ensureExists(option, "Missing iOS lateDecisionAction option '\(label)'")
            option.tap()
        #endif
    }

    @MainActor private static func assertLateDecisionActionSelected(
        _ app: XCUIApplication,
        label: String,
        platform: Platform
    ) {
        scrollToElement(app, id: "unpolar.settings.decisionWait.lateAction.picker", platform: platform)
        #if os(macOS)
            let option = app.radioButtons[label].firstMatch
            ensureExists(option, "Missing macOS lateDecisionAction option '\(label)'")
            XCTAssertTrue(
                option.isSelected || (option.value as? Int) == 1,
                "Expected lateDecisionAction '\(label)' to be selected on macOS"
            )
        #else
            let option = app.buttons[label].firstMatch
            ensureExists(option, "Missing iOS lateDecisionAction option '\(label)'")
            XCTAssertTrue(
                option.isSelected,
                "Expected lateDecisionAction '\(label)' to be selected on iOS"
            )
        #endif
    }

    @MainActor private static func assertResetToDefaultsConfirmation(
        app: XCUIApplication,
        platform: Platform
    ) {
        tapButton(app, id: "unpolar.settings.decisionWait.reset", platform: platform)
        let cancelBtn = findDialogButton(
            app, id: "unpolar.settings.decisionWait.reset.cancel", fallbackLabel: "Cancel")
        XCTAssertTrue(
            cancelBtn.waitForExistence(timeout: 10),
            "040a B3: Confirmation dialog Cancel button did not appear. Hierarchy:\n\(app.debugDescription)"
        )
        #if os(macOS)
            cancelBtn.click()
        #else
            cancelBtn.tap()
        #endif
        // Cancel must preserve min-endpoint custom values and revision 2.
        assertTextContains(
            app, id: "unpolar.settings.decisionWait.revision", expected: "Device settings revision 2",
            platform: platform)
        XCTAssertEqual(
            readFieldValue(app, id: "unpolar.settings.decisionWait.cache.field", platform: platform), "0")

        // Tap Reset to defaults again and confirm Restore Defaults.
        tapButton(app, id: "unpolar.settings.decisionWait.reset", platform: platform)
        let confirmBtn = findDialogButton(
            app, id: "unpolar.settings.decisionWait.reset.confirm", fallbackLabel: "Restore Defaults")
        XCTAssertTrue(
            confirmBtn.waitForExistence(timeout: 10),
            "040a B3: Confirmation dialog Restore Defaults button did not appear."
        )
        #if os(macOS)
            confirmBtn.click()
        #else
            confirmBtn.tap()
        #endif
        waitForText(
            app, id: "unpolar.settings.decisionWait.revision", expected: "Device settings revision 3",
            platform: platform)
        XCTAssertEqual(
            readFieldValue(app, id: "unpolar.settings.decisionWait.cache.field", platform: platform), "2000")
        XCTAssertEqual(
            readFieldValue(app, id: "unpolar.settings.decisionWait.timeout.field", platform: platform), "5")
        assertLateDecisionActionSelected(app, label: "Keep visible (cache only)", platform: platform)
    }

    @MainActor private static func findDialogButton(
        _ app: XCUIApplication,
        id: String,
        fallbackLabel: String
    ) -> XCUIElement {
        let byId = app.buttons[id].firstMatch
        if byId.exists { return byId }
        let byLabel = app.buttons[fallbackLabel].firstMatch
        if byLabel.waitForExistence(timeout: 5) { return byLabel }
        return byId
    }

    @MainActor private static func assertPersistedValues(
        _ app: XCUIApplication,
        values: InvalidDecisionFields,
        lateActionLabel: String,
        expectedRevision: Int,
        platform: Platform
    ) {
        let expected: [(String, String)] = [
            ("unpolar.settings.decisionWait.timeout.field", values.timeout),
            ("unpolar.settings.decisionWait.window.field", values.window),
            ("unpolar.settings.decisionWait.lookahead.field", values.lookahead),
            ("unpolar.settings.decisionWait.maxVisible.field", values.maxVisible),
            ("unpolar.settings.decisionWait.cap.field", values.cap),
            ("unpolar.settings.decisionWait.cache.field", values.cache),
        ]
        assertLateDecisionActionSelected(app, label: lateActionLabel, platform: platform)
        for (id, value) in expected {
            XCTAssertEqual(readFieldValue(app, id: id, platform: platform), value)
        }
        assertTextContains(
            app, id: "unpolar.settings.decisionWait.revision",
            expected: "Device settings revision \(expectedRevision)", platform: platform
        )
    }

    @MainActor private static func fillNumericControls(
        _ app: XCUIApplication,
        values: InvalidDecisionFields,
        platform: Platform
    ) {
        let fields: [(String, String)] = [
            ("unpolar.settings.decisionWait.timeout.field", values.timeout),
            ("unpolar.settings.decisionWait.window.field", values.window),
            ("unpolar.settings.decisionWait.lookahead.field", values.lookahead),
            ("unpolar.settings.decisionWait.maxVisible.field", values.maxVisible),
            ("unpolar.settings.decisionWait.cap.field", values.cap),
            ("unpolar.settings.decisionWait.cache.field", values.cache),
        ]
        for (id, value) in fields {
            replaceField(app, id: id, value: value, platform: platform)
        }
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

    private static func baseArgs(
        sandboxSubdir: String,
        safariAccess: String,
        language: String = "en"
    ) -> [String] {
        let catalogB64 = Data(fixtureCatalogJSON.utf8).base64EncodedString()
        return [
            "-AppleLanguages", "(\(language))",
            "--unpolar-fixture-mode",
            "--unpolar-app-group-sandbox-subdir=\(sandboxSubdir)",
            "--unpolar-fixture-catalog-base64=\(catalogB64)",
            "--unpolar-fixture-accept-consent",
            "--unpolar-fixture-model-readiness=ready",
            "--unpolar-fixture-safari-access=\(safariAccess)",
        ]
    }

    @MainActor private static func ensureExists(
        _ element: XCUIElement,
        timeout: TimeInterval = 10,
        _ message: @autoclosure () -> String
    ) {
        if element.exists { return }
        XCTAssertTrue(element.waitForExistence(timeout: timeout), message())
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
        ensureExists(
            root, timeout: 15, "Settings screen did not appear. Hierarchy:\n\(app.debugDescription)")
        return app
    }

    @MainActor private static func leaveSettingsForCleanup(_ app: XCUIApplication, platform: Platform) {
        let doneBtn = app.buttons["unpolar.settings.done"].firstMatch
        if doneBtn.exists && doneBtn.isHittable {
            #if os(macOS)
                doneBtn.click()
            #else
                doneBtn.tap()
            #endif
            return
        }
        let candidates: [XCUIElement] = [
            app.tabBars.buttons["Filters"].firstMatch,
            app.tabBars.buttons["Filtry"].firstMatch,
            app.radioButtons["Filters"].firstMatch,
            app.radioButtons["Filtry"].firstMatch,
            app.buttons["Filters"].firstMatch,
            app.buttons["Filtry"].firstMatch,
            app.tabs["Filters"].firstMatch,
            app.tabs["Filtry"].firstMatch,
        ]
        for candidate in candidates where candidate.exists {
            #if os(macOS)
                candidate.click()
            #else
                candidate.tap()
            #endif
            let filtersRoot = app.descendants(matching: .any)["unpolar.shell.filters.root"].firstMatch
            if filtersRoot.waitForExistence(timeout: 10) {
                return
            }
        }
        XCTFail(
            "Could not leave Settings tab for fixture cleanup on \(platform). Hierarchy:\n\(app.debugDescription)"
        )
    }

    @MainActor private static func tapButton(_ app: XCUIApplication, id: String, platform: Platform) {
        let button = app.buttons[id].firstMatch
        scrollToElement(app, element: button, id: id, platform: platform)
        ensureExists(button, "Missing button '\(id)'")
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
        ensureExists(target, "Missing toggle '\(id)'")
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
        let field = app.textFields[id].firstMatch
        scrollToElement(app, element: field, id: id, platform: platform)
        ensureExists(field, "Missing textField '\(id)'")
        let existing = ((field.value as? String) ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
        if existing == value { return }
        #if os(macOS)
            field.click()
            field.typeKey("a", modifierFlags: .command)
            field.typeText(value)
        #else
            focusIOSTextField(field)
            if !existing.isEmpty {
                let deletes = String(repeating: XCUIKeyboardKey.delete.rawValue, count: existing.count)
                field.typeText(deletes)
            }
            field.typeText(value)
        #endif
    }

    #if os(iOS)
        @MainActor private static func focusIOSTextField(_ field: XCUIElement) {
            for attempt in 0..<4 {
                if attempt == 0 {
                    field.tap()
                } else {
                    field.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5)).tap()
                }
                let deadline = Date().addingTimeInterval(1.0)
                while Date() < deadline {
                    if (field.value(forKey: "hasKeyboardFocus") as? Bool) == true {
                        return
                    }
                    RunLoop.current.run(until: Date().addingTimeInterval(0.1))
                }
            }
        }
    #endif

    @MainActor private static func readFieldValue(
        _ app: XCUIApplication,
        id: String,
        platform: Platform
    ) -> String {
        let field = app.textFields[id].firstMatch
        scrollToElement(app, element: field, id: id, platform: platform)
        ensureExists(field, "Missing textField '\(id)'. Hierarchy:\n\(app.debugDescription)")
        return ((field.value as? String) ?? field.label).trimmingCharacters(in: .whitespacesAndNewlines)
    }

    @MainActor private static func readText(
        _ app: XCUIApplication,
        id: String,
        platform: Platform
    ) -> String {
        let textElement = app.staticTexts[id].firstMatch
        scrollToElement(app, element: textElement, id: id, platform: platform)
        ensureExists(textElement, "Missing staticText '\(id)'. Hierarchy:\n\(app.debugDescription)")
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
        let textElement = app.staticTexts[id].firstMatch
        scrollToElement(app, element: textElement, id: id, platform: platform)
        ensureExists(textElement, "Missing staticText '\(id)'")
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
        element: XCUIElement? = nil,
        id: String,
        platform: Platform
    ) {
        let targetElement = element ?? app.descendants(matching: .any)[id].firstMatch
        #if os(iOS)
            scrollIOSToElement(app, targetElement: targetElement)
        #else
            _ = platform
            scrollMacOSToElement(app, targetElement: targetElement, id: id)
        #endif
    }

    #if os(iOS)
        @MainActor private static func isSafelyVisibleIOS(
            _ app: XCUIApplication,
            _ targetElement: XCUIElement,
            in container: XCUIElement
        ) -> Bool {
            guard targetElement.exists && targetElement.isHittable else { return false }
            let box = container.frame
            let elem = targetElement.frame
            if !box.intersects(elem) { return true }
            let navBar = app.navigationBars.firstMatch
            let safeTop = navBar.exists ? max(box.minY, navBar.frame.maxY) : box.minY
            return elem.minY >= safeTop && elem.maxY <= box.maxY
        }

        @MainActor private static func scrollIOSToElement(
            _ app: XCUIApplication,
            targetElement: XCUIElement
        ) {
            let container: XCUIElement =
                if app.collectionViews.firstMatch.exists {
                    app.collectionViews.firstMatch
                } else if app.tables.firstMatch.exists {
                    app.tables.firstMatch
                } else {
                    app
                }
            if isSafelyVisibleIOS(app, targetElement, in: container) { return }
            let top = container.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.25))
            let bottom = container.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.75))
            let navBar = app.navigationBars.firstMatch
            let safeTop = navBar.exists ? max(container.frame.minY, navBar.frame.maxY) : container.frame.minY
            let dragDownFirst = targetElement.exists && targetElement.frame.minY < safeTop
            let passes: [(XCUICoordinate, XCUICoordinate)] =
                dragDownFirst ? [(top, bottom), (bottom, top)] : [(bottom, top), (top, bottom)]
            for (start, end) in passes {
                for _ in 0..<4 {
                    if isSafelyVisibleIOS(app, targetElement, in: container) { return }
                    start.press(
                        forDuration: 0.05,
                        thenDragTo: end,
                        withVelocity: .default,
                        thenHoldForDuration: 0.1
                    )
                }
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
            if !targetElement.exists {
                _ = targetElement.waitForExistence(timeout: 1)
            }
            guard targetElement.exists else { return }
            if !scrollView.descendants(matching: .any)[id].firstMatch.exists {
                return
            }
            let scrollFrame = scrollView.frame
            if isVisibleInsideFrame(targetElement, scrollFrame: scrollFrame) {
                return
            }
            let scrollUpFirst = targetElement.frame.minY < scrollFrame.minY
            let directions: [CGFloat] = scrollUpFirst ? [400, -400] : [-400, 400]
            for deltaY in directions {
                for _ in 0..<6 {
                    if isVisibleInsideFrame(targetElement, scrollFrame: scrollFrame) {
                        return
                    }
                    scrollView.scroll(byDeltaX: 0, deltaY: deltaY)
                }
            }
        }

        @MainActor private static func isVisibleInsideFrame(
            _ targetElement: XCUIElement,
            scrollFrame: CGRect
        ) -> Bool {
            guard targetElement.isHittable else { return false }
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
        let bodyEl = app.staticTexts["unpolar.settings.info.body"].firstMatch
        ensureExists(bodyEl, "Missing info sheet body for '\(id)'")
        let rawBody = platform == .macos ? ((bodyEl.value as? String) ?? bodyEl.label) : bodyEl.label
        let body = rawBody.lowercased()
        for sub in requiredSubstrings {
            XCTAssertTrue(body.contains(sub), "Info sheet for '\(id)' missing '\(sub)': \(body)")
        }
        let doneBtn = app.buttons["unpolar.settings.info.done"].firstMatch
        ensureExists(doneBtn, "Missing info sheet Done button for '\(id)'")
        #if os(macOS)
            doneBtn.click()
        #else
            doneBtn.tap()
        #endif
        _ = bodyEl.waitForNonExistence(timeout: 5)
    }
}
