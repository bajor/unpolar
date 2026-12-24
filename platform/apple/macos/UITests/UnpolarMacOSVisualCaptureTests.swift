import AppKit
import Foundation
import WebKit
import XCTest

private struct MacOSVisualElementMetric: Codable {
    let identifier: String
    let width: Double
    let height: Double
    let truncated: Bool
    let overflowsContainer: Bool
}

private struct MacOSVisualScreenMetrics: Codable {
    let platform: String
    let screen: String
    let appearance: String
    let textSize: String
    let elements: [MacOSVisualElementMetric]
}

private struct MacOSPopupVariant {
    let appearance: String
    let nsAppearanceName: NSAppearance.Name
    let textSize: String
    let rootPx: Int
}

private struct MacOSPopupAssets {
    let html: String
    let tokensCSS: String
    let popupCSS: String
}

@MainActor
private final class MacOSPopupNavWaiter: NSObject, WKNavigationDelegate {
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
                    domain: "UnpolarMacOSVisualCaptureTests",
                    code: 2,
                    userInfo: [NSLocalizedDescriptionKey: "Timed out waiting for macOS WKWebView load"]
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

/// Native macOS visual screenshot and layout-metrics capture suite (Task P12, macos-app-visual).
/// Captures the inert macOS shell in light and dark appearance (native Font.TextStyle per P11 Deliver item 1)
/// and the bundled Safari extension popup in light/dark at 16px default and 32px largest text size.
/// @task-P12 @entry-platform-apple-macos-20261224-01
final class UnpolarMacOSVisualCaptureTests: XCTestCase {
    override func setUpWithError() throws {
        continueAfterFailure = false
    }

    /// @task-P12 @entry-platform-apple-macos-20261224-01
    @MainActor func testCaptureMacShellLightAndDark() throws {
        let tempDir = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-macos-visual-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: tempDir, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: tempDir) }

