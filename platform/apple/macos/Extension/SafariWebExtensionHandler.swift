import Foundation
import SafariServices
import UnpolarBundledModel

/// Inert macOS Safari Web Extension handler skeleton (task 018).
/// Task 072m wires inference calls from this thin bridge over NSXPCConnection to
/// `app.unpolar.macos.inference-xpc`; in 018 activation stays completely inert.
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
