import SwiftUI

@main
struct UnpolarIOSApp: App {
    private let snapshot = UnpolarAppComposition.makeInertSnapshot()

    var body: some Scene {
        WindowGroup {
            VStack {
                UnpolarInertStatusView(snapshot: snapshot)
                #if DEBUG
                    if LifecycleCanaryDebugPanel.isEnabledByLaunchArguments {
                        LifecycleCanaryDebugPanel()
                    }
                    if StoreQualificationDebugPanel.isEnabledByLaunchArguments {
                        StoreQualificationDebugPanel()
                    }
                #endif
            }
        }
    }
}
