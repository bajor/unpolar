import AppKit
import Foundation
import WebKit
import XCTest

/// Native macOS shell typography and extension popup rem-scaling verification (Task P11, B5).
/// MacOSX26.5.sdk exposes no public API for third-party apps to read macOS System Settings Text Size;
/// these UI tests verify the macOS shell renders native Font.TextStyle tokens and capture the
/// extension popup root 16px vs 32px rem-scaling screenshot pair via WebKit.
/// @task-P11 @entry-platform-apple-macos-20261221-01 @entry-platform-apple-20261221-01
final class UnpolarMacOSTypographyScalingTests: XCTestCase {
    private struct PopupMeasurement: Codable {
        let rootFontSizePx: Int
        let headingHeight: Double
        let statusHeight: Double
        let headingFontPx: Double
        let statusFontPx: Double
    }

    private struct PopupScalingReport: Codable {
        let platform: String
        let platformNote: String
        let popupRoot16px: PopupMeasurement
        let popupRoot32px: PopupMeasurement
    }

    @MainActor
    private final class NavigationWaiter: NSObject, WKNavigationDelegate {
        private var continuation: CheckedContinuation<Void, Error>?
        private var pendingResult: Result<Void, Error>?
        private var timeoutTask: Task<Void, Never>?

        func wait(timeoutSeconds: UInt64 = 10) async throws {
            if let result = pendingResult {
                pendingResult = nil
                try result.get()
                return
            }
            defer {
                timeoutTask?.cancel()
                timeoutTask = nil
            }
            try await withCheckedThrowingContinuation { cont in
                self.continuation = cont
                self.timeoutTask = Task { @MainActor [weak self] in
                    try? await Task.sleep(nanoseconds: timeoutSeconds * 1_000_000_000)
                    guard !Task.isCancelled else { return }
                    let err = NSError(
                        domain: "UnpolarMacOSTypographyScalingTests",
                        code: 2,
                        userInfo: [NSLocalizedDescriptionKey: "Timed out waiting for WKWebView load"]
                    )
                    self?.finish(with: .failure(err))
                }
            }
        }

        private func finish(with result: Result<Void, Error>) {
            if let cont = continuation {
                continuation = nil
                cont.resume(with: result)
            } else {
                pendingResult = result
            }
        }

        func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
            finish(with: .success(()))
        }

