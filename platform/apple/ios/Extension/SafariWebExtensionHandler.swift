import Foundation
import SafariServices
import UnpolarBundledModel

/// Inert iOS/iPadOS Safari Web Extension handler skeleton (task 018).
/// Performs zero page extraction, zero App Group writes, zero external requests, and loads no model weights.
public final class SafariWebExtensionHandler: NSObject, NSExtensionRequestHandling {
    public override init() {
        super.init()
    }

    public func beginRequest(with context: NSExtensionContext) {
        _ = BundledModelBundle.bundle
        let response = NSExtensionItem()
        response.userInfo = [SFExtensionMessageKey: UnpolarAppComposition.inertExtensionReplyPayload()]
        context.completeRequest(returningItems: [response], completionHandler: nil)
    }
}
