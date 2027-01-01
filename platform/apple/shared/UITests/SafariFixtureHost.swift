import Foundation
import Network
import XCTest
import os

/// Construction errors enforcing strict loopback-only, non-ephemeral fixture host bounds (Task 020a).
enum FixtureEndpointError: Error, Equatable, Sendable {
    case nonLoopbackHost(String)
    case ephemeralPortForbidden
}

/// Validated isolated loopback endpoint for Safari fixture tests (Task 020a).
/// Rejects `0.0.0.0` (which triggers iPadOS Local Network prompts) and port `0`
/// (ephemeral ports break Safari's persisted one-time loopback permission).
struct FixtureLoopbackEndpoint: Equatable, Sendable {
    static let loopbackHost = "127.0.0.1"
    static let defaultPort: UInt16 = 41973

    let host: String
    let port: UInt16

    init(host: String = loopbackHost, port: UInt16 = defaultPort) throws {
        guard host == Self.loopbackHost else {
            throw FixtureEndpointError.nonLoopbackHost(host)
        }
        guard port != 0 else {
            throw FixtureEndpointError.ephemeralPortForbidden
        }
        self.host = host
        self.port = port
    }

    static func defaultEndpoint() throws -> FixtureLoopbackEndpoint {
        try FixtureLoopbackEndpoint()
    }

    var hostPortHeader: String {
        "\(host):\(port)"
    }

    func pageURL(path: String) throws -> URL {
        guard let url = URL(string: "http://\(host):\(port)\(path)") else {
            throw URLError(.badURL)
        }
        return url
    }
}

/// Privacy-safe summary of one HTTP request observed by `SafariFixtureHost` (B5).
struct FixtureRequestRecord: Equatable, Codable, Sendable {
    let method: String
    let path: String
    let hostHeader: String
    let isLoopbackHost: Bool
    let hasRequestBody: Bool
    let statusCode: Int
}

enum SafariFixtureHostError: Error, Equatable, Sendable {
    case invalidPort(UInt16)
    case listenerFailed(String)
    case listenerCancelled
}

