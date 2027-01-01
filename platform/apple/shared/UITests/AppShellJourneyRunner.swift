import Foundation
import XCTest

/// Shared accessibility-tree XCUITest journey runner for task `041a` across iOS/iPadOS and macOS
/// (`B1`–`B4`). Drives the real app shell, Safari setup guide, model-prep UX, Legal & About,
/// and confirmed local reset after withdrawal.
enum AppShellJourneyRunner {
    private static let twoSiteCatalogJSON = #"""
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

    /// B1 + B4: Accept agreement -> onboarding Safari setup -> Filters tab handoff with model-prep
    /// NeedsPreparation banner + retry + empty-filter state -> Legal & About tab with all 4 legal elements.
    @MainActor static func runFreshShellOnboardingModelPrepAndLegalAbout() throws {
        let sandboxSubdir = "unpolar-041a-b1-b4-\(UUID().uuidString)"
        let app = launchApp(
            args: baseArgs(sandboxSubdir: sandboxSubdir) + [
                "--unpolar-fixture-model-readiness=needsPreparation",
                "--unpolar-fixture-model-prep-mode=fail",
                "--unpolar-fixture-cleanup-on-done",
            ]
        )
        defer { app.terminate() }

        verifyOnboardingAndFiltersHandoff(app: app)
        verifyLegalAndAboutScreen(app: app)
        // Switch back to Settings then Filters to trigger fixture sandbox cleanup cleanly.
        selectTab(app, labelEN: "Sites & Settings", labelPL: "Strony i ustawienia")
        ensureExists(
            app.descendants(matching: .any)["unpolar.settings.root"].firstMatch,
            timeout: 10,
            "Expected Settings tab before cleanup"
        )
        selectTab(app, labelEN: "Filters", labelPL: "Filtry")
        ensureExists(
            app.descendants(matching: .any)["unpolar.shell.filters.root"].firstMatch,
            timeout: 10,
            "Expected Filters tab after cleanup"
        )
    }

    /// B2 + B3: Withdraw agreement -> local reset stays reachable without re-accepting ->
    /// confirm reset -> re-accept -> verify defaults restored cleanly in Settings.
    @MainActor static func runWithdrawalLocalResetAndDefaultRestore() throws {
        let sandboxSubdir = "unpolar-041a-b2-b3-\(UUID().uuidString)"
        let launchArgs =
            baseArgs(sandboxSubdir: sandboxSubdir) + [
                "--unpolar-fixture-accept-consent",
                "--unpolar-fixture-model-readiness=ready",
            ]
        let app = launchApp(args: launchArgs)
        withdrawAndConfirmLocalReset(app: app)
        app.terminate()

        let relaunched = launchApp(args: launchArgs + ["--unpolar-fixture-cleanup-on-done"])
        defer { relaunched.terminate() }
        verifyDefaultsRestoredAfterRelaunch(app: relaunched)
    }
}

extension AppShellJourneyRunner {
    @MainActor private static func verifyOnboardingAndFiltersHandoff(app: XCUIApplication) {
        toggleControl(app, id: "unpolar.agreement.acceptToggle")
        tapButton(app, id: "unpolar.agreement.acceptButton")

        ensureExists(
            app.descendants(matching: .any)["unpolar.onboarding.safariSetup.root"].firstMatch,
            timeout: 15,
            "B1: Expected Safari setup guide during post-agreement onboarding"
        )
        tapButton(app, id: "unpolar.onboarding.continueButton")

        ensureExists(
            app.descendants(matching: .any)["unpolar.shell.filters.root"].firstMatch,
            timeout: 15,
            "B1: Expected Filters tab after onboarding"
        )
        let prepBanner = app.staticTexts["unpolar.modelPrep.needsPreparationBanner"].firstMatch
        ensureExists(prepBanner, "B1: Missing NeedsPreparation recovery banner")
        tapButton(app, id: "unpolar.modelPrep.prepareButton")
        ensureExists(
            app.staticTexts["unpolar.modelPrep.errorBanner"].firstMatch,
            "B1: Missing ModelPreparation error banner"
        )
        ensureExists(
            app.buttons["unpolar.modelPrep.retryButton"].firstMatch,
            "B1: Missing ModelPreparation retry button"
        )

        let emptyState = app.staticTexts["unpolar.shell.filters.emptyState"].firstMatch
        scrollToElement(app, element: emptyState)
        ensureExists(emptyState, "B1: Missing empty-filter handoff text")
        XCTAssertTrue(
            readText(emptyState).contains("No filters yet"),
            "B1: Unexpected empty-filter handoff copy: '\(readText(emptyState))'"
        )
        ensureExists(
            app.descendants(matching: .any)["unpolar.shell.safariSetup.root"].firstMatch,
            "B1: Missing Safari setup guide on Filters tab"
        )
    }

