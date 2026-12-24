import Foundation
import Network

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
        let rawPort = ProcessInfo.processInfo.environment["UNPOLAR_FIXTURE_PORT"]?
            .trimmingCharacters(in: .whitespacesAndNewlines)
        if let rawPort, let parsed = UInt16(rawPort) {
            return try FixtureLoopbackEndpoint(port: parsed)
        }
        return try FixtureLoopbackEndpoint()
    }

    var hostPortHeader: String {
        "\(host):\(port)"
    }

    func pageURL(path: String = "/feed") throws -> URL {
        let normalized = path.hasPrefix("/") ? path : "/\(path)"
        guard let url = URL(string: "http://\(host):\(port)\(normalized)") else {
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
    let syntheticOnlyResponse: Bool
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
        guard listener == nil else {
            return
        }
        guard let nwPort = NWEndpoint.Port(rawValue: endpoint.port) else {
            throw SafariFixtureHostError.invalidPort(endpoint.port)
        }
        let parameters = NWParameters.tcp
        parameters.allowLocalEndpointReuse = true
        parameters.requiredLocalEndpoint = .hostPort(host: .ipv4(.loopback), port: nwPort)

        let newListener = try NWListener(using: parameters)
        self.listener = newListener

        newListener.newConnectionHandler = { [weak self] connection in
            Task {
                await self?.accept(connection)
            }
        }

        try await withCheckedThrowingContinuation { (continuation: CheckedContinuation<Void, Error>) in
            let gate = ListenerStartGate(continuation: continuation)
            newListener.stateUpdateHandler = { state in
                switch state {
                case .ready:
                    gate.succeed()
                case .failed(let error):
                    gate.fail(SafariFixtureHostError.listenerFailed(error.localizedDescription))
                case .cancelled:
                    gate.fail(SafariFixtureHostError.listenerCancelled)
                default:
                    break
                }
            }
            newListener.start(queue: queue)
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
            activeListener.stateUpdateHandler = { state in
                if case .cancelled = state {
                    gate.complete()
                }
            }
            activeListener.cancel()
        }
        activeListener.stateUpdateHandler = nil
    }

    func recordedRequests() -> [FixtureRequestRecord] {
        requestLog
    }

    func resetRequestLog() {
        requestLog.removeAll()
    }

    private func accept(_ connection: NWConnection) {
        let key = ObjectIdentifier(connection)
        activeConnections[key] = connection
        connection.stateUpdateHandler = { [weak self] state in
            if case .cancelled = state {
                Task { await self?.removeConnection(key) }
            } else if case .failed = state {
                Task { await self?.removeConnection(key) }
            }
        }
        connection.start(queue: queue)
        connection.receive(minimumIncompleteLength: 1, maximumLength: 16_384) { [weak self] data, _, _, _ in
            Task {
                await self?.handleReceive(data: data, connection: connection, key: key)
            }
        }
    }

    private func removeConnection(_ key: ObjectIdentifier) {
        activeConnections.removeValue(forKey: key)
    }

    private func handleReceive(data: Data?, connection: NWConnection, key: ObjectIdentifier) {
        let rawRequest = data.flatMap { String(bytes: $0, encoding: .utf8) } ?? ""
        let parsed = Self.parseHTTPRequest(rawRequest, expectedHostPort: endpoint.hostPortHeader)
        let response = Self.buildHTTPResponse(for: parsed)
        let record = FixtureRequestRecord(
            method: parsed.method,
            path: parsed.path,
            hostHeader: parsed.hostHeader,
            isLoopbackHost: parsed.isLoopbackHost,
            hasRequestBody: parsed.hasBody,
            statusCode: response.statusCode,
            syntheticOnlyResponse: true
        )
        requestLog.append(record)

        connection.send(
            content: response.wireData,
            completion: .contentProcessed { [weak self] _ in
                connection.cancel()
                Task { await self?.removeConnection(key) }
            }
        )
    }

    private struct ParsedHTTPRequest {
        let method: String
        let path: String
        let hostHeader: String
        let isLoopbackHost: Bool
        let hasBody: Bool
    }

    private struct BuiltHTTPResponse {
        let statusCode: Int
        let wireData: Data
    }

    private static func parseHTTPRequest(_ raw: String, expectedHostPort: String) -> ParsedHTTPRequest {
        let sections = raw.components(separatedBy: "\r\n\r\n")
        let headerBlock = sections.first ?? ""
        let bodyText = sections.count > 1 ? sections.dropFirst().joined(separator: "\r\n\r\n") : ""
        let lines = headerBlock.components(separatedBy: "\r\n")
        let requestLineParts = (lines.first ?? "").split(separator: " ")
        let method = requestLineParts.first.map(String.init) ?? "INVALID"
        let rawTarget = requestLineParts.count > 1 ? String(requestLineParts[1]) : "/"
        let path = rawTarget.split(separator: "?", maxSplits: 1).first.map(String.init) ?? "/"

        var hostHeader = ""
        for line in lines.dropFirst() {
            let parts = line.split(separator: ":", maxSplits: 1)
            if parts.count == 2, parts[0].trimmingCharacters(in: .whitespaces).lowercased() == "host" {
                hostHeader = parts[1].trimmingCharacters(in: .whitespaces)
                break
            }
        }
        let allowedHosts: Set<String> = [expectedHostPort, FixtureLoopbackEndpoint.loopbackHost]
        return ParsedHTTPRequest(
            method: method,
            path: path,
            hostHeader: hostHeader,
            isLoopbackHost: allowedHosts.contains(hostHeader),
            hasBody: !bodyText.isEmpty
        )
    }

    private static func buildHTTPResponse(for request: ParsedHTTPRequest) -> BuiltHTTPResponse {
        guard request.method == "GET" || request.method == "HEAD" else {
            let body = "Method Not Allowed\n"
            return BuiltHTTPResponse(
                statusCode: 405,
                wireData: formatWireResponse(
                    status: "405 Method Not Allowed", contentType: "text/plain", body: body)
            )
        }
        guard request.path == "/" || request.path == "/feed" else {
            let body = "Not Found\n"
            return BuiltHTTPResponse(
                statusCode: 404,
                wireData: formatWireResponse(status: "404 Not Found", contentType: "text/plain", body: body)
            )
        }
        let body = request.method == "HEAD" ? "" : syntheticFeedHTML
        return BuiltHTTPResponse(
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

/// Ensures `CheckedContinuation` resumes at most once across `NWListener` cancellation.
private final class ListenerStopGate: Sendable {
    private let lock = NSLock()
    private nonisolated(unsafe) var continuation: CheckedContinuation<Void, Never>?

    init(continuation: CheckedContinuation<Void, Never>) {
        self.continuation = continuation
    }

    func complete() {
        lock.lock()
        let current = continuation
        continuation = nil
        lock.unlock()
        current?.resume()
    }
}

/// Ensures `CheckedContinuation` resumes at most once across `NWListener` state transitions.
private final class ListenerStartGate: Sendable {
    private let lock = NSLock()
    private nonisolated(unsafe) var continuation: CheckedContinuation<Void, Error>?

    init(continuation: CheckedContinuation<Void, Error>) {
        self.continuation = continuation
    }

    func succeed() {
        let cont = takeContinuation()
        cont?.resume(returning: ())
    }

    func fail(_ error: Error) {
        let cont = takeContinuation()
        cont?.resume(throwing: error)
    }

    private func takeContinuation() -> CheckedContinuation<Void, Error>? {
        lock.lock()
        defer { lock.unlock() }
        let current = continuation
        continuation = nil
        return current
    }
}