/// In-process `NWListener` fixture host embedded strictly in `XCUITest` runners (Task 020a).
/// Explicitly binds to `127.0.0.1:<port>` (never `0.0.0.0`, never random port) and serves
/// only synthetic HTML pages with strict no-network CSP headers.
actor SafariFixtureHost {
    static let syntheticHeading = "Unpolar Synthetic Safari Fixture"
    static let syntheticMarkerAttribute = "data-unpolar-synthetic=\"true\""
    static let inertCanaryMarkerText = "unpolar-fixture-inert-loaded"

    static let syntheticFeedHTML: String = """
        <!doctype html>
        <html lang="en">
          <head>
            <meta charset="utf-8" />
            <meta name="viewport" content="width=device-width, initial-scale=1" />
            <title>Unpolar Isolated Synthetic Fixture</title>
          </head>
          <body>
            <main data-unpolar-synthetic="true">
              <h1>Unpolar Synthetic Safari Fixture</h1>
              <article data-synthetic-item="post-001">
                <p>Synthetic fixture entry one: seasonal garden maintenance schedule update.</p>
              </article>
              <article data-synthetic-item="post-002">
                <p>Synthetic fixture entry two: local library weekend reading hours notice.</p>
              </article>
            </main>
          </body>
        </html>
        """

    let endpoint: FixtureLoopbackEndpoint
    private let queue = DispatchQueue(label: "app.unpolar.uitests.safari-fixture-host")
    private var listener: NWListener?
    private var activeConnections: [ObjectIdentifier: NWConnection] = [:]
    private var requestLog: [FixtureRequestRecord] = []

    init(endpoint: FixtureLoopbackEndpoint) {
        self.endpoint = endpoint
    }

    func start() async throws {
        guard let nwPort = NWEndpoint.Port(rawValue: endpoint.port) else {
            throw SafariFixtureHostError.invalidPort(endpoint.port)
        }
        let parameters = NWParameters.tcp
        parameters.requiredLocalEndpoint = .hostPort(host: .ipv4(.loopback), port: nwPort)

        let newListener = try NWListener(using: parameters)
        self.listener = newListener

        newListener.newConnectionHandler = { [weak self] connection in
            Task {
                await self?.accept(connection)
            }
        }

        do {
            try await withCheckedThrowingContinuation { (continuation: CheckedContinuation<Void, Error>) in
                let gate = ListenerStartGate(continuation: continuation)
                newListener.stateUpdateHandler = { state in
                    switch state {
                    case .ready:
                        gate.succeed()
                    case .waiting(let error), .failed(let error):
                        newListener.cancel()
                        gate.fail(SafariFixtureHostError.listenerFailed(error.localizedDescription))
                    case .cancelled:
                        gate.fail(SafariFixtureHostError.listenerCancelled)
                    default:
                        break
                    }
                }
                newListener.start(queue: queue)
            }
        } catch {
            self.listener = nil
            throw error
        }
    }

    func stop() async {
        for connection in activeConnections.values {
            connection.cancel()
        }
        activeConnections.removeAll()
        guard let activeListener = listener else {
            return
        }
        listener = nil
        activeListener.newConnectionHandler = nil
        await withCheckedContinuation { (continuation: CheckedContinuation<Void, Never>) in
            let gate = ListenerStopGate(continuation: continuation)
            queue.async {
                if case .cancelled = activeListener.state {
                    gate.complete()
                    return
                }
                activeListener.stateUpdateHandler = { state in
                    if case .cancelled = state {
                        gate.complete()
                    }
                }
                activeListener.cancel()
            }
        }
    }

    func recordedRequests() -> [FixtureRequestRecord] {
        requestLog
    }

    private static let maxHeaderBytes = 16_384
    private static let headerTerminator = Data("\r\n\r\n".utf8)

    private func accept(_ connection: NWConnection) {
        let key = ObjectIdentifier(connection)
        activeConnections[key] = connection
        connection.stateUpdateHandler = { [weak self] state in
            switch state {
            case .cancelled, .failed:
                Task { await self?.removeConnection(key) }
            default:
                break
            }
        }
        connection.start(queue: queue)
        receiveNextChunk(connection: connection, key: key, accumulated: Data())
    }

    private func receiveNextChunk(connection: NWConnection, key: ObjectIdentifier, accumulated: Data) {
        let remaining = Self.maxHeaderBytes - accumulated.count
        guard remaining > 0 else {
            handleCompletedRequest(data: accumulated, connection: connection, key: key)
            return
        }
        let onReceive: ReceiveHandler = { [weak self] data, _, done, err in
            let chunk = ReceivedChunk(data: data, isComplete: done, error: err)
            Task {
                await self?.handleChunk(chunk, connection: connection, key: key, accumulated: accumulated)
            }
        }
        connection.receive(minimumIncompleteLength: 1, maximumLength: remaining, completion: onReceive)
    }

    private func handleChunk(
        _ chunk: ReceivedChunk,
        connection: NWConnection,
        key: ObjectIdentifier,
        accumulated: Data
    ) {
        if chunk.error != nil {
            connection.cancel()
            removeConnection(key)
            return
        }
        var buffer = accumulated
        if let data = chunk.data, !data.isEmpty {
            buffer.append(data)
        }
        if buffer.range(of: Self.headerTerminator) != nil || buffer.count >= Self.maxHeaderBytes {
            handleCompletedRequest(data: buffer, connection: connection, key: key)
            return
        }
        if chunk.isComplete || chunk.data == nil || chunk.data?.isEmpty == true {
            // Safari speculative preconnect closed without sending an HTTP request.
            if buffer.isEmpty {
                connection.cancel()
                removeConnection(key)
                return
            }
            handleCompletedRequest(data: buffer, connection: connection, key: key)
            return
        }
        receiveNextChunk(connection: connection, key: key, accumulated: buffer)
    }

    private func removeConnection(_ key: ObjectIdentifier) {
        activeConnections.removeValue(forKey: key)
    }

    private func handleCompletedRequest(data: Data, connection: NWConnection, key: ObjectIdentifier) {
        let rawRequest = String(bytes: data, encoding: .utf8) ?? ""
        let parsed = SafariFixtureHTTP.parseRequest(rawRequest, expectedHostPort: endpoint.hostPortHeader)
        let response = SafariFixtureHTTP.buildResponse(for: parsed, syntheticHTML: Self.syntheticFeedHTML)
        requestLog.append(
            FixtureRequestRecord(
                method: parsed.method,
                path: parsed.path,
                hostHeader: parsed.hostHeader,
                isLoopbackHost: parsed.isLoopbackHost,
                hasRequestBody: parsed.hasBody,
                statusCode: response.statusCode
            )
        )

        connection.send(
            content: response.wireData,
            completion: .contentProcessed { [weak self] _ in
                connection.cancel()
                Task { await self?.removeConnection(key) }
            }
        )
    }
}

