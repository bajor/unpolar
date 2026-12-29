import Foundation
import SafariServices
import UnpolarBundledModel

/// macOS Safari Web Extension native bridge handler (Tasks 018 & 021).
/// Runs strictly inside the `.appex` process with zero containing-app transport dependency;
/// Task 072m adds XPC inference delegation to `app.unpolar.macos.inference-xpc` behind `InferencePort`.
public final class SafariWebExtensionHandler: NSObject, NSExtensionRequestHandling {
    // ponytail: In-memory process ledger for Task 021 (zero persistence); cross-process dedup follows Task 033.
    #if DEBUG
        private static let sharedBridge = NativeBridgeHandler(
            effectSink: LifecycleCanaryNativeBridgeEffectSink(
                bundle: Bundle(for: SafariWebExtensionHandler.self)
            ),
            originPolicy: .safariNativeExtensionBoundary
        )
    #else
        private static let sharedBridge = UnpolarAppComposition.makeLiveExtensionBridgeHandler(
            bundle: Bundle(for: SafariWebExtensionHandler.self)
        )
    #endif

    public override init() {
        super.init()
    }

    public func beginRequest(with context: NSExtensionContext) {
        _ = BundledModelBundle.bundle
        let item = context.inputItems.first as? NSExtensionItem
        let rawMessage = item?.userInfo?[SFExtensionMessageKey]
        let profileIdentifier = item?.userInfo?[SFExtensionProfileKey] as? UUID
        let sender = NativeBridgeSenderContext(
            originSignal: .unavailableOnSafariNativeBoundary,
            declaredOrigin: nil,
            profileIdentifier: profileIdentifier
        )
        let reply = Self.sharedBridge.handleSafariMessageObject(rawMessage, sender: sender)
        let response = NSExtensionItem()
        response.userInfo = [SFExtensionMessageKey: reply]
        context.completeRequest(returningItems: [response], completionHandler: nil)
    }
}
