import Foundation
import XCTest

/// Shared accessibility-tree XCUITest journey runner for task 041 across iOS/iPadOS and macOS
/// (`041-bdd` B1–B6, B8, A3). Drives the real containing app through native accessibility APIs.
enum AgreementJourneyRunner {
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

    /// B1, B2, B3, B5, B6, B8, A3: Fresh agreement, decline, accept, onboarding site toggle + guidance, withdraw.
    @MainActor static func runFreshDeclineAcceptOnboardingAndWithdraw() throws {
        let sandboxSubdir = "unpolar-041-ui-full-\(UUID().uuidString)"
        let app = launchApp(
            args: baseArgs(sandboxSubdir: sandboxSubdir) + ["--unpolar-fixture-cleanup-on-withdraw"]
        )
        defer { app.terminate() }

        verifyFreshAgreementAndDecline(app: app)
        toggleControl(app, id: "unpolar.agreement.acceptToggle")
        tapButton(app, id: "unpolar.agreement.acceptButton")
        verifyOnboardingAndSafariGuidance(app: app)
        verifySettingsCommitAndWithdraw(app: app)
    }

    /// B4: Outdated consent record shows the agreement again with outdated banner until re-accepted.
    @MainActor static func runOutdatedDocumentRePrompts() throws {
        let sandboxSubdir = "unpolar-041-ui-outdated-\(UUID().uuidString)"
        let app = launchApp(
            args: baseArgs(sandboxSubdir: sandboxSubdir) + [
                "--unpolar-fixture-outdated-consent",
                "--unpolar-fixture-cleanup-on-continue",
            ]
        )
        defer { app.terminate() }

        let outdatedBanner = app.staticTexts["unpolar.agreement.outdatedBanner"].firstMatch
        ensureExists(outdatedBanner, timeout: 15, "B4: Expected outdated agreement banner")
        XCTAssertFalse(
            app.buttons["unpolar.settings.open"].exists,
            "B4: Outdated agreement must block main app until accepted"
        )

        toggleControl(app, id: "unpolar.agreement.acceptToggle")
        tapButton(app, id: "unpolar.agreement.acceptButton")
        ensureExists(
            app.descendants(matching: .any)["unpolar.onboarding.root"].firstMatch,
            timeout: 15,
            "B4: Re-accepting updated agreement must proceed to onboarding"
        )
        tapButton(app, id: "unpolar.onboarding.continueButton")
    }
}

extension AgreementJourneyRunner {
    @MainActor private static func verifyFreshAgreementAndDecline(app: XCUIApplication) {
        let agreementRoot = app.descendants(matching: .any)["unpolar.agreement.root"].firstMatch
        ensureExists(agreementRoot, timeout: 15, "Missing agreement root on fresh launch")
        let summaryBody = app.staticTexts["unpolar.agreement.doc.summary.body"].firstMatch
        scrollToElement(app, element: summaryBody)
        ensureExists(summaryBody, "A3: Missing readable summary body")
        let summaryText = readText(summaryBody)
        XCTAssertTrue(
            summaryText.lowercased().contains("maciej bajor"),
            "A3: Summary body must render owner legal identity"
        )
        XCTAssertFalse(
            summaryText.contains("# ") || summaryText.contains("## ") || summaryText.contains("**"),
            "Summary body must render formatted Markdown without raw markers"
        )
        for docKind in ["terms-of-use", "privacy-policy", "ai-notice"] {
            let titleId = "unpolar.agreement.doc.\(docKind).title"
            let titleEl = app.descendants(matching: .any)[titleId].firstMatch
            scrollToElement(app, element: titleEl)
            ensureExists(titleEl, "A3: Missing agreement document title '\(docKind)'")
            clickOrTap(titleEl)
            let bodyEl = app.staticTexts["unpolar.agreement.doc.\(docKind).body"].firstMatch
            scrollToElement(app, element: bodyEl)
            ensureExists(bodyEl, "A3: Missing readable agreement body '\(docKind)'")
            let docText = readText(bodyEl)
            XCTAssertTrue(
                docText.lowercased().contains("maciej bajor"),
                "A3: Document '\(docKind)' body must be readable via accessibility"
            )
            XCTAssertFalse(
                docText.contains("# ") || docText.contains("## ") || docText.contains("**"),
                "Document '\(docKind)' body must render formatted Markdown without raw markers"
            )
            scrollToElement(app, element: titleEl)
            clickOrTap(titleEl)
        }

        let acceptToggle = findToggle(app, id: "unpolar.agreement.acceptToggle")
        scrollToElement(app, element: acceptToggle)
        ensureExists(acceptToggle, "A3: Missing acceptance toggle")
        XCTAssertFalse(isToggleOn(acceptToggle), "B1: Acceptance toggle must start unticked")

        let acceptBtn = app.buttons["unpolar.agreement.acceptButton"].firstMatch
        scrollToElement(app, element: acceptBtn)
        ensureExists(acceptBtn, "Missing Accept button")
        XCTAssertFalse(acceptBtn.isEnabled, "B1: Accept button must stay disabled while unticked")

        tapButton(app, id: "unpolar.agreement.declineButton")
        let declinedBanner = app.staticTexts["unpolar.agreement.declinedBanner"].firstMatch
        scrollToElement(app, element: declinedBanner)
        ensureExists(declinedBanner, "B2: Expected declined notice banner")
    }

