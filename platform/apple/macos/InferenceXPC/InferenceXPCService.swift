import Foundation
import UnpolarBundledModel

/// Minimal inert XPC protocol for task 018 (`app.unpolar.macos.inference-xpc`, ADR-0072).
/// Task 072m replaces this skeleton handshake with InferencePort DTOs while keeping zero llama.cpp
/// types on the XPC boundary.
@objc public protocol UnpolarInferenceXPCProtocol {
    func status(reply: @escaping (String) -> Void)
}

private final class InertInferenceXPCService: NSObject, UnpolarInferenceXPCProtocol, Sendable {
    func status(reply: @escaping (String) -> Void) {
        _ = BundledModelBundle.bundle
        reply("inert")
    }
}

private final class InferenceXPCServiceDelegate: NSObject, NSXPCListenerDelegate, Sendable {
    private let exportedService = InertInferenceXPCService()

    func listener(
        _ listener: NSXPCListener,
        shouldAcceptNewConnection newConnection: NSXPCConnection
    ) -> Bool {
        newConnection.exportedInterface = NSXPCInterface(with: UnpolarInferenceXPCProtocol.self)
        newConnection.exportedObject = exportedService
        newConnection.resume()
        return true
    }
}

@main
private enum InferenceXPCMain {
    static func main() {
        let delegate = InferenceXPCServiceDelegate()
        let listener = NSXPCListener.service()
        listener.delegate = delegate
        listener.resume()
    }
}
