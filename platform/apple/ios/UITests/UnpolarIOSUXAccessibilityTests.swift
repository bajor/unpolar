import Foundation
import XCTest

/// Native iOS/iPadOS UX accessibility-tree verification and screen capture (Task P10, ios-app-ux).
/// Drives the built iOS/iPadOS app externally through XCTest accessibility APIs on Simulator
/// and physical iPad Air M3 (task 017a devicectl route).
/// @task-P10 @entry-platform-apple-ios-20261217-02
final class UnpolarIOSUXAccessibilityTests: XCTestCase {
    private struct CapturedElement: Codable {
        let type: String
        let identifier: String
        let label: String
        let interactive: Bool
        let enabled: Bool
        let hittable: Bool
    }

    private struct AccessibilitySnapshot: Codable {
        let platform: String
        let screen: String
        let elements: [CapturedElement]
    }

    override func setUpWithError() throws {
        continueAfterFailure = false
    }

    /// @task-P10 @entry-platform-apple-ios-20261217-02
    @MainActor func testCaptureIOSAccessibilityTreeAndUsableDefaults() throws {
        let tempDir = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-ios-ux-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: tempDir, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: tempDir) }

        let app = XCUIApplication()
        app.launchArguments = [
            "--unpolar-fixture-mode",
            "--unpolar-app-group-temp-dir=\(tempDir.path)",
        ]
        app.launch()
        defer { app.terminate() }

        let rootPredicate = NSPredicate(format: "identifier BEGINSWITH 'unpolar.'")
        let rootContainer = app.descendants(matching: .any).matching(rootPredicate).firstMatch
        XCTAssertTrue(
            rootContainer.waitForExistence(timeout: 15),
            "Expected an identifiable unpolar.* root view in iOS accessibility tree. "
                + "Hierarchy:\n\(app.debugDescription)"
        )
        let rootIdentifier = rootContainer.identifier
        let screenName = rootIdentifier == "unpolar.inert.status" ? "UnpolarInertStatusView" : rootIdentifier

        for blockedLabel in ["Sign In", "Log In", "Subscribe", "Buy", "Upgrade"] {
            XCTAssertFalse(
                app.buttons[blockedLabel].exists,
                "Usable defaults violation: unexpected blocking '\(blockedLabel)' button on launch"
            )
        }

        var captured: [CapturedElement] = [
            CapturedElement(
                type: "container",
                identifier: rootIdentifier,
                label: rootContainer.label,
                interactive: false,
                enabled: rootContainer.isEnabled,
                hittable: rootContainer.isHittable
            )
        ]
        captured.append(contentsOf: collectStaticTextElements(app: app))
        captured.append(contentsOf: collectInteractiveElements(app: app))
        try attachUXArtifacts(app: app, screenName: screenName, captured: captured)
    }

    @MainActor private func collectStaticTextElements(app: XCUIApplication) -> [CapturedElement] {
        let staticTexts = app.staticTexts.allElementsBoundByIndex
        XCTAssertGreaterThanOrEqual(
            staticTexts.count,
            3,
            "Expected localized title, status, and privacy static texts in iOS accessibility tree"
        )
        return staticTexts.map { textEl in
            let trimmed = textEl.label.trimmingCharacters(in: .whitespacesAndNewlines)
            XCTAssertFalse(
                trimmed.isEmpty,
                "Static text in iOS accessibility tree must carry readable copy"
            )
            return CapturedElement(
                type: "staticText",
                identifier: textEl.identifier,
                label: trimmed,
                interactive: false,
                enabled: textEl.isEnabled,
                hittable: textEl.isHittable
            )
        }
    }

    @MainActor private func collectInteractiveElements(app: XCUIApplication) -> [CapturedElement] {
        var captured: [CapturedElement] = []
        let labeledSwitchFrames = app.switches.allElementsBoundByIndex.compactMap { elem -> CGRect? in
            guard elem.exists, !elem.label.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else {
                return nil
            }
            return elem.frame
        }
        let interactiveQueries: [(String, XCUIElementQuery)] = [
            ("button", app.buttons),
            ("switch", app.switches),
            ("slider", app.sliders),
            ("textField", app.textFields),
        ]
        for (kind, query) in interactiveQueries {
            for element in query.allElementsBoundByIndex where element.exists {
                let label = element.label.trimmingCharacters(in: .whitespacesAndNewlines)
                let isNestedBackingSwitch =
                    kind == "switch" && element.identifier.isEmpty && label.isEmpty
                    && labeledSwitchFrames.contains(where: { $0.intersects(element.frame) })
                if isNestedBackingSwitch {
                    continue
                }
                XCTAssertFalse(
                    label.isEmpty,
                    "Discoverability violation: interactive iOS \(kind) '\(element.identifier)' "
                        + "lacks an accessibility label"
                )
                captured.append(
                    CapturedElement(
                        type: kind,
                        identifier: element.identifier,
                        label: label,
                        interactive: true,
                        enabled: element.isEnabled,
                        hittable: element.isHittable
                    )
                )
            }
        }
        return captured
    }

    @MainActor private func attachUXArtifacts(
        app: XCUIApplication,
        screenName: String,
        captured: [CapturedElement]
    ) throws {
        let treeAttachment = XCTAttachment(string: app.debugDescription)
        treeAttachment.name = "ux-accessibility-tree.txt"
        treeAttachment.lifetime = .keepAlways
        add(treeAttachment)

        let snapshot = AccessibilitySnapshot(
            platform: "ios",
            screen: screenName,
            elements: captured
        )
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
        let snapshotData = try encoder.encode(snapshot)
        let snapshotText = String(bytes: snapshotData, encoding: .utf8) ?? ""
        let snapshotAttachment = XCTAttachment(string: snapshotText)
        snapshotAttachment.name = "ux-accessibility-snapshot.json"
        snapshotAttachment.lifetime = .keepAlways
        add(snapshotAttachment)

        let screenAttachment = XCTAttachment(screenshot: app.screenshot())
        screenAttachment.name = "ux-screen-inert-status.png"
        screenAttachment.lifetime = .keepAlways
        add(screenAttachment)
    }
}