    @MainActor private static func verifyOnboardingAndSafariGuidance(app: XCUIApplication) {
        let onboardingRoot = app.descendants(matching: .any)["unpolar.onboarding.root"].firstMatch
        ensureExists(onboardingRoot, timeout: 15, "B6/B8: Expected onboarding sites screen after accepting")

        let sitesFooter = app.staticTexts["unpolar.onboarding.sitesFooter"].firstMatch
        scrollToElement(app, element: sitesFooter)
        ensureExists(sitesFooter, "B6: Missing onboarding sites footer")
        XCTAssertTrue(
            readText(sitesFooter).lowercased().contains("starts on"),
            "B6: Onboarding footer missing R1 default-on copy"
        )
        assertOnboardingTreeFreeOfForbiddenClaims(app)

        let alphaToggle = findToggle(app, id: "unpolar.onboarding.site.toggle.alpha")
        let betaToggle = findToggle(app, id: "unpolar.onboarding.site.toggle.beta")
        scrollToElement(app, element: alphaToggle)
        ensureExists(alphaToggle, "B6: Missing Alpha onboarding toggle")
        ensureExists(betaToggle, "B6: Missing Beta onboarding toggle")
        XCTAssertTrue(isToggleOn(alphaToggle), "B6: Alpha must start on")
        XCTAssertTrue(isToggleOn(betaToggle), "B6: Beta must start on")

        toggleControl(app, id: "unpolar.onboarding.site.toggle.alpha")
        let enabledSitesEl = app.staticTexts["unpolar.onboarding.safariGuidance.enabledSites"].firstMatch
        scrollToElement(app, element: enabledSitesEl)
        ensureExists(enabledSitesEl, "B8: Missing enabled sites Safari guidance")
        let guidanceText = readText(enabledSitesEl)
        XCTAssertTrue(guidanceText.contains("Beta"), "B8: Guidance must name Beta, got '\(guidanceText)'")
        XCTAssertFalse(guidanceText.contains("Alpha"), "B8: Guidance must omit Alpha, got '\(guidanceText)'")

        tapButton(app, id: "unpolar.onboarding.continueButton")

        let acceptedStatus = app.staticTexts["unpolar.inert.consent"].firstMatch
        ensureExists(acceptedStatus, timeout: 15, "Expected post-onboarding consent status")
        XCTAssertTrue(
            readText(acceptedStatus).contains("Agreement accepted"),
            "Post-onboarding screen must reflect accepted agreement, got '\(readText(acceptedStatus))'"
        )
    }

    @MainActor private static func verifySettingsCommitAndWithdraw(app: XCUIApplication) {
        tapButton(app, id: "unpolar.settings.open")
        ensureExists(
            app.descendants(matching: .any)["unpolar.settings.root"].firstMatch, timeout: 15,
            "Missing Settings")

        let alphaStatus = app.staticTexts["unpolar.sites.status.alpha"].firstMatch
        scrollToElement(app, element: alphaStatus)
        ensureExists(alphaStatus, "B8: Missing Alpha status in Settings")
        XCTAssertTrue(
            readText(alphaStatus).contains("Off"),
            "B8: Alpha must remain committed Off in Settings"
        )

        let ackLink = app.descendants(matching: .any)["unpolar.settings.agreement.acknowledgementsLink"]
            .firstMatch
        scrollToElement(app, element: ackLink)
        ensureExists(ackLink, "Missing Acknowledgements link in Settings")

        tapButton(app, id: "unpolar.settings.agreement.withdrawButton")
        let confirmBtn = app.buttons["unpolar.settings.agreement.withdrawConfirm"].firstMatch
        ensureExists(confirmBtn, "B5: Missing Withdraw confirmation button")
        clickOrTap(confirmBtn)

        let agreementRoot = app.descendants(matching: .any)["unpolar.agreement.root"].firstMatch
        ensureExists(agreementRoot, timeout: 15, "B5: Expected Agreement screen immediately after withdrawal")
        let toggleAfter = findToggle(app, id: "unpolar.agreement.acceptToggle")
        scrollToElement(app, element: toggleAfter)
        XCTAssertFalse(
            isToggleOn(toggleAfter), "B5: Acceptance toggle must reset to unticked after withdrawal")
    }