    @MainActor private static func verifyLegalAndAboutScreen(app: XCUIApplication) {
        selectTab(app, labelEN: "Legal & About", labelPL: "Informacje prawne")
        ensureExists(
            app.descendants(matching: .any)["unpolar.legalAbout.root"].firstMatch,
            timeout: 15,
            "B4: Legal & About screen did not appear"
        )
        for identifier in [
            "unpolar.legalAbout.agreementVersion",
            "unpolar.legalAbout.consentRecord.status",
            "unpolar.legalAbout.aiNotice.body",
            "unpolar.legalAbout.acknowledgements.preview",
            "unpolar.legalAbout.modelProvenance",
        ] {
            let element = app.staticTexts[identifier].firstMatch
            scrollToElement(app, element: element)
            ensureExists(element, "B4: Missing Legal & About element '\(identifier)'")
            XCTAssertFalse(
                readText(element).trimmingCharacters(in: .whitespacesAndNewlines).isEmpty,
                "B4: Legal & About element '\(identifier)' must not be empty"
            )
        }
    }

    @MainActor private static func withdrawAndConfirmLocalReset(app: XCUIApplication) {
        tapButton(app, id: "unpolar.settings.open")
        ensureExists(
            app.descendants(matching: .any)["unpolar.settings.root"].firstMatch,
            timeout: 15,
            "Missing Settings screen"
        )
        toggleControl(app, id: "unpolar.sites.toggle.alpha")
        let alphaStatus = app.staticTexts["unpolar.sites.status.alpha"].firstMatch
        scrollToElement(app, element: alphaStatus)
        XCTAssertTrue(
            waitForText(alphaStatus, contains: "Off"),
            "Expected Alpha switched Off before withdrawal"
        )

        tapButton(app, id: "unpolar.settings.agreement.withdrawButton")
        let confirmWithdraw = app.buttons["unpolar.settings.agreement.withdrawConfirm"].firstMatch
        ensureExists(confirmWithdraw, "Missing withdraw confirmation button")
        clickOrTap(confirmWithdraw)

        ensureExists(
            app.descendants(matching: .any)["unpolar.agreement.root"].firstMatch,
            timeout: 15,
            "B2: Expected Agreement screen after withdrawal"
        )
        tapButton(app, id: "unpolar.localReset.button")
        let confirmReset = app.buttons["unpolar.localReset.confirm"].firstMatch
        ensureExists(confirmReset, "B2/B3: Missing local reset confirmation button")
        clickOrTap(confirmReset)

        let statusBanner = app.staticTexts["unpolar.localReset.statusBanner"].firstMatch
        scrollToElement(app, element: statusBanner)
        ensureExists(statusBanner, "B3: Missing local reset status banner")
        XCTAssertTrue(
            readText(statusBanner).lowercased().contains("restored to defaults"),
            "B3: Unexpected local reset status copy: '\(readText(statusBanner))'"
        )
    }

    @MainActor private static func verifyDefaultsRestoredAfterRelaunch(app: XCUIApplication) {
        tapButton(app, id: "unpolar.settings.open")
        ensureExists(
            app.descendants(matching: .any)["unpolar.settings.root"].firstMatch,
            timeout: 15,
            "B3: Missing Settings after relaunch"
        )
        let restoredAlpha = app.staticTexts["unpolar.sites.status.alpha"].firstMatch
        scrollToElement(app, element: restoredAlpha)
        XCTAssertTrue(
            waitForText(restoredAlpha, contains: "On"),
            "B3: Expected Alpha restored to default On, got '\(readText(restoredAlpha))'"
        )
        let revLabel = app.staticTexts["unpolar.settings.preferencesRevision"].firstMatch
        scrollToElement(app, element: revLabel)
        XCTAssertTrue(
            readText(revLabel).contains("Revision 2"),
            "B3: Expected monotonic Revision 2 after reset, got '\(readText(revLabel))'"
        )
        selectTab(app, labelEN: "Filters", labelPL: "Filtry")
        ensureExists(
            app.descendants(matching: .any)["unpolar.shell.filters.root"].firstMatch,
            timeout: 10,
            "Expected Filters tab after cleanup"
        )
    }

