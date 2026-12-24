import Foundation
import UIKit
import WebKit
import XCTest

private struct IOSPopupElementMetric: Codable {
    let identifier: String
    let width: Double
    let height: Double
    let truncated: Bool
    let overflowsContainer: Bool
}

private struct IOSPopupScreenMetrics: Codable {
    let platform: String
    let screen: String
    let appearance: String
    let textSize: String
    let elements: [IOSPopupElementMetric]
}

private struct IOSPopupVariant {
    let appearance: String
    let uiStyle: UIUserInterfaceStyle
    let textSize: String
    let rootPx: Int
}

private struct IOSPopupAssets {
    let html: String
    let tokensCSS: String
    let popupCSS: String
}

@MainActor
private final class IOSPopupNavWaiter: NSObject, WKNavigationDelegate {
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
                    domain: "UnpolarIOSPopupVisualTests",
                    code: 2,
                    userInfo: [NSLocalizedDescriptionKey: "Timed out waiting for iOS WKWebView load"]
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

/// Hosted iOS test capturing the real bundled Safari Web Extension popup inside Unpolar.app
/// across light/dark appearances and 16px/32px root text size (Task P12, ios-app-visual).
/// @task-P12 @entry-platform-apple-ios-20261224-01
final class UnpolarIOSPopupVisualTests: XCTestCase {
    override func setUpWithError() throws {
        continueAfterFailure = false
    }

    /// @task-P12 @entry-platform-apple-ios-20261224-01
    @MainActor func testCaptureExtensionPopupVisualMatrix() async throws {
        let assets = try loadBundledExtensionPopupAssets()
        let variants = [
            IOSPopupVariant(appearance: "light", uiStyle: .light, textSize: "default", rootPx: 16),
            IOSPopupVariant(appearance: "light", uiStyle: .light, textSize: "accessibility-max", rootPx: 32),
            IOSPopupVariant(appearance: "dark", uiStyle: .dark, textSize: "default", rootPx: 16),
            IOSPopupVariant(appearance: "dark", uiStyle: .dark, textSize: "accessibility-max", rootPx: 32),
        ]
        for variant in variants {
            let metric = try await capturePopupVariant(assets: assets, variant: variant)
            XCTAssertFalse(
                metric.overflowsContainer,
                "Extension popup overflowed container at \(variant.appearance)/\(variant.textSize)"
            )
        }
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
        assets: IOSPopupAssets,
        variant: IOSPopupVariant
    ) async throws -> IOSPopupElementMetric {
        let inlined = inlinePopupHTML(assets: assets, variant: variant)
        let bounds = CGRect(x: 0, y: 0, width: 320, height: 260)
        let windowScene = try XCTUnwrap(
            UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first
        )
        let hostWindow = UIWindow(windowScene: windowScene)
        hostWindow.frame = bounds
        hostWindow.overrideUserInterfaceStyle = variant.uiStyle
        let webView = WKWebView(frame: bounds)
        webView.overrideUserInterfaceStyle = variant.uiStyle
        webView.scrollView.contentInsetAdjustmentBehavior = .never
        hostWindow.addSubview(webView)
        defer { webView.removeFromSuperview() }
        let waiter = IOSPopupNavWaiter()
        webView.navigationDelegate = waiter
        webView.loadHTMLString(inlined, baseURL: nil)
        try await waiter.wait()

        let raw = try await webView.evaluateJavaScript(Self.popupOverflowScript)
        let values = try XCTUnwrap(raw as? [Double])
        let snapshotImage = try await webView.takeSnapshot(configuration: WKSnapshotConfiguration())
        let pngData = try XCTUnwrap(snapshotImage.pngData())
        let shot = XCTAttachment(data: pngData, uniformTypeIdentifier: "public.png")
        shot.name = "visual-popup-\(variant.appearance)-\(variant.textSize).png"
        shot.lifetime = .keepAlways
        add(shot)

        let metric = IOSPopupElementMetric(
            identifier: "popup-root",
            width: values[2],
            height: values[3],
            truncated: values[0] > 0 || values[1] > 0,
            overflowsContainer: values[0] > 0 || values[1] > 0
        )
        let payload = IOSPopupScreenMetrics(
            platform: "ios-extension-popup",
            screen: "SafariExtensionPopup",
            appearance: variant.appearance,
            textSize: variant.textSize,
            elements: [metric]
        )
        try attachMetrics(
            payload, name: "visual-metrics-popup-\(variant.appearance)-\(variant.textSize).json")
        return metric
    }

    private func attachMetrics(_ payload: IOSPopupScreenMetrics, name: String) throws {
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
        let text = String(bytes: try encoder.encode(payload), encoding: .utf8) ?? ""
        let attachment = XCTAttachment(string: text)
        attachment.name = name
        attachment.lifetime = .keepAlways
        add(attachment)
    }

    private func inlinePopupHTML(assets: IOSPopupAssets, variant: IOSPopupVariant) -> String {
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

    private func loadBundledExtensionPopupAssets() throws -> IOSPopupAssets {
        let appexDir = Bundle.main.bundleURL.appendingPathComponent("PlugIns/UnpolarSafariExtension.appex")
        return IOSPopupAssets(
            html: try String(contentsOf: appexDir.appendingPathComponent("popup.html"), encoding: .utf8),
            tokensCSS: try String(contentsOf: appexDir.appendingPathComponent("tokens.css"), encoding: .utf8),
            popupCSS: try String(contentsOf: appexDir.appendingPathComponent("popup.css"), encoding: .utf8)
        )
    }
}