        func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) {
            finish(with: .failure(error))
        }

        func webView(
            _ webView: WKWebView,
            didFailProvisionalNavigation navigation: WKNavigation!,
            withError error: Error
        ) {
            finish(with: .failure(error))
        }
    }

    override func setUpWithError() throws {
        continueAfterFailure = false
    }

    /// @task-P11 @entry-platform-apple-macos-20261221-01 @entry-platform-apple-20261221-01
    @MainActor func testInertShellRendersDistinctTypographyHierarchy() throws {
        let tempDir = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-macos-type-scale-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: tempDir, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: tempDir) }

        let app = XCUIApplication()
        app.launchArguments = [
            "-AppleLanguages",
            "(en)",
            "--unpolar-fixture-mode",
            "--unpolar-app-group-temp-dir=\(tempDir.path)",
        ]
        app.launch()
        defer { app.terminate() }
        app.activate()

        let titleEl = app.staticTexts["unpolar.inert.title"]
        let statusEl = app.staticTexts["unpolar.inert.status.body"]
        let privacyEl = app.staticTexts["unpolar.inert.privacy"]

        XCTAssertTrue(titleEl.waitForExistence(timeout: 15), "Missing unpolar.inert.title in macOS shell")
        XCTAssertTrue(
            statusEl.waitForExistence(timeout: 5), "Missing unpolar.inert.status.body in macOS shell")
        XCTAssertTrue(privacyEl.waitForExistence(timeout: 5), "Missing unpolar.inert.privacy in macOS shell")

        let shellScreenshot = XCTAttachment(screenshot: app.screenshot())
        shellScreenshot.name = "typography-macos-shell.png"
        shellScreenshot.lifetime = .keepAlways
        add(shellScreenshot)

        for element in [titleEl, statusEl, privacyEl] {
            XCTAssertGreaterThan(
                element.frame.height, 0, "Expected non-zero height for '\(element.identifier)'")
        }
        XCTAssertGreaterThan(
            titleEl.frame.height,
            privacyEl.frame.height,
            "Expected largeTitle height (\(titleEl.frame.height)) > footnote height (\(privacyEl.frame.height))"
        )
    }

    /// @task-P11 @entry-platform-apple-macos-20261221-01 @entry-platform-web-extension-20261221-01
    @MainActor func testExtensionPopupRemTypographyScalesWithRootTextSize() async throws {
        let resourcesURL = try extensionResourcesURL()
        let tokensCSS = try String(
            contentsOf: resourcesURL.appendingPathComponent("tokens.css"),
            encoding: .utf8
        )
        let popupCSS = try String(
            contentsOf: resourcesURL.appendingPathComponent("popup.css"),
            encoding: .utf8
        )
        let popupHTML = try String(
            contentsOf: resourcesURL.appendingPathComponent("popup.html"),
            encoding: .utf8
        )

        let popupRoot16px = try await renderPopupAndAttachScreenshot(
            popupHTML: popupHTML,
            tokensCSS: tokensCSS,
            popupCSS: popupCSS,
            rootFontSizePx: 16,
            screenshotName: "typography-popup-root-16px.png"
        )
        let popupRoot32px = try await renderPopupAndAttachScreenshot(
            popupHTML: popupHTML,
            tokensCSS: tokensCSS,
            popupCSS: popupCSS,
            rootFontSizePx: 32,
            screenshotName: "typography-popup-root-32px.png"
        )

        XCTAssertGreaterThan(popupRoot32px.headingHeight, popupRoot16px.headingHeight)
        XCTAssertGreaterThan(popupRoot32px.statusHeight, popupRoot16px.statusHeight)
        XCTAssertGreaterThan(popupRoot32px.headingFontPx, popupRoot16px.headingFontPx)
        XCTAssertGreaterThan(popupRoot32px.statusFontPx, popupRoot16px.statusFontPx)

        let platformNote =
            "Native Font.TextStyle tokens verified; "
            + "MacOSX26.5.sdk exposes no public third-party Text Size API; "
            + "extension popup rem scaling verified with WebKit root 16px vs 32px screenshots "
            + "(note: STYLE-01 forbids root font shorthand overrides, so popup CSS relies on rem units)."
        let report = PopupScalingReport(
            platform: "macos-extension-popup",
            platformNote: platformNote,
            popupRoot16px: popupRoot16px,
            popupRoot32px: popupRoot32px
        )
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
        let jsonText = String(bytes: try encoder.encode(report), encoding: .utf8) ?? ""
        let reportAttachment = XCTAttachment(string: jsonText)
        reportAttachment.name = "typography-popup-scaling.json"
        reportAttachment.lifetime = .keepAlways
        add(reportAttachment)
    }

    private func extensionResourcesURL() throws -> URL {
        let suffix = "Unpolar.app/Contents/PlugIns/UnpolarSafariExtension.appex/Contents/Resources"
        var dir = Bundle(for: Self.self).bundleURL
        for _ in 0..<6 {
            dir = dir.deletingLastPathComponent()
            let candidate = dir.appendingPathComponent(suffix)
            if FileManager.default.fileExists(atPath: candidate.path) {
                return candidate
            }
        }
        let message =
            "Missing bundled Safari extension resources near \(Bundle(for: Self.self).bundleURL.path)"
        throw NSError(
            domain: "UnpolarMacOSTypographyScalingTests",
            code: 1,
            userInfo: [NSLocalizedDescriptionKey: message]
        )
    }

    private func inlinePopupHTML(
        popupHTML: String,
        tokensCSS: String,
        popupCSS: String,
        rootFontSizePx: Int
    ) -> String {
        let inlinedHTML =
            popupHTML
            .replacingOccurrences(
                of: #"<link rel="stylesheet" href="tokens.css" />"#,
                with: "<style>html { font-size: \(rootFontSizePx)px; }\n\(tokensCSS)</style>"
            )
            .replacingOccurrences(
                of: #"<link rel="stylesheet" href="popup.css" />"#,
                with: "<style>\(popupCSS)</style>"
            )
            .replacingOccurrences(of: #"<script src="popup.js"></script>"#, with: "")
        XCTAssertFalse(
            inlinedHTML.contains("<link"),
            "Expected tokens.css and popup.css <link> tags to be inlined"
        )
        XCTAssertTrue(
            inlinedHTML.contains("var(--size-"),
            "Expected popup.css typography token variables to be inlined"
        )
        return inlinedHTML
    }

    @MainActor
    private func renderPopupAndAttachScreenshot(
        popupHTML: String,
        tokensCSS: String,
        popupCSS: String,
        rootFontSizePx: Int,
        screenshotName: String
    ) async throws -> PopupMeasurement {
        let inlinedHTML = inlinePopupHTML(
            popupHTML: popupHTML,
            tokensCSS: tokensCSS,
            popupCSS: popupCSS,
            rootFontSizePx: rootFontSizePx
        )

        let webView = WKWebView(frame: NSRect(x: 0, y: 0, width: 320, height: 240))
        let waiter = NavigationWaiter()
        webView.navigationDelegate = waiter
        webView.loadHTMLString(inlinedHTML, baseURL: nil)
        try await waiter.wait()

        let measureScript = """
            (() => {
              const h = document.getElementById('popup-heading');
              const s = document.getElementById('popup-status');
              return [
                h.getBoundingClientRect().height,
                s.getBoundingClientRect().height,
                parseFloat(getComputedStyle(h).fontSize),
                parseFloat(getComputedStyle(s).fontSize)
              ];
            })()
            """
        let raw = try await webView.evaluateJavaScript(measureScript)
        let values = try XCTUnwrap(raw as? [Double])
        XCTAssertEqual(values.count, 4)

        let image = try await webView.takeSnapshot(configuration: WKSnapshotConfiguration())
        let tiffData = try XCTUnwrap(image.tiffRepresentation)
        let rep = try XCTUnwrap(NSBitmapImageRep(data: tiffData))
        let pngData = try XCTUnwrap(rep.representation(using: .png, properties: [:]))

        let attachment = XCTAttachment(data: pngData, uniformTypeIdentifier: "public.png")
        attachment.name = screenshotName
        attachment.lifetime = .keepAlways
        add(attachment)

        return PopupMeasurement(
            rootFontSizePx: rootFontSizePx,
            headingHeight: values[0],
            statusHeight: values[1],
            headingFontPx: values[2],
            statusFontPx: values[3]
        )
    }
}