private typealias ReceiveHandler = @Sendable (Data?, NWConnection.ContentContext?, Bool, NWError?) -> Void

private struct ReceivedChunk: Sendable {
    let data: Data?
    let isComplete: Bool
    let error: NWError?
}

/// Pure HTTP request parsing and synthetic response formatting for `SafariFixtureHost`.
private enum SafariFixtureHTTP {
    struct ParsedRequest {
        let method: String
        let path: String
        let query: String
        let hostHeader: String
        let isLoopbackHost: Bool
        let hasBody: Bool
    }

    struct BuiltResponse {
        let statusCode: Int
        let wireData: Data
    }

    static func parseRequest(_ raw: String, expectedHostPort: String) -> ParsedRequest {
        let sections = raw.components(separatedBy: "\r\n\r\n")
        let headerBlock = sections.first ?? ""
        let bodyText = sections.count > 1 ? sections.dropFirst().joined(separator: "\r\n\r\n") : ""
        let lines = headerBlock.components(separatedBy: "\r\n")
        let requestLineParts = (lines.first ?? "").split(separator: " ")
        let method = requestLineParts.first.map(String.init) ?? "INVALID"
        let rawTarget = requestLineParts.count > 1 ? String(requestLineParts[1]) : "/"
        let targetParts = rawTarget.split(separator: "?", maxSplits: 1)
        let path = targetParts.first.map(String.init) ?? "/"
        let query = targetParts.count > 1 ? String(targetParts[1]) : ""

        var hostHeader = ""
        for line in lines.dropFirst() {
            let parts = line.split(separator: ":", maxSplits: 1)
            if parts.count == 2, parts[0].trimmingCharacters(in: .whitespaces).lowercased() == "host" {
                hostHeader = parts[1].trimmingCharacters(in: .whitespaces)
                break
            }
        }
        let allowedHosts: Set<String> = [expectedHostPort, FixtureLoopbackEndpoint.loopbackHost]
        return ParsedRequest(
            method: method,
            path: path,
            query: query,
            hostHeader: hostHeader,
            isLoopbackHost: allowedHosts.contains(hostHeader),
            hasBody: !bodyText.isEmpty
        )
    }

    private static func wrapFixtureHTML(title: String, body: String) -> String {
        "<!doctype html><html><head><meta charset=\"utf-8\"><title>\(title)</title></head>"
            + "<body>\(body)</body></html>\n"
    }

    private static func bundledSiteFixtureHTML(path: String, query: String) -> String? {
        let isBroken = query.contains("mode=broken")
        switch path {
        case "/fixture-045a/x/home":
            let inner =
                isBroken
                ? "<main data-testid=\"primaryColumn\"><div>Unrecognized synthetic X markup</div></main>"
                : "<main data-testid=\"primaryColumn\"><article data-testid=\"tweet\">"
                    + "<a href=\"/synthetic/status/100001\">"
                    + "<time datetime=\"2026-12-29T10:00:00Z\"></time></a>"
                    + "<div data-testid=\"tweetText\">Synthetic civic budget transit update.</div>"
                    + "</article></main>"
            return wrapFixtureHTML(title: isBroken ? "X Broken Fixture" : "X Fixture", body: inner)
        case "/fixture-045a/instagram", "/fixture-045a/instagram/":
            let inner =
                isBroken
                ? "<main><section>Unrecognized synthetic Instagram feed markup</section></main>"
                : "<main><article><header><a href=\"/synthetic_author/\">synthetic_author</a></header>"
                    + "<a href=\"/p/SYNTH101/\"><time datetime=\"2026-12-29T10:00:00Z\"></time></a>"
                    + "<img alt=\"Synthetic photo\"><div dir=\"auto\">Synthetic park cleanup caption.</div>"
                    + "</article></main>"
            return wrapFixtureHTML(
                title: isBroken ? "Instagram Broken Fixture" : "Instagram Fixture", body: inner
            )
        case "/fixture-045a/instagram/explore", "/fixture-045a/instagram/explore/":
            return wrapFixtureHTML(
                title: "Instagram Explore Fixture",
                body: "<main><section>Synthetic Explore Grid</section></main>"
            )
        default:
            return nil
        }
    }