        let variants: [(String, [String])] = [
            ("light", ["-NSRequiresAquaSystemAppearance", "YES"]),
            ("dark", ["-NSRequiresAquaSystemAppearance", "NO", "-AppleInterfaceStyle", "Dark"]),
        ]
        for (appearance, styleArgs) in variants {
            try captureMacShellVariant(tempDir: tempDir, appearance: appearance, styleArgs: styleArgs)
        }
    }

    /// @task-P12 @entry-platform-apple-macos-20261224-01
    @MainActor func testCaptureExtensionPopupVisualMatrix() async throws {
        let assets = try loadPopupAssets()
        let variants = [
            MacOSPopupVariant(appearance: "light", nsAppearanceName: .aqua, textSize: "default", rootPx: 16),
            MacOSPopupVariant(
                appearance: "light", nsAppearanceName: .aqua, textSize: "accessibility-max", rootPx: 32),
            MacOSPopupVariant(
                appearance: "dark", nsAppearanceName: .darkAqua, textSize: "default", rootPx: 16),
            MacOSPopupVariant(
                appearance: "dark", nsAppearanceName: .darkAqua, textSize: "accessibility-max", rootPx: 32),
        ]
        for variant in variants {
            let metric = try await capturePopupVariant(assets: assets, variant: variant)
            XCTAssertFalse(
                metric.overflowsContainer,
                "Extension popup overflowed container at \(variant.appearance)/\(variant.textSize)"
            )
        }
    }

    @MainActor private func captureMacShellVariant(
        tempDir: URL,
        appearance: String,
        styleArgs: [String]
    ) throws {
        let app = XCUIApplication()
        app.launchArguments =
            [
                "-AppleLanguages",
                "(en)",
                "--unpolar-fixture-mode",
                "--unpolar-app-group-temp-dir=\(tempDir.path)",
            ] + styleArgs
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

        let winFrame = app.windows.firstMatch.frame
        let elements = [titleEl, statusEl, privacyEl]
        let metrics = elements.enumerated().map { idx, element -> MacOSVisualElementMetric in
            let frame = element.frame
            let overlapsNext =
                idx + 1 < elements.count && frame.maxY > elements[idx + 1].frame.minY + 1
            let overflows =
                frame.minX < winFrame.minX - 1
                || frame.maxX > winFrame.maxX + 1
                || frame.maxY > winFrame.maxY + 1
                || frame.height <= 0
                || overlapsNext
            return MacOSVisualElementMetric(
                identifier: element.identifier,
                width: Double(frame.width),
                height: Double(frame.height),
                truncated: overlapsNext || frame.height <= 0,
                overflowsContainer: overflows
            )
        }

        let shot = XCTAttachment(screenshot: app.windows.firstMatch.screenshot())
        shot.name = "visual-mac-inert-status-\(appearance)-default.png"
        shot.lifetime = .keepAlways
        add(shot)

        let payload = MacOSVisualScreenMetrics(
            platform: "macos",
            screen: "UnpolarInertStatusView",
            appearance: appearance,
            textSize: "default",
            elements: metrics
        )
        try attachMetrics(payload, name: "visual-metrics-mac-inert-status-\(appearance)-default.json")
    }

    private static let popupOverflowScript = """
        (() => {
          const vw = window.innerWidth;
          const vh = window.innerHeight;
          const r = document.querySelector('.popup-root');
          const h = document.getElementById('popup-heading');
          const s = document.getElementById('popup-status');
          const els = [r, h, s];
          const overflowX = document.documentElement.scrollWidth > vw + 1
            || els.some(e => e.scrollWidth > e.clientWidth + 1 || e.getBoundingClientRect().right > vw + 1);
          const overflowY = document.documentElement.scrollHeight > vh + 1
            || els.some(e => e.getBoundingClientRect().bottom > vh + 1);
          return [
            overflowX ? 1 : 0,
            overflowY ? 1 : 0,
            r.getBoundingClientRect().width,
            r.getBoundingClientRect().height
          ];
        })()
        """

    @MainActor private func capturePopupVariant(
        assets: MacOSPopupAssets,
        variant: MacOSPopupVariant
    ) async throws -> MacOSVisualElementMetric {
        let inlined = inlinePopupHTML(assets: assets, variant: variant)
        let webView = WKWebView(frame: NSRect(x: 0, y: 0, width: 320, height: 260))
        webView.appearance = NSAppearance(named: variant.nsAppearanceName)
        let waiter = MacOSPopupNavWaiter()
        webView.navigationDelegate = waiter
        webView.loadHTMLString(inlined, baseURL: nil)
        try await waiter.wait()

        let raw = try await webView.evaluateJavaScript(Self.popupOverflowScript)
        let values = try XCTUnwrap(raw as? [Double])
        let image = try await webView.takeSnapshot(configuration: WKSnapshotConfiguration())
        let tiffData = try XCTUnwrap(image.tiffRepresentation)
        let rep = try XCTUnwrap(NSBitmapImageRep(data: tiffData))
        let pngData = try XCTUnwrap(rep.representation(using: .png, properties: [:]))
        let shot = XCTAttachment(data: pngData, uniformTypeIdentifier: "public.png")
        shot.name = "visual-popup-\(variant.appearance)-\(variant.textSize).png"
        shot.lifetime = .keepAlways
        add(shot)

        let metric = MacOSVisualElementMetric(
            identifier: "popup-root",
            width: values[2],
            height: values[3],
            truncated: values[0] > 0 || values[1] > 0,
            overflowsContainer: values[0] > 0 || values[1] > 0
        )
        let payload = MacOSVisualScreenMetrics(
            platform: "macos-extension-popup",
            screen: "SafariExtensionPopup",
            appearance: variant.appearance,
            textSize: variant.textSize,
            elements: [metric]
        )
        try attachMetrics(
            payload, name: "visual-metrics-popup-\(variant.appearance)-\(variant.textSize).json")
        return metric
    }

    private func inlinePopupHTML(assets: MacOSPopupAssets, variant: MacOSPopupVariant) -> String {
        let inlined = assets.html
            .replacingOccurrences(
                of: #"<link rel="stylesheet" href="tokens.css" />"#,
                with: "<style>html { font-size: \(variant.rootPx)px; }\n\(assets.tokensCSS)</style>"
            )
            .replacingOccurrences(
                of: #"<link rel="stylesheet" href="popup.css" />"#,
                with: "<style>\(assets.popupCSS)</style>"
            )
            .replacingOccurrences(of: #"<script src="popup.js"></script>"#, with: "")
        XCTAssertFalse(inlined.contains("<link"), "Expected tokens.css and popup.css links to be inlined")
        return inlined
    }

    private func loadPopupAssets() throws -> MacOSPopupAssets {
        let suffix = "Unpolar.app/Contents/PlugIns/UnpolarSafariExtension.appex/Contents/Resources"
        var dir = Bundle(for: Self.self).bundleURL
        for _ in 0..<6 {
            dir = dir.deletingLastPathComponent()
            let candidate = dir.appendingPathComponent(suffix)
            if FileManager.default.fileExists(atPath: candidate.appendingPathComponent("popup.html").path) {
                return MacOSPopupAssets(
                    html: try String(
                        contentsOf: candidate.appendingPathComponent("popup.html"), encoding: .utf8),
                    tokensCSS: try String(
                        contentsOf: candidate.appendingPathComponent("tokens.css"), encoding: .utf8),
                    popupCSS: try String(
                        contentsOf: candidate.appendingPathComponent("popup.css"), encoding: .utf8)
                )
            }
        }
        throw NSError(
            domain: "UnpolarMacOSVisualCaptureTests",
            code: 1,
            userInfo: [NSLocalizedDescriptionKey: "Missing bundled macOS Safari extension popup resources"]
        )
    }

    private func attachMetrics(_ metrics: MacOSVisualScreenMetrics, name: String) throws {
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
        let text = String(bytes: try encoder.encode(metrics), encoding: .utf8) ?? ""
        let attachment = XCTAttachment(string: text)
        attachment.name = name
        attachment.lifetime = .keepAlways
        add(attachment)
    }
}