    private static func baseArgs(sandboxSubdir: String) -> [String] {
        let catalogB64 = Data(twoSiteCatalogJSON.utf8).base64EncodedString()
        return [
            "-AppleLanguages", "(en)",
            "--unpolar-fixture-mode",
            "--unpolar-app-group-sandbox-subdir=\(sandboxSubdir)",
            "--unpolar-fixture-catalog-base64=\(catalogB64)",
            "--unpolar-fixture-safari-access=alpha:granted,beta:granted",
        ]
    }

    @MainActor private static func launchApp(args: [String]) -> XCUIApplication {
        let app = XCUIApplication()
        app.launchArguments = args
        app.launch()
        #if os(macOS)
            app.activate()
        #endif
        return app
    }

    @MainActor private static func selectTab(_ app: XCUIApplication, labelEN: String, labelPL: String) {
        let candidates: [XCUIElement] = [
            app.tabBars.buttons[labelEN].firstMatch,
            app.tabBars.buttons[labelPL].firstMatch,
            app.radioButtons[labelEN].firstMatch,
            app.radioButtons[labelPL].firstMatch,
            app.buttons[labelEN].firstMatch,
            app.buttons[labelPL].firstMatch,
            app.tabs[labelEN].firstMatch,
            app.tabs[labelPL].firstMatch,
        ]
        for candidate in candidates where candidate.exists {
            clickOrTap(candidate)
            return
        }
        XCTFail("Could not find shell tab '\(labelEN)'. Hierarchy:\n\(app.debugDescription)")
    }

    @MainActor private static func ensureExists(
        _ element: XCUIElement,
        timeout: TimeInterval = 10,
        _ message: @autoclosure () -> String
    ) {
        if element.exists { return }
        XCTAssertTrue(element.waitForExistence(timeout: timeout), message())
    }

    @MainActor private static func waitForText(
        _ element: XCUIElement,
        contains expected: String,
        timeout: TimeInterval = 8
    ) -> Bool {
        let deadline = Date().addingTimeInterval(timeout)
        while Date() < deadline {
            if element.exists && readText(element).contains(expected) { return true }
            RunLoop.current.run(until: Date().addingTimeInterval(0.1))
        }
        return element.exists && readText(element).contains(expected)
    }

    @MainActor private static func readText(_ element: XCUIElement) -> String {
        #if os(macOS)
            return (element.value as? String) ?? element.label
        #else
            return element.label
        #endif
    }

    @MainActor private static func clickOrTap(_ element: XCUIElement) {
        #if os(macOS)
            element.click()
        #else
            element.tap()
        #endif
    }

    @MainActor private static func tapButton(_ app: XCUIApplication, id: String) {
        let btn = app.buttons[id].firstMatch
        scrollToElement(app, element: btn)
        ensureExists(btn, "Missing button '\(id)'")
        clickOrTap(btn)
    }

    @MainActor private static func toggleControl(_ app: XCUIApplication, id: String) {
        let switchEl = app.switches[id].firstMatch
        let checkBoxEl = app.checkBoxes[id].firstMatch
        let target = switchEl.exists ? switchEl : (checkBoxEl.exists ? checkBoxEl : switchEl)
        scrollToElement(app, element: target)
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

    #if os(iOS)
        @MainActor private static func isElementInSafeViewport(
            _ element: XCUIElement,
            in app: XCUIApplication
        ) -> Bool {
            guard element.exists && element.isHittable else { return false }
            let window = app.windows.firstMatch
            guard window.exists else { return true }
            let frame = element.frame
            let bounds = window.frame
            return frame.minY >= bounds.minY + 44 && frame.maxY <= bounds.maxY - 44
        }

        @MainActor private static func scrollToElement(_ app: XCUIApplication, element: XCUIElement) {
            if isElementInSafeViewport(element, in: app) { return }
            let container: XCUIElement =
                app.scrollViews.firstMatch.exists
                ? app.scrollViews.firstMatch
                : (app.collectionViews.firstMatch.exists ? app.collectionViews.firstMatch : app)
            for _ in 0..<8 {
                if isElementInSafeViewport(element, in: app) { return }
                container.swipeUp(velocity: .fast)
            }
            for _ in 0..<8 {
                if isElementInSafeViewport(element, in: app) { return }
                container.swipeDown(velocity: .fast)
            }
        }
    #else
        @MainActor private static func scrollToElement(_ app: XCUIApplication, element: XCUIElement) {
            let scrollView = app.scrollViews.firstMatch
            guard scrollView.exists else { return }
            if element.exists && element.isHittable { return }
            for deltaY in [CGFloat(-450), CGFloat(450)] {
                for _ in 0..<10 {
                    if element.exists && element.isHittable { return }
                    scrollView.scroll(byDeltaX: 0, deltaY: deltaY)
                }
            }
        }
    #endif
}