    static func buildResponse(for request: ParsedRequest, syntheticHTML: String) -> BuiltResponse {
        guard request.method == "GET" || request.method == "HEAD" else {
            return BuiltResponse(
                statusCode: 405,
                wireData: formatWireResponse(
                    status: "405 Method Not Allowed",
                    contentType: "text/plain",
                    body: "Method Not Allowed\n"
                )
            )
        }
        if let fixture045aHTML = bundledSiteFixtureHTML(path: request.path, query: request.query) {
            let body = request.method == "HEAD" ? "" : fixture045aHTML
            return BuiltResponse(
                statusCode: 200,
                wireData: formatWireResponse(
                    status: "200 OK",
                    contentType: "text/html; charset=utf-8",
                    body: body
                )
            )
        }
        guard
            request.path == "/" || request.path == "/feed"
                || request.path == "/bridge-probe" || request.path == "/bridge-origin-mismatch"
                || request.path == "/lifecycle-canary" || request.path == "/page-activation-canary"
        else {
            return BuiltResponse(
                statusCode: 404,
                wireData: formatWireResponse(
                    status: "404 Not Found",
                    contentType: "text/plain",
                    body: "Not Found\n"
                )
            )
        }
        let body = request.method == "HEAD" ? "" : syntheticHTML
        return BuiltResponse(
            statusCode: 200,
            wireData: formatWireResponse(
                status: "200 OK",
                contentType: "text/html; charset=utf-8",
                body: body
            )
        )
    }

    private static func formatWireResponse(status: String, contentType: String, body: String) -> Data {
        let bodyData = Data(body.utf8)
        let headers = [
            "HTTP/1.1 \(status)",
            "Content-Type: \(contentType)",
            "Content-Length: \(bodyData.count)",
            "Cache-Control: no-store",
            "Content-Security-Policy: default-src 'self'; connect-src 'none'; img-src 'none'; script-src 'none'",
            "Connection: close",
            "",
            "",
        ].joined(separator: "\r\n")
        var payload = Data(headers.utf8)
        payload.append(bodyData)
        return payload
    }
}

/// Shared XCUITest driver for iOS/iPadOS and macOS Safari fixture route verification (Task 020a, B1 & B5).
enum SafariFixtureRouteRunner {
    @MainActor static func verifyLoopbackHostLifecycle() async throws {
        XCTAssertThrowsError(try FixtureLoopbackEndpoint(host: "0.0.0.0", port: 41973))
        XCTAssertThrowsError(try FixtureLoopbackEndpoint(host: "127.0.0.1", port: 0))

        let endpoint = try FixtureLoopbackEndpoint.defaultEndpoint()
        let url = try endpoint.pageURL(path: "/feed")

        let host = SafariFixtureHost(endpoint: endpoint)
        try await host.start()
        do {
            let (data, response) = try await URLSession.shared.data(from: url)
            let httpResponse = try XCTUnwrap(response as? HTTPURLResponse)
            XCTAssertEqual(httpResponse.statusCode, 200)
            XCTAssertEqual(httpResponse.value(forHTTPHeaderField: "Cache-Control"), "no-store")
            XCTAssertTrue(
                (httpResponse.value(forHTTPHeaderField: "Content-Security-Policy") ?? "")
                    .contains("connect-src 'none'")
            )

            let body = String(bytes: data, encoding: .utf8) ?? ""
            XCTAssertTrue(body.contains(SafariFixtureHost.syntheticHeading))
            XCTAssertTrue(body.contains(SafariFixtureHost.syntheticMarkerAttribute))

            let requests = await host.recordedRequests()
            XCTAssertEqual(requests.count, 1)
            XCTAssertTrue(requests.allSatisfy { $0.isLoopbackHost && !$0.hasRequestBody })
        } catch {
            await host.stop()
            throw error
        }
        await host.stop()

        let secondHost = SafariFixtureHost(endpoint: endpoint)
        try await secondHost.start()
        do {
            let (_, secondResponse) = try await URLSession.shared.data(from: url)
            XCTAssertEqual((secondResponse as? HTTPURLResponse)?.statusCode, 200)
        } catch {
            await secondHost.stop()
            throw error
        }
        await secondHost.stop()
    }