    @MainActor private static func assertOnboardingTreeFreeOfForbiddenClaims(_ app: XCUIApplication) {
        let forbidden = ["anonym", "collect", "icloud", "premium", "subscription", "export", "purchase"]
        let elements =
            app.staticTexts.allElementsBoundByIndex
            + app.buttons.allElementsBoundByIndex
            + app.switches.allElementsBoundByIndex
        for element in elements {
            let text = readText(element).lowercased()
            let label = element.label.lowercased()
            for token in forbidden {
                XCTAssertFalse(
                    text.contains(token) || label.contains(token),
                    "B6: Forbidden R2-R8/banned token '\(token)' found in onboarding element '\(label)' / '\(text)'"
                )
            }
        }
    }

    private static func baseArgs(sandboxSubdir: String) -> [String] {
        let catalogB64 = Data(twoSiteCatalogJSON.utf8).base64EncodedString()
        return [
            "-AppleLanguages", "(en)",
            "--unpolar-fixture-mode",
            "--unpolar-app-group-sandbox-subdir=\(sandboxSubdir)",
            "--unpolar-fixture-catalog-base64=\(catalogB64)",
            "--unpolar-fixture-model-readiness=ready",
            "--unpolar-fixture-safari-access=alpha:granted,beta:granted",
        ]
    }

    @MainActor static func launchApp(args: [String]) -> XCUIApplication {
        let app = XCUIApplication()
        app.launchArguments = args
        app.launch()
        #if os(macOS)
            app.activate()
        #endif
        return app
    }

    @MainActor static func ensureExists(
        _ element: XCUIElement,
        timeout: TimeInterval = 10,
        _ message: @autoclosure () -> String
    ) {
        if element.exists { return }
        XCTAssertTrue(element.waitForExistence(timeout: timeout), message())
    }

    @MainActor private static func findToggle(_ app: XCUIApplication, id: String) -> XCUIElement {
        let switchEl = app.switches[id].firstMatch
        if switchEl.exists { return switchEl }
        let checkBoxEl = app.checkBoxes[id].firstMatch
        return checkBoxEl.exists ? checkBoxEl : switchEl
    }

    @MainActor private static func isToggleOn(_ element: XCUIElement) -> Bool {
        if let num = element.value as? NSNumber { return num.intValue != 0 }
        if let str = element.value as? String { return str == "1" || str.lowercased() == "true" }
        return false
    }

    @MainActor static func readText(_ element: XCUIElement) -> String {
        #if os(macOS)
            return (element.value as? String) ?? element.label
        #else
            return element.label
        #endif
    }

    @MainActor static func clickOrTap(_ element: XCUIElement) {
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
        let target = findToggle(app, id: id)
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
        @MainActor static func scrollToElement(_ app: XCUIApplication, element: XCUIElement) {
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
    #else
        @MainActor private static func scrollToElement(_ app: XCUIApplication, element: XCUIElement) {
            let scrollView = app.scrollViews.firstMatch
            guard scrollView.exists else { return }
            if element.exists && element.isHittable { return }
            for deltaY in [CGFloat(-450), CGFloat(450)] {
                for _ in 0..<10 {
                    if isMacElementVisible(element, in: scrollView) { return }
                    scrollView.scroll(byDeltaX: 0, deltaY: deltaY)
                }
            }
        }

        @MainActor private static func isMacElementVisible(
            _ element: XCUIElement,
            in scrollView: XCUIElement
        ) -> Bool {
            guard element.exists && element.isHittable else { return false }
            let frame = element.frame
            let scrollFrame = scrollView.frame
            return frame.minY >= scrollFrame.minY && frame.maxY <= scrollFrame.maxY
        }
    #endif
}