    @MainActor static func verifyRealSafariInertCanary(
        in testCase: XCTestCase,
        safariBundleIdentifier: String,
        terminateBeforeOpen: Bool,
        activateAfterOpen: Bool,
        attachmentName: String
    ) async throws {
        let endpoint = try FixtureLoopbackEndpoint.defaultEndpoint()
        let feedURL = try endpoint.pageURL(path: "/feed")
        let rootURL = try endpoint.pageURL(path: "/")
        let host = SafariFixtureHost(endpoint: endpoint)
        try await host.start()

        let safari = XCUIApplication(bundleIdentifier: safariBundleIdentifier)
        if terminateBeforeOpen {
            safari.terminate()
        }

        var missingHeadingURL: String?
        var missingCanaryURL: String?
        for pageURL in [feedURL, rootURL] {
            safari.open(pageURL)
            if activateAfterOpen {
                safari.activate()
            }
            let heading = safari.webViews.staticTexts[SafariFixtureHost.syntheticHeading].firstMatch
            if !heading.waitForExistence(timeout: 20) {
                missingHeadingURL = pageURL.absoluteString
                break
            }
            let inertMarker = safari.webViews.staticTexts[SafariFixtureHost.inertCanaryMarkerText].firstMatch
            if !inertMarker.waitForExistence(timeout: 15) {
                missingCanaryURL = pageURL.absoluteString
                break
            }
        }

        let requests = await host.recordedRequests()
        await host.stop()
        attachRequestLog(requests, name: attachmentName, to: testCase)

        if let missingHeadingURL {
            XCTFail("Safari did not render synthetic fixture page at \(missingHeadingURL)")
            return
        }
        if let missingCanaryURL {
            XCTFail(
                "Signed Debug extension inert content script did not load on \(missingCanaryURL). "
                    + "Confirm Unpolar Safari extension is enabled and allowed on \(endpoint.hostPortHeader)."
            )
            return
        }

        XCTAssertGreaterThanOrEqual(requests.count, 2)
        XCTAssertTrue(
            requests.allSatisfy { $0.isLoopbackHost && !$0.hasRequestBody },
            "Fixture host observed unexpected non-loopback or non-synthetic traffic: \(requests)"
        )
    }

    struct SafariBridgeProbeConfig {
        let safariBundleIdentifier: String
        let appBundleIdentifier: String
        let terminateSafariBeforeOpen: Bool
        let activateAfterOpen: Bool
        let attachmentName: String
    }

    /// Real-Safari native bridge round-trip and origin-mismatch check with app closed (Task 021, B1, B2, A2).
    @MainActor static func verifyRealSafariNativeBridgeWithAppClosed(
        in testCase: XCTestCase,
        config: SafariBridgeProbeConfig
    ) async throws {
        let containingApp = XCUIApplication()
        containingApp.terminate()
        assertContainingAppClosed(containingApp, bundleIdentifier: config.appBundleIdentifier)

        let runSuffix = String(UUID().uuidString.prefix(8)).lowercased()
        let endpoint = try FixtureLoopbackEndpoint.defaultEndpoint()
        let probeURL = try endpoint.pageURL(path: "/bridge-probe?probeRun=\(runSuffix)")
        let mismatchURL = try endpoint.pageURL(path: "/bridge-origin-mismatch?probeRun=\(runSuffix)")
        let host = SafariFixtureHost(endpoint: endpoint)
        try await host.start()

        let safari = XCUIApplication(bundleIdentifier: config.safariBundleIdentifier)
        if config.terminateSafariBeforeOpen {
            safari.terminate()
        }

        let failureMessage = runSafariBridgeProbes(
            safari: safari,
            probeURL: probeURL,
            mismatchURL: mismatchURL,
            runSuffix: runSuffix,
            activateAfterOpen: config.activateAfterOpen
        )

        let requests = await host.recordedRequests()
        await host.stop()
        attachRequestLog(requests, name: config.attachmentName, to: testCase)

        if let failureMessage {
            XCTFail(failureMessage)
            return
        }

        assertContainingAppClosed(containingApp, bundleIdentifier: config.appBundleIdentifier)
        XCTAssertGreaterThanOrEqual(requests.count, 2)
        XCTAssertTrue(
            requests.allSatisfy { $0.isLoopbackHost && !$0.hasRequestBody },
            "Fixture host observed unexpected non-loopback or non-synthetic traffic: \(requests)"
        )
    }

    @MainActor private static func assertContainingAppClosed(
        _ containingApp: XCUIApplication,
        bundleIdentifier: String
    ) {
        XCTAssertEqual(
            containingApp.state,
            .notRunning,
            "Containing app must remain closed during Safari native bridge transport (A2)."
        )
        #if os(macOS)
            XCTAssertTrue(
                NSRunningApplication.runningApplications(withBundleIdentifier: bundleIdentifier).isEmpty,
                "Containing macOS app process must not serve bridge transport (A2)."
            )
        #endif
    }

    @MainActor private static func runSafariBridgeProbes(
        safari: XCUIApplication,
        probeURL: URL,
        mismatchURL: URL,
        runSuffix: String,
        activateAfterOpen: Bool
    ) -> String? {
        let expectedOk = "unpolar-bridge-ok:req-safari-b1-\(runSuffix):paused.agreementMissing"
        let expectedRejected = "unpolar-bridge-rejected:req-safari-b2-\(runSuffix):origin_mismatch"

        safari.open(probeURL)
        if activateAfterOpen {
            safari.activate()
        }
        guard safari.webViews.staticTexts[expectedOk].firstMatch.waitForExistence(timeout: 20) else {
            return "Safari did not render expected bridge reply marker '\(expectedOk)' on \(probeURL)."
        }
        safari.open(mismatchURL)
        if activateAfterOpen {
            safari.activate()
        }
        guard safari.webViews.staticTexts[expectedRejected].firstMatch.waitForExistence(timeout: 20) else {
            return
                "Safari did not render expected origin-mismatch marker '\(expectedRejected)' on \(mismatchURL)."
        }
        return nil
    }

    @MainActor private static func attachRequestLog(
        _ requests: [FixtureRequestRecord],
        name: String,
        to testCase: XCTestCase
    ) {
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
        guard let jsonData = try? encoder.encode(requests) else {
            return
        }
        guard let jsonText = String(bytes: jsonData, encoding: .utf8) else {
            return
        }
        let attachment = XCTAttachment(string: jsonText)
        attachment.name = name
        attachment.lifetime = .keepAlways
        testCase.add(attachment)
    }
}

/// Ensures `CheckedContinuation` resumes at most once across `NWListener` cancellation.
private final class ListenerStopGate: Sendable {
    private let continuation: OSAllocatedUnfairLock<CheckedContinuation<Void, Never>?>

    init(continuation: CheckedContinuation<Void, Never>) {
        self.continuation = OSAllocatedUnfairLock(initialState: continuation)
    }

    func complete() {
        let current = continuation.withLock { slot -> CheckedContinuation<Void, Never>? in
            let existing = slot
            slot = nil
            return existing
        }
        current?.resume()
    }
}

/// Ensures `CheckedContinuation` resumes at most once across `NWListener` state transitions.
private final class ListenerStartGate: Sendable {
    private let continuation: OSAllocatedUnfairLock<CheckedContinuation<Void, Error>?>

    init(continuation: CheckedContinuation<Void, Error>) {
        self.continuation = OSAllocatedUnfairLock(initialState: continuation)
    }

    func succeed() {
        takeContinuation()?.resume(returning: ())
    }

    func fail(_ error: Error) {
        takeContinuation()?.resume(throwing: error)
    }

    private func takeContinuation() -> CheckedContinuation<Void, Error>? {
        continuation.withLock { slot -> CheckedContinuation<Void, Error>? in
            let existing = slot
            slot = nil
            return existing
        }
    }
}
